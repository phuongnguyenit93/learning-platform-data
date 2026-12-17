# Triển khai worker và lịch chạy tách khỏi tiến trình phục vụ HTTP

> **Trọng tâm bài học:** tách vai trò HTTP, worker tác vụ và cơ quan lập lịch theo quyền quyết định cùng vòng đời riêng, rồi đối chiếu bằng hồ sơ báo cáo ngoại tuyến. **Nguyên tắc cốt lõi:** một lịch chỉ có một chủ thể quyết định có hiệu lực, còn mỗi báo cáo phải có định danh ổn định và chỉ được công bố bởi lần thử còn quyền sau khi kết quả đã được ghi bền vững.

## Mục tiêu học tập

- Phân biệt HTTP worker, worker tác vụ và cơ quan lập lịch qua trách nhiệm nhận yêu cầu, xử lý và phát sinh kỳ báo cáo.
- Vẽ ranh giới lưu trữ bền vững và giao nhận, xác định bằng chứng cần có trước khi báo đã tiếp nhận hoặc hoàn thành.
- Xác định `job_key` từ kỳ, snapshot và mẫu, không đánh đồng mã thông báo hay mã lần thử với báo cáo nghiệp vụ.
- Đối chiếu hồ sơ giao lại và bàn giao thế hệ quyền để phát hiện công bố trùng hoặc ghi kết quả bởi chủ cũ.
- Đánh giá tính đúng đắn của shutdown và tương thích phiên bản thông điệp mà không tạo lịch hay vận hành dịch vụ.

## Từ một ứng dụng Python đến các vai trò có vòng đời độc lập

Một ứng dụng Python có thể vừa phục vụ HTTP, vừa tạo báo cáo nội bộ từ dữ liệu đã chốt. Hai công việc này có nhu cầu khác nhau: HTTP cần phản hồi ngắn và ổn định; báo cáo có thể cần nhiều tài nguyên và phải tiếp tục được theo dõi khi tiến trình web thay đổi. Nếu báo cáo có tính định kỳ, còn có một trách nhiệm thứ ba: quyết định kỳ nghiệp vụ nào cần có báo cáo.

Bài học phân tích cách **tách tiến trình HTTP, worker xử lý và cơ quan lập lịch**, đồng thời giữ được tính đúng đắn khi có bản tin trùng, lần thử lại hoặc dừng tiến trình. Đây là phần thiết kế kiến trúc trong chương Triển khai và phát hành của ứng dụng Python, áp dụng cho ứng dụng có WSGI hoặc ASGI.

**Phạm vi thực hành:** toàn bộ dữ liệu và nhật ký dưới đây là bản ghi tĩnh giả định của một ứng dụng tạo báo cáo kho văn phòng phẩm do nhóm phát triển sở hữu. Người học chỉ đọc, tính toán và đối chiếu trên giấy. Không có lịch chạy được kích hoạt, tiến trình được khởi động, dịch vụ được triển khai, kết nối bên ngoài hay thông tin đăng nhập. Các khối `text` là sơ đồ và phiếu dữ liệu, không phải mã thực thi hay cấu hình vận hành.

Sau bài này, người học cần giải thích được:

- Vì sao tác vụ nền trong tiến trình web chưa tạo thành worker độc lập.
- Vì sao nhiều worker xử lý được phép tồn tại nhưng một lịch nghiệp vụ chỉ có một cơ quan phát sinh công việc có hiệu lực.
- Cách nhận diện cùng một báo cáo qua nhiều lần giao nhận và tránh công bố kết quả trùng.
- Điều gì xảy ra khi dừng trước hoặc sau khi kết quả đã được ghi bền vững.
- Những hợp đồng dữ liệu cần giữ khi các vai trò không cùng thay đổi phiên bản một lúc.

## 1. Vì sao không đặt mọi việc trong tiến trình HTTP?

### 1.1. Vấn đề không chỉ là tốc độ phản hồi

Giả sử một hàm xử lý HTTP nhận yêu cầu tạo báo cáo rồi tính toán toàn bộ báo cáo trước khi trả lời. Một báo cáo lớn giữ chỗ xử lý lâu hơn yêu cầu đọc trạng thái. Nếu nhiều báo cáo xuất hiện cùng lúc, tài nguyên phục vụ người dùng có thể bị chiếm hết.

Chuyển tính toán sang một luồng hoặc coroutine bên trong tiến trình web có thể làm phản hồi đến sớm hơn, nhưng chưa giải quyết các câu hỏi quan trọng:

- Tiến trình web dừng thì ai còn giữ công việc chưa xong?
- Người dùng nhận phản hồi rồi, nhưng dữ liệu chờ chỉ nằm trong RAM thì có mất không?
- Nhiều tiến trình web có cùng khởi tạo bộ lập lịch hay không?
- Khi thay phiên bản web, công việc đang tính thuộc trách nhiệm của phiên bản nào?

Từ khóa `async` mô tả một cách phối hợp công việc trong mô hình bất đồng bộ; bản thân nó không tạo tiến trình độc lập, nơi lưu công việc bền vững hoặc cơ chế phục hồi.

### 1.2. Phân biệt hai nghĩa của “worker”

Trong tài liệu máy chủ web, HTTP worker là thành phần xử lý yêu cầu HTTP. Trong bài này, **worker tác vụ** là vai trò nhận công việc tạo báo cáo, không phục vụ HTTP cho người dùng. Tăng số HTTP worker không đồng nghĩa với tăng năng lực xử lý hàng đợi báo cáo.

Một cách bố trí cần tránh ở mức thiết kế:

```text
Tiến trình web A: HTTP + bộ lập lịch + tính báo cáo
Tiến trình web B: HTTP + bộ lập lịch + tính báo cáo
Tiến trình web C: HTTP + bộ lập lịch + tính báo cáo
```

Nếu mỗi bản web tự quyết định phát sinh cùng một kỳ báo cáo, một quyết định nghiệp vụ có thể biến thành ba công việc. Khi thay phiên bản có giai đoạn bản cũ và bản mới cùng tồn tại, vấn đề còn khó nhận ra hơn.

Với ASGI, Lifespan Protocol 2.0 quy định vòng đời theo event loop; môi trường nhiều tiến trình có sự kiện vòng đời ở từng tiến trình. Do đó, startup không phải điểm khởi tạo “một lần cho toàn ứng dụng”. Đây là lý do không dùng một callback startup của web làm bằng chứng rằng chỉ có một bộ lập lịch. Xem [đặc tả ASGI Lifespan 2.0](https://asgi.readthedocs.io/en/stable/specs/lifespan.html).

## 2. Tách vai trò trước khi nghĩ đến công cụ

Sơ đồ sau là mô hình trách nhiệm, không mô tả hạ tầng đang chạy:

```text
Yêu cầu tạo báo cáo ──> Vai trò HTTP ───────────┐
                                             v
Quyết định kỳ báo cáo ─> Cơ quan lập lịch ─> Sổ công việc bền vững
                                             |
                                      Bản ghi chờ giao
                                             |
                                      Hàng đợi khái niệm
                                             |
                                    Worker tác vụ A, B, ...
                                             |
                                  Kết quả đã được công bố
                                             |
                                   HTTP đọc trạng thái/kết quả
```

Sơ đồ Mermaid tương đương dưới đây nhấn mạnh điểm lưu bền vững và vòng đọc kết quả. Mũi tên chỉ quan hệ trách nhiệm trong mô hình tĩnh, không kích hoạt công việc:

```mermaid
flowchart TD
    U["Yêu cầu tạo báo cáo"] --> H["Vai trò HTTP"]
    P["Kỳ nghiệp vụ đã chốt"] --> S["Cơ quan lập lịch còn quyền"]
    H --> J["Công việc và outbox cùng commit"]
    S --> J
    J --> O["Bản ghi chờ giao đã bền vững"]
    O --> Q["Thông báo có thể giao lại"]
    Q --> W["Worker nhận diện khóa và snapshot"]
    W --> G{"Cùng khóa đã thành công?"}
    G -->|Có| R["Kết quả cũ có hiệu lực"]
    G -->|Chưa| C["Tính báo cáo từ snapshot"]
    C --> V{"Còn quyền và đủ dữ liệu?"}
    V -->|Có| K["Commit kết quả và thành công cùng nhau"]
    V -->|Không| X["Không công bố phần tạm hoặc quyền cũ"]
    K --> R
    R --> D["HTTP đọc trạng thái và kết quả"]
```

| Vai trò | Trách nhiệm chính | Không nên sở hữu |
|---|---|---|
| HTTP | Kiểm tra yêu cầu, nhận diện báo cáo, ghi nhận công việc, trả trạng thái | Tính báo cáo dài hoặc tự chạy bộ lập lịch trong từng bản web |
| Cơ quan lập lịch | Quyết định kỳ đã đủ điều kiện và đề nghị công việc tương ứng | Tự tính báo cáo hoặc coi số bản web là số bộ lập lịch |
| Worker tác vụ | Nhận công việc hợp lệ, tính từ snapshot, công bố kết quả theo hợp đồng | Tự suy ra kỳ từ đồng hồ tại lúc nhận hoặc phục vụ yêu cầu HTTP |
| Nơi lưu công việc | Giữ trạng thái và định danh qua lần dừng tiến trình | Phụ thuộc vào biến toàn cục của một tiến trình |
| Hàng đợi | Chuyển thông báo để worker biết có việc | Là bằng chứng duy nhất rằng báo cáo đã hoàn thành |

Tách vai trò không bắt buộc tách kho mã. Một gói Python có thể chứa phần nghiệp vụ tính báo cáo dùng chung, trong khi đầu vào HTTP và đầu vào worker là hai lớp chuyển đổi khác nhau. Điều quan trọng là việc nạp module nghiệp vụ không tự phát sinh lịch chạy hoặc bắt đầu xử lý hàng đợi.

Ranh giới tiến trình cho phép thay đổi vòng đời và năng lực từng vai trò riêng. Nó không tự tạo ra cách ly tài nguyên tuyệt đối: các tiến trình vẫn có thể tranh CPU, bộ nhớ hoặc tài nguyên lưu trữ nếu cùng dùng một máy. Khi phân tích thiết kế, phải phân biệt **tách trách nhiệm**, **tách tiến trình** và **cách ly tài nguyên**.

## 3. Một cơ quan lập lịch có hiệu lực cho mỗi lịch nghiệp vụ

### 3.1. Lập lịch và xử lý là hai loại song song khác nhau

Một bộ lập lịch trả lời: “Kỳ K01 cần có báo cáo nào?”. Worker trả lời: “Công việc đã tồn tại này được xử lý như thế nào?”. Có thể có nhiều worker cho các công việc độc lập, nhưng không được để mỗi worker tự phát sinh lại cùng một công việc định kỳ.

Tài liệu Celery 5.6.2 phân biệt `beat` là bộ phát sinh tác vụ định kỳ và worker là nơi thực thi; đồng thời yêu cầu chỉ có một scheduler cho một lịch tại một thời điểm để tránh tác vụ trùng. Tài liệu cũng lưu ý tác vụ của các lần đến hạn có thể chồng lấn nếu lần trước chưa xong. Xem [Periodic Tasks của Celery 5.6.2](https://docs.celeryq.dev/en/v5.6.2/userguide/periodic-tasks.html#introduction).

Trong bài này, “một cơ quan” là **một chủ thể có quyền quyết định đang có hiệu lực đối với một lịch xác định**. Nó không có nghĩa toàn bộ hệ thống chỉ được có một worker, cũng không có nghĩa mọi lịch không liên quan phải dùng chung một tiến trình.

### 3.2. Nhân bản, thay phiên bản và bàn giao quyền

Hãy xét các bản ghi thiết kế sau:

| Phương án | Nhận xét |
|---|---|
| Mỗi bản web tự quản lý lịch `bao-cao-kho` | Sai ranh giới: nhân bản web đồng thời nhân bản quyền phát sinh công việc |
| Một chủ thể lập lịch `bao-cao-kho`, nhiều worker xử lý | Đúng ranh giới cơ bản; vẫn cần chống trùng ở cấp công việc |
| Hai chủ thể đều tin mình đang có quyền vì biến RAM của mình là `active` | Chưa có cơ sở duy nhất để xác định quyền |
| Có bản dự phòng nhưng chỉ một chủ thể được hệ thống ghi nhận là chủ hiện tại | Có thể đáp ứng nguyên tắc nếu cơ chế bàn giao thật sự loại bỏ quyền cũ |

Khi phân tích bàn giao, cần trả lời được ai giữ quyền trước, ai giữ quyền sau, và bằng chứng nào khiến quyết định từ chủ cũ không còn được chấp nhận. Một cờ trong RAM hoặc một tệp chỉ có trên từng bản sao không chứng minh được điều đó.

Các khái niệm lease và số thế hệ quyền sở hữu thường xuất hiện trong thiết kế dự phòng. Lease là quyền tạm thời; **fencing** là việc nơi nhận quyết định từ chối thế hệ quyền đã cũ. Hết lease không tự làm tiến trình cũ biến mất. Nếu nơi nhận không kiểm tra quyền thì số thế hệ chỉ là một nhãn ghi log. Bài học không yêu cầu xây cơ chế bầu chủ hay cấu hình hệ thống khóa phân tán.

Ngay cả khi chỉ có một cơ quan lập lịch, sự cố giữa “đã ghi nhận kỳ” và “đã phát thông báo” vẫn có thể tạo tình huống không biết thông báo đã đi hay chưa. Vì vậy, nguyên tắc một cơ quan lập lịch **không thay thế idempotency ở worker**.

### 3.3. Kỳ nghiệp vụ không phải lúc worker bắt đầu

Kỳ `K01` trong bài là một kỳ đã chốt sẵn, không phải một lịch tương lai. Worker nhận công việc muộn vẫn phải tạo báo cáo cho `K01`, không đổi sang kỳ khác theo thời điểm nhận.

Một hợp đồng lập lịch đầy đủ cần nêu ý nghĩa kỳ, ranh giới dữ liệu, múi giờ nếu dùng ngày giờ, và cách xử lý kỳ bị lỡ. Các lựa chọn nghiệp vụ có thể là bỏ qua kỳ đã quá hạn, gộp những kỳ được phép gộp, hoặc bù từng kỳ còn thiếu. Phải quyết định trước ở cấp yêu cầu; không để việc khởi động lại tiến trình vô tình quyết định chính sách. Không có lựa chọn nào trong số này được kích hoạt trong bài thực hành.

## 4. Chốt hợp đồng công việc và điểm ghi nhận bền vững

### 4.1. Nhận yêu cầu chưa phải hoàn thành báo cáo

Ở mức hợp đồng HTTP, `202 Accepted` cho biết yêu cầu đã được chấp nhận để xử lý nhưng xử lý chưa hoàn tất; mã này không cam kết kết quả cuối cùng thành công. Xem [RFC 9110, mục 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3).

Thiết kế riêng của bài chọn quy tắc chặt hơn: chỉ ghi nhận trạng thái “đã tiếp nhận” sau khi ý định tạo công việc đã được lưu bền vững. Phản hồi giả định có mã công việc và trạng thái, không ghi “báo cáo đã sẵn sàng”. Khi thông báo chưa được giao tới worker, sổ công việc vẫn phải giải thích được công việc đang ở đâu.

Nếu yêu cầu chỉ được thêm vào một danh sách trong RAM rồi phản hồi, việc tách worker trên sơ đồ chưa giải quyết được rủi ro mất việc.

### 4.2. Cửa sổ lỗi giữa ghi công việc và giao thông báo

Hai hành động độc lập có thể thất bại riêng:

| Thứ tự giả định | Cửa sổ lỗi |
|---|---|
| Ghi công việc rồi giao thông báo | Công việc đã tồn tại nhưng thông báo chưa được giao |
| Giao thông báo rồi ghi công việc | Worker nhận thông báo nhưng chưa có bản ghi nghiệp vụ hợp lệ |

Một mẫu thiết kế là **transactional outbox**: trong cùng một giao dịch lưu trữ, ghi công việc và bản ghi “cần giao thông báo”. Vai trò chuyển tiếp chỉ xử lý bản ghi chờ giao đã được commit. Việc ghi xong thông báo vào nơi nhận và việc đánh dấu outbox đã giao vẫn có thể bị ngắt giữa chừng, nên chuyển tiếp có thể lặp lại.

Đây là mô hình để đọc hiểu lỗi, không phải một tính năng tự có chỉ vì đã dùng Python hoặc một thư viện hàng đợi. Trong ví dụ, outbox là bản ghi tĩnh. Không có vòng chuyển tiếp nào được thực thi.

### 4.3. Thông báo tối thiểu, ý nghĩa rõ ràng

Phiếu công việc của bài:

```text
loai_cong_viec: tong-hop-kho
phien_ban_thong_diep: 1
ky_nghiep_vu: K01
snapshot_id: SNAP-01
mau_bao_cao: mau-1
job_key: bao-cao-kho|K01|SNAP-01|mau-1
```

Các giá trị trên là hằng số của tình huống. Thông báo không mang đối tượng request, kết nối đang mở, mã Python tùy ý hay đường dẫn do người gửi tự chọn. Worker chỉ biết loại công việc được hỗ trợ và snapshot đã được xác định.

Phải phân biệt:

- `job_key`: định danh một kết quả nghiệp vụ cần có.
- Mã thông báo: phục vụ truy vết giao nhận; không mặc nhiên là khóa chống trùng nghiệp vụ.
- Mã lần thử: phân biệt các lần xử lý cùng công việc.
- Phiên bản thông điệp: định nghĩa hình dạng dữ liệu trao đổi.
- Mẫu báo cáo: định nghĩa nội dung kết quả mà nghiệp vụ mong muốn.

Cùng công việc có thể xuất hiện trong nhiều bản ghi giao nhận. Không lấy số bản ghi giao nhận làm số báo cáo phải tạo.

## 5. Idempotency: nhiều lần thử, một kết quả có hiệu lực

### 5.1. Cùng đầu vào phải giữ nguyên ý nghĩa

Trong phạm vi bài, idempotency có nghĩa: nhiều lần xử lý cùng `job_key` không tạo thêm kết quả nghiệp vụ có hiệu lực và không thay đổi kết quả đã hoàn thành hợp lệ.

Khóa được chọn từ loại báo cáo, kỳ, snapshot và mẫu. Nếu snapshot hoặc mẫu thay đổi có chủ ý, đó là một báo cáo có định danh khác. Nếu chỉ thay worker hay thử lại vì lần trước bị ngắt, khóa không thay đổi. Không đưa mã ngẫu nhiên của từng lần thử vào khóa vì làm như vậy sẽ biến mỗi lần lặp thành một báo cáo mới.

Snapshot bất biến rất quan trọng. Hai lần thử cùng khóa nhưng đọc hai bộ dữ liệu đang thay đổi có thể cho hai kết quả khác nhau. Tính toán lặp lại không đủ an toàn nếu “cùng công việc” không thực sự dùng cùng dữ kiện.

### 5.2. Kiểm tra rồi ghi là chưa đủ khi có cạnh tranh

Cách suy luận không an toàn:

```text
A thấy chưa có kết quả.
B cũng thấy chưa có kết quả.
A ghi một báo cáo.
B ghi thêm một báo cáo.
```

Hai lần đọc đều đúng ở thời điểm đọc. Cần một điểm quyết định được nơi lưu trữ bảo vệ, chẳng hạn tính duy nhất của `job_key` và chuyển trạng thái có điều kiện. Không thể thay thế bảo đảm đó bằng một lệnh kiểm tra thông thường hoặc một khóa chỉ có trong RAM của worker A.

Mô hình dữ liệu khái niệm của bài quy định:

| Bản ghi | Quy tắc |
|---|---|
| Công việc | Tối đa một bản ghi nghiệp vụ cho mỗi `job_key` |
| Quyền xử lý | Chỉ lần thử có thế hệ quyền hiện tại được chuyển trạng thái và công bố kết quả |
| Kết quả | Tối đa một kết quả có hiệu lực cho mỗi `job_key` |
| Hoàn thành | Kết quả và trạng thái thành công được commit cùng nhau trong một miền giao dịch |

Vì báo cáo mẫu rất nhỏ, giả định kết quả được lưu ngay trong cùng nơi lưu trữ giao dịch với công việc. Tính toán có thể thực hiện ngoài giao dịch dài; lúc công bố phải kiểm tra lại quyền và trạng thái trong giao dịch ngắn. Nếu lần thử đã mất quyền, nó không được ghi đè kết quả.

Trường hợp báo cáo lớn được lưu ở một kho tệp riêng cần hợp đồng khác: một tệp tạm không được tự coi là kết quả công khai; bản ghi công bố phải chỉ đến đầu ra đã hoàn chỉnh và được kiểm tra. Không được tuyên bố thao tác ghi tệp và cập nhật cơ sở dữ liệu là nguyên tử chỉ vì chúng nằm cạnh nhau trong một hàm Python.

### 5.3. Không đồng nhất ACK với commit nghiệp vụ

ACK là xác nhận ở tầng giao nhận. Commit kết quả là quyết định ở tầng nghiệp vụ. Nếu kết quả đã commit nhưng worker dừng trước khi xác nhận giao nhận, một bản giao lại phải thấy kết quả cũ và không công bố thêm.

Ngược lại, nếu xác nhận đã xong trong khi kết quả chưa bền vững, cơ chế hàng đợi có thể không còn đủ thông tin để phục hồi. Khả năng giao lại cụ thể phụ thuộc thư viện, tầng truyền tin và cấu hình, không phải mọi hàng đợi đều có cùng bảo đảm.

Ví dụ đối chiếu phiên bản: Celery 5.6.2 mô tả `acks_late` là xác nhận sau khi tác vụ trả về, phù hợp với tác vụ idempotent. Tài liệu cũng nêu ngoại lệ khi tiến trình con thực thi tác vụ bị kết thúc: vẫn có thể xác nhận dù tùy chọn này được bật. Vì vậy, không suy ra “bật xác nhận muộn thì mọi lần chết tiến trình đều tự thử lại”. Xem [Tasks của Celery 5.6.2](https://docs.celeryq.dev/en/v5.6.2/userguide/tasks.html#tasks).

Mục tiêu của mô hình là **một kết quả có hiệu lực**, không phải tuyên bố hàm tính toán chắc chắn chỉ được gọi đúng một lần.

## 6. Sản phẩm mẫu: đọc một bộ hồ sơ báo cáo tĩnh

### 6.1. Dữ kiện đầu vào

Snapshot `SNAP-01` đã được chốt cho kỳ `K01`. Tất cả số lượng dùng cùng đơn vị “cái”, không có thông tin cá nhân.

| Mã dòng | Loại vật tư | Số lượng |
|---|---|---:|
| R01 | Bút chì | 120 |
| R02 | Vở | 80 |
| R03 | Thước | 20 |

Mẫu `mau-1` yêu cầu giữ ba dòng theo thứ tự mã và thêm tổng số lượng. Kết quả đúng là `120 + 80 + 20 = 220 cái`. Tổng này có ý nghĩa vì bài đã quy định cùng đơn vị; không áp dụng cách cộng đó cho các đại lượng khác đơn vị.

Mọi bản ghi dưới đây đều mang khóa `bao-cao-kho|K01|SNAP-01|mau-1`. Các nhãn E01, E02 chỉ thể hiện thứ tự trong hồ sơ, không phải lịch hẹn hoặc thời gian chạy thực tế.

**Đầu ra hoàn chỉnh cần nghiệm thu** là phiếu báo cáo tĩnh sau, không phải thông báo đã gửi hoặc kết quả của một lần chạy. Phiếu này chỉ được xem là có hiệu lực tại mốc commit hợp lệ trong hồ sơ:

```text
PHIẾU BÁO CÁO KHO — mau-1
Loại công việc: tong-hop-kho
Kỳ nghiệp vụ: K01
Snapshot: SNAP-01
Khóa báo cáo: bao-cao-kho|K01|SNAP-01|mau-1
Phiên bản thông điệp tiếp nhận: 1
Trạng thái nghiệp vụ: THÀNH_CÔNG

Mã dòng | Loại vật tư | Số lượng | Đơn vị
R01     | Bút chì     | 120      | cái
R02     | Vở          | 80       | cái
R03     | Thước       | 20       | cái
TỔNG                   220        cái

Điều kiện hiệu lực: đủ ba dòng theo mã; tổng đúng;
lần thử công bố còn quyền; kết quả và thành công cùng commit.
```

Kịch bản đầu-cuối gồm: HTTP hoặc cơ quan lập lịch đề nghị đúng khóa; sổ công việc cùng outbox ghi nhận ý định; worker nhận thông báo và đọc `SNAP-01`; kết quả đủ ba dòng được kiểm tra rồi commit; HTTP đọc lại trạng thái cùng phiếu đã công bố. Hồ sơ E01–E07 bên dưới cung cấp bằng chứng từ điểm tiếp nhận bền vững đến giao lại sau hoàn thành. Không thể suy ra bước commit chỉ từ việc nhìn thấy một phiếu đã tính xong.

Ba lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Khóa gắn với kỳ, snapshot và mẫu:** cùng yêu cầu qua nhiều lần giao vẫn chỉ trỏ đến một báo cáo; đổi có chủ ý snapshot hoặc mẫu thì không dùng lại kết quả cũ sai nội dung.
2. **Tách tính toán khỏi công bố:** phần tạm không xuất hiện như kết quả chính thức; điểm commit ngắn phải kiểm tra lần thử còn quyền và ghi kết quả cùng trạng thái.
3. **Đọc kết quả từ sổ bền vững:** việc HTTP hoặc worker kết thúc không xóa báo cáo đã commit; số lần nhận thông báo được ghi riêng, không cộng thành số báo cáo.

**Nhánh biên:** nếu phiếu chỉ có R01 và R02 thì tổng tạm 200 cái không đạt `mau-1`, dù đã có mã báo cáo. Nếu dữ liệu đủ nhưng thế hệ quyền đã cũ, phiếu cũng không được công bố. Hồ sơ F01–F05 minh họa trường hợp chủ cũ xuất hiện sau khi chủ mới hoàn thành; kết quả hợp lệ vẫn là một phiếu 220 cái.

### 6.2. Giao nhận lặp sau khi đã hoàn thành

| Sự kiện | Bản ghi tĩnh | Cách diễn giải |
|---|---|---|
| E01 | Công việc và outbox đã commit | Có ý định nghiệp vụ bền vững |
| E02 | Thông báo M01 được giao cho lần thử A01 | A01 nhận quyền xử lý thế hệ 1 |
| E03 | A01 tính đủ ba dòng | Chưa thể kết luận kết quả đã được công bố |
| E04 | Kết quả 220 và trạng thái thành công commit cùng nhau | Báo cáo đã có hiệu lực |
| E05 | A01 dừng trước khi hồ sơ ghi nhận ACK | Trạng thái giao nhận chưa rõ, kết quả nghiệp vụ vẫn tồn tại |
| E06 | M01 được giao lại cho lần thử A02 | A02 tra được kết quả thành công cùng khóa |
| E07 | A02 ghi nhận “đã hoàn thành trước đó” | Không tạo báo cáo thứ hai |

Sau E07 có hai lần thử nhưng chỉ một kết quả có hiệu lực. Nếu một bảng thống kê chỉ đếm A01 và A02 rồi báo “đã tạo hai báo cáo”, bảng đó đang đếm sai đối tượng.

### 6.3. Dừng trước khi công bố và quyền xử lý đã đổi

Đây là **tình huống độc lập**, bắt đầu lại từ công việc chưa hoàn thành; không cộng dồn với hồ sơ E01–E07.

| Sự kiện | Bản ghi tĩnh | Kết luận |
|---|---|---|
| F01 | B01 có quyền thế hệ 7, đã tính một phần | Chưa có kết quả thành công |
| F02 | B01 bị ngắt, hồ sơ chỉ còn phần tạm | Phần tạm không phải kết quả công khai |
| F03 | Sau khi quyền cũ hết hiệu lực theo hợp đồng, B02 nhận thế hệ 8 | B02 là chủ hiện tại |
| F04 | B02 tính từ SNAP-01 và commit kết quả 220 | Một kết quả có hiệu lực |
| F05 | Một quyết định ghi muộn từ thế hệ 7 xuất hiện | Nơi lưu trữ từ chối vì quyền đã cũ |

Bài không yêu cầu gây ngắt tiến trình hay xây bộ thử lỗi. Hãy dùng chính các dòng trên để phân biệt tính toán tạm, quyền ghi và công bố bền vững. Nếu F05 vẫn được ghi đè, cơ chế thế hệ quyền chỉ có hình thức, chưa bảo vệ kết quả.

## 7. Trạng thái công việc, lỗi và giới hạn lần thử

Một vòng đời khái niệm có thể được mô tả bằng:

```text
ĐÃ_GHI_NHẬN -> ĐANG_XỬ_LÝ -> THÀNH_CÔNG
                         -> CHỜ_THỬ_LẠI -> ĐANG_XỬ_LÝ
                         -> LỖI_KẾT_THÚC
```

Đây là tên trạng thái nghiệp vụ của bài, không phải danh sách trạng thái tích hợp của Celery hay thư viện khác. Bản ghi cần giữ lịch sử lần thử riêng; không ghi đè mọi thông tin lỗi bằng một nhãn “đang chạy”.

| Điều kiện trong hồ sơ | Cách xử lý ở mức hợp đồng |
|---|---|
| Cùng khóa đã thành công | Dùng kết quả cũ; không tính lại chỉ vì nhận thêm thông báo |
| Snapshot không tồn tại trong bộ dữ liệu được phép | Ghi lỗi dữ liệu rõ ràng, không thử vô hạn |
| Phiên bản thông điệp không được hỗ trợ | Không đoán cách diễn giải; kết thúc có lý do hoặc giữ để xử lý theo chính sách |
| Lỗi tạm thời được phân loại và còn ngân sách thử | Có thể chuyển sang chờ thử lại, giữ nguyên khóa và snapshot |
| Hết ngân sách thử | Lỗi kết thúc, lưu lý do và lịch sử để đối chiếu |
| Lần thử mất quyền | Không được công bố; kiểm tra bản ghi công việc hiện tại |

Thử lại phải có giới hạn về số lần hoặc ngân sách xử lý tổng thể. Với hệ thống thật, thời gian chờ tăng dần có thể giảm việc tranh tài nguyên, nhưng không sửa được dữ liệu sai hay thiếu idempotency. Trong bài chỉ có các trạng thái chờ thử lại được ghi sẵn; không tạo lịch thử lại thực tế.

Một scheduler và idempotency giải quyết hai vấn đề khác nhau. Tương tự, idempotency theo khóa không tự ngăn hai kỳ khác nhau cùng tiêu thụ nhiều bộ nhớ. Nếu hai báo cáo khác kỳ không được phép chồng lấn vì giới hạn tài nguyên, hợp đồng còn cần quy tắc năng lực hoặc tuần tự hóa riêng. Không nên xóa định danh kỳ để ép hai báo cáo khác nhau thành một công việc.

## 8. Shutdown phải là một phần của tính đúng đắn

### 8.1. Dừng nhận việc và dừng công việc đang làm

Dừng có kiểm soát cần phân biệt các mốc:

1. Vai trò được ghi nhận là đang kết thúc và không nhận thêm công việc mới.
2. Công việc đã nhận được hoàn tất hoặc đi đến điểm có thể phục hồi theo hợp đồng.
3. Kết quả hợp lệ được commit trước khi ghi nhận thành công ở tầng giao nhận.
4. Tài nguyên được đóng và tiến trình kết thúc.

Các mốc này là thứ tự thiết kế, không phải lệnh vận hành. Tính đúng đắn không được phụ thuộc hoàn toàn vào việc luôn có đủ thời gian chạy hết phần dọn dẹp: tiến trình có thể bị ngắt mà không thực hiện được mã kết thúc.

HTTP, scheduler và worker có trách nhiệm kết thúc khác nhau:

| Vai trò | Trọng tâm khi kết thúc |
|---|---|
| HTTP | Không nhận yêu cầu mới trong trạng thái kết thúc; không giữ công việc nền chỉ trong RAM |
| Scheduler | Không phát sinh quyết định mới sau khi mất quyền; giữ được dấu vết các kỳ đã ghi nhận |
| Worker | Không nhận thêm việc; xử lý công việc đang giữ theo giới hạn; không đánh dấu thành công khi chưa commit |

Đóng HTTP không được hiểu là báo cáo đã mất. Đóng scheduler không được xóa công việc đã ghi nhận. Đóng worker cũng không được mặc nhiên đổi mọi công việc đang làm thành thành công.

### 8.2. Điểm ngắt quyết định cách phục hồi

| Điểm ngắt trong mô hình | Bằng chứng còn lại | Quyết định khi đối chiếu |
|---|---|---|
| Trước khi ghi công việc | Không có bản ghi bền vững | Chưa có cơ sở nói đã tiếp nhận |
| Sau khi ghi công việc, trước giao thông báo | Công việc và outbox | Còn ý định phải giao; chưa phải báo cáo hoàn tất |
| Trong lúc tính toán | Công việc đang xử lý, có thể có phần tạm | Không công khai phần tạm; phục hồi quyền theo hợp đồng |
| Sau commit kết quả, trước ACK | Kết quả thành công | Giao lại phải dùng kết quả cũ |
| Sau ACK hợp lệ | Kết quả và xác nhận đã có | Kết thúc lần thử; vẫn giữ truy vết cần thiết |

Một khoảng chờ kết thúc hữu hạn chỉ hữu ích khi phần việc còn lại cũng có giới hạn. Nếu tác vụ có thể kéo dài vô hạn, không có một khoảng chờ cố định nào bảo đảm luôn hoàn thành. Với báo cáo lớn, thiết kế có thể chia phần và giữ checkpoint gắn với snapshot; checkpoint không đồng nghĩa kết quả cuối cùng đã sẵn sàng.

Để đối chiếu thuật ngữ thư viện: Celery 5.6.2 mô tả warm shutdown mặc định khi nhận `TERM` là chờ tác vụ đang chạy hoàn tất. Soft shutdown được thêm từ 5.5, là giai đoạn chờ có giới hạn trước cold shutdown và không bật mặc định trong tài liệu 5.6.2. Không suy luận mọi kiểu dừng đều có cùng mức bảo vệ. Xem [Worker Shutdown của Celery 5.6.2](https://docs.celeryq.dev/en/v5.6.2/userguide/workers.html#worker-shutdown). Bài không gửi tín hiệu hay thay đổi cấu hình nào.

## 9. Tách tiến trình kéo theo hợp đồng phát hành

Tách vai trò cho phép web, worker và scheduler thay vòng đời riêng, nhưng cũng có nghĩa hai phiên bản có thể cùng tồn tại về mặt thiết kế. Hàng đợi còn có thể giữ thông điệp do phiên bản cũ tạo ra. Vì vậy, không chỉ kiểm tra “web và worker hiện tại cùng phiên bản”.

Các câu hỏi cần trả lời khi duyệt một hồ sơ phát hành:

- Worker mới còn đọc được thông điệp phiên bản 1 đang chờ không?
- Nếu một bên phát thông điệp phiên bản 2, bên nhận cũ sẽ xử lý hay từ chối rõ ràng?
- Mẫu báo cáo mới có làm thay đổi định danh kết quả hay không?
- Một thay đổi trường dữ liệu có làm lần thử cũ ghi trạng thái mà bản mới không hiểu không?
- Khi quay về phiên bản trước, thông điệp và kết quả mới có còn đọc được không?
- Quyền phát sinh lịch có bị nhân đôi trong giai đoạn bàn giao không?

Phiên bản thông điệp và mẫu báo cáo không phải một thứ. Có thể thay cách mã hóa thông điệp mà không đổi kết quả nghiệp vụ, hoặc thay mẫu báo cáo trong khi vẫn giữ cấu trúc thông điệp. Mỗi thay đổi cần quy tắc tương thích riêng.

Trong tình huống của bài, một bản ghi mang `phien_ban_thong_diep: 2` nhưng worker chỉ công bố hỗ trợ phiên bản 1 phải bị nhận diện là không tương thích. Không tự bỏ qua trường lạ rồi coi kết quả là đúng. Đây là bài đọc hợp đồng; không thực hiện phát hành, nâng cấp hay quay lui phiên bản.

## 10. Quan sát đúng đối tượng, tránh kết luận từ một dấu hiệu

Một tiến trình còn tồn tại không chứng minh worker đang tạo được báo cáo. Một tiến trình HTTP trả lời được cũng không chứng minh scheduler còn quyền hoặc công việc đang tiến triển.

Hồ sơ quan sát nên giúp trả lời từng câu hỏi riêng:

| Câu hỏi | Bằng chứng phù hợp |
|---|---|
| Công việc đã được tiếp nhận bền vững chưa? | Bản ghi công việc và ý định giao đã commit |
| Có bị kẹt trước khi giao không? | Bản ghi chờ giao chưa hoàn tất và tuổi của nó |
| Worker có tiến triển không? | Lần chuyển trạng thái hoặc checkpoint hợp lệ gần nhất |
| Có tạo trùng kết quả không? | Số kết quả có hiệu lực theo `job_key`, không phải số lần thử |
| Quyền lập lịch có chồng lấn không? | Hồ sơ chủ hiện tại, thế hệ quyền và các quyết định bị từ chối |
| Kết thúc có sạch về nghiệp vụ không? | Kết quả, quyền xử lý còn treo và trạng thái giao nhận được đối chiếu |

Các trường tối thiểu trong một dòng nhật ký học tập có thể là vai trò, `job_key`, mã lần thử, thế hệ quyền, trạng thái trước/sau, phiên bản thông điệp và mã lý do. Không cần sao chép toàn bộ dữ liệu báo cáo vào nhật ký để biết một lần thử đã bị từ chối do mất quyền.

Một tỷ lệ lỗi thấp cũng có thể gây hiểu nhầm nếu hệ thống không tiếp nhận thêm công việc. Ngược lại, số lần giao nhận tăng không chắc là có nhiều báo cáo hơn; có thể là giao lại công việc đã xong. Phải đọc các tín hiệu cùng trạng thái nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể trong hồ sơ thiết kế |
|---|---|---|
| Mỗi bản HTTP tự có quyền phát kỳ `K01` | Nhân bản web nhân bản cả quyết định lập lịch, sinh nhiều đề nghị cùng báo cáo | Tách quyền lập lịch khỏi vòng đời HTTP; chỉ chấp nhận chủ hiện tại cho lịch đó và vẫn giữ chống trùng theo khóa |
| Dùng mã lần thử A01, A02 làm khóa báo cáo | Mỗi lần giao lại thành một định danh mới nên không nhận ra kết quả đã có | Giữ `bao-cao-kho\|K01\|SNAP-01\|mau-1` làm khóa nghiệp vụ; lưu mã lần thử ở trường riêng |
| Hai worker đều “không thấy kết quả” rồi cùng ghi | Kiểm tra trước không bảo vệ lúc công bố; có cửa sổ cạnh tranh | Yêu cầu tính duy nhất tại nơi lưu cùng chuyển trạng thái có điều kiện, kiểm tra thế hệ quyền lúc commit |
| Coi ACK là bằng chứng đã tạo báo cáo | Xác nhận giao nhận không chứng minh có kết quả bền vững, có thể che mất phần chưa xong | Đối chiếu bản ghi kết quả và trạng thái cùng commit trước khi ghi nhận thành công ở tầng giao nhận |
| Chấp nhận phần tạm 200 cái khi nhận yêu cầu kết thúc | Thiếu R03 nhưng bị gắn nhãn hoàn thành; shutdown làm sai nghĩa của mẫu | Giữ trạng thái chưa hoàn tất, không công bố phần tạm; chỉ thành công khi đủ 220 cái theo ba dòng và lần thử còn quyền |
| Nhận thông điệp phiên bản 2 bằng cách đoán cấu trúc phiên bản 1 | Hợp đồng không tương thích bị che giấu; trường quan trọng có thể bị đọc sai | Ghi rõ phiên bản được hỗ trợ; đánh dấu không tương thích và áp dụng chính sách xử lý đã quy định thay vì đoán |

## Bài thực hành

Không bổ sung hệ thống hay dữ liệu ngoài bài. Bốn bài sau độc lập, chỉ dùng hồ sơ đã cho và nộp bảng hoặc lời giải trên giấy; không chạy mã, tạo lịch hay thay đổi dịch vụ.

### Đề bài

**A. Nhân bản sai vai trò.** Một bản thiết kế có bốn tiến trình HTTP. Mỗi tiến trình tự phát một đề nghị cho `K01`, cùng snapshot và mẫu; hai worker nhận tổng cộng bốn đề nghị. Bản thiết kế chưa có ràng buộc duy nhất theo `job_key`.

1. Vì sao tăng HTTP worker làm tăng nguy cơ trùng?
2. Có thể kết luận chính xác có bốn kết quả cuối cùng chưa?
3. Nêu hai lớp bảo vệ cần có mà không viết cấu hình triển khai.

**B. Đọc hồ sơ E01–E07.** Ghi số lần thử, số kết quả có hiệu lực và tổng vật tư của báo cáo. Xác định sự kiện đầu tiên đủ bằng chứng kết quả đã sẵn sàng.

**C. Phát hiện kết thúc sai.** Một hồ sơ khác ghi: “lần thử C01 tính được R01 và R02, chưa đọc R03; tiến trình nhận yêu cầu kết thúc; C01 ghi thành công và xác nhận thông báo”. Mẫu vẫn là `mau-1` và snapshot vẫn là `SNAP-01`.

1. Kết quả tạm của C01 là bao nhiêu?
2. Vì sao không thể công bố nó như báo cáo hoàn chỉnh?
3. Cần bằng chứng nào trước khi ghi nhận thành công?

**D. Tổng hợp hồ sơ nghiệm thu.** Dùng riêng F01–F05 với `K01`, `SNAP-01`, `mau-1` và worker chỉ hỗ trợ thông điệp phiên bản 1. Xét thêm một phiếu độc lập mang phiên bản thông điệp 2, chưa được xử lý; phiếu này không phải sự kiện tiếp nối F05.

1. Lập bảng ba dòng cho F02, F04, F05, mỗi dòng ghi: trạng thái kết quả, thế hệ có quyền công bố và quyết định chấp nhận hay từ chối.
2. Ghi đủ ba dòng vật tư, tổng, khóa và bằng chứng hiệu lực của kết quả cuối hồ sơ F.
3. Kết luận riêng cách phân loại phiếu phiên bản 2, không giả định đã có bản nâng cấp.

<details>
<summary>Đáp án gợi ý cho bài thực hành A–D</summary>

### Tự đối chiếu

**A.** Bộ lập lịch bị gắn vào vòng đời từng bản HTTP nên cùng một kỳ có nhiều nơi phát sinh đề nghị. Chưa thể kết luận chính xác số kết quả, vì còn phụ thuộc giao nhận và cách worker ghi; chỉ biết có bốn đề nghị và thiết kế thiếu bảo vệ. Hai lớp cần có là một cơ quan lập lịch có hiệu lực cho lịch này và bảo đảm idempotency tại điểm công bố kết quả theo khóa nghiệp vụ.

**B.** Có hai lần thử A01, A02; một kết quả có hiệu lực; tổng 220 cái. E04 là mốc kết quả và trạng thái thành công được commit. E03 chỉ chứng minh đã tính xong trong lần thử, chưa chứng minh đã công bố bền vững.

**C.** Phần tạm là `120 + 80 = 200 cái`, thiếu R03 có 20 cái. Thành công đòi hỏi đủ ba dòng theo mẫu và kết quả hợp lệ được commit với trạng thái bởi lần thử còn quyền. Yêu cầu kết thúc không cho phép đổi định nghĩa “hoàn thành”. Phần chưa xong phải được ghi nhận là chưa hoàn tất để đối chiếu hoặc phục hồi theo hợp đồng, không được che bằng ACK.

**D.** Bảng đối chiếu cần phân biệt quyền và tính toán:

| Mốc | Trạng thái kết quả | Quyền công bố | Quyết định |
|---|---|---|---|
| F02 | Chỉ có phần tạm, chưa thành công | B01 thế hệ 7 bị ngắt; chưa có bằng chứng lần thử khác đã nhận quyền | Không công bố; không suy ra thành công từ phần tạm |
| F04 | Kết quả đủ dữ kiện và đã commit | B02 thế hệ 8, nhận quyền ở F03 | Chấp nhận đúng một kết quả vì công bố bởi chủ hiện tại |
| F05 | Giữ kết quả đã có ở F04 | Thế hệ 8 vẫn là chủ theo hồ sơ | Từ chối quyết định ghi muộn của thế hệ 7; không ghi đè |

Phiếu cuối giữ R01 Bút chì 120 cái, R02 Vở 80 cái, R03 Thước 20 cái, tổng 220 cái và khóa `bao-cao-kho|K01|SNAP-01|mau-1`. Bằng chứng hiệu lực là F04, không phải sự tồn tại của phần tạm ở F02. Phiếu phiên bản 2 là ca không tương thích riêng vì worker chỉ hỗ trợ phiên bản 1; phải ghi rõ lý do và theo chính sách đã định, không đoán nội dung, không coi là thành công hay cộng thêm vào báo cáo F.

</details>

## Câu hỏi tự kiểm tra

1. Một coroutine được khởi tạo trong web có chứng minh công việc tồn tại độc lập với vòng đời web không? Vì sao?
2. Một cơ quan lập lịch có hiệu lực có đồng nghĩa chỉ được có một worker tác vụ không?
3. Tại sao đổi mã thông báo không nhất thiết làm đổi `job_key`, nhưng đổi mẫu báo cáo có thể làm đổi khóa?
4. Tại sao có số thế hệ trong nhật ký vẫn chưa chứng minh cơ chế fencing có tác dụng?
5. Phản hồi `202 Accepted` và trạng thái `THÀNH_CÔNG` khác nhau ở bằng chứng nào?
6. Tại sao phiên bản thông điệp và phiên bản mẫu báo cáo cần được xét riêng trong hợp đồng phát hành?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Không. Coroutine vẫn nằm trong vòng đời tiến trình web; cần xem công việc đã được ghi bền vững và vai trò nào chịu trách nhiệm sau khi web dừng, thay vì suy từ từ khóa `async`.
2. Không. Cơ quan lập lịch quyết định phát sinh công việc cho một lịch; nhiều worker có thể xử lý các công việc độc lập. Số lượng worker không cấp thêm quyền phát sinh cùng kỳ.
3. Mã thông báo nhận diện việc giao nhận, có thể khác qua các lần giao cùng công việc. Mẫu quyết định nội dung đầu ra, nên đổi mẫu có chủ ý là thay định danh báo cáo trong hợp đồng khóa của bài.
4. Nhật ký chỉ ghi nhãn. Fencing chỉ bảo vệ khi nơi nhận quyết định kiểm tra quyền hiện tại và từ chối thế hệ cũ tại điểm ghi; nếu vẫn chấp nhận ghi muộn thì nhãn không ngăn được ghi đè.
5. `202 Accepted` không chứng minh xử lý đã xong. Theo thiết kế của bài, tiếp nhận cần công việc và ý định giao đã lưu bền vững, còn thành công cần kết quả hợp lệ và trạng thái cùng commit bởi lần thử còn quyền.
6. Phiên bản thông điệp quy định cách đọc dữ liệu trao đổi, còn mẫu quy định kết quả nghiệp vụ. Có thể đổi một thứ mà giữ thứ kia; gộp chúng sẽ bỏ sót khả năng worker cũ không đọc được thông điệp hoặc tái dùng nhầm báo cáo khác mẫu.

</details>

## Checklist trước khi xuất bản

- [ ] Sơ đồ phân biệt rõ HTTP worker, worker tác vụ và cơ quan lập lịch; không gắn quyền phát kỳ vào mỗi bản HTTP.
- [ ] Hồ sơ xác định một chủ thể có quyền hiện tại cho lịch `bao-cao-kho` và nêu cách nhận diện quyết định từ chủ cũ.
- [ ] Khóa giữ đủ loại báo cáo, `K01`, `SNAP-01`, `mau-1`; mã lần thử và mã thông báo không thay thế khóa.
- [ ] Bằng chứng tiếp nhận gồm công việc cùng outbox đã commit; không dùng danh sách trong RAM làm bằng chứng bền vững.
- [ ] Điểm công bố có điều kiện kiểm tra quyền hiện tại và tính duy nhất theo khóa, không chỉ “đọc thấy chưa có”.
- [ ] Phiếu hoàn chỉnh chứa R01 120 cái, R02 80 cái, R03 20 cái đúng thứ tự và tổng 220 cái cùng đơn vị.
- [ ] E04 được nhận diện là commit kết quả; E06–E07 không tạo thêm báo cáo dù có thêm lần thử.
- [ ] F05 bị từ chối do thế hệ cũ; phần tạm và phiếu 200 cái không bị công bố thành công.
- [ ] Quy tắc shutdown không ghi thành công trước commit và giữ được bằng chứng phần việc chưa hoàn tất.
- [ ] Lỗi dữ liệu, lỗi tạm thời, hết ngân sách thử và không tương thích phiên bản được phân loại riêng, không thử lại vô hạn.
- [ ] Hợp đồng xét riêng phiên bản thông điệp với mẫu báo cáo, kể cả trường hợp bản cũ còn phải đọc dữ liệu đang chờ.
- [ ] Toàn bộ bài giải chỉ dùng hồ sơ tổng hợp ngoại tuyến; không chứa thông tin đăng nhập, kết nối, lịch hay dịch vụ đã kích hoạt.

## Kết luận

Tách HTTP, worker và lập lịch là tách quyền quyết định và vòng đời, không chỉ tách tên tệp Python. Một cơ quan lập lịch giảm việc phát sinh trùng; định danh nghiệp vụ ổn định, lưu trữ bền vững và công bố có điều kiện bảo vệ trước các lần giao lại. Shutdown và thay phiên bản phải giữ nguyên các bảo đảm đó. Trong mọi hồ sơ, hãy hỏi riêng: **ai được tạo công việc, ai được ghi kết quả và bằng chứng bền vững nào cho thấy báo cáo đã hoàn thành?**

Các liên kết trong bài là nguồn sơ cấp để đối chiếu thuật ngữ. Những chi tiết riêng của Celery được giới hạn ở tài liệu 5.6.2, không khẳng định đó là phiên bản mới nhất; ASGI được đối chiếu theo Lifespan Protocol 2.0. Bộ dữ liệu, định danh và các hồ sơ E/F là ví dụ tự chứa của bài, không phải nhật ký của một dịch vụ đang hoạt động.

## Tài liệu tham khảo

- [ASGI Lifespan Protocol 2.0](https://asgi.readthedocs.io/en/stable/specs/lifespan.html): tra phạm vi sự kiện startup/shutdown theo event loop và môi trường nhiều tiến trình; không xem startup là quyền lập lịch duy nhất toàn ứng dụng.
- [Celery 5.6.2 — Periodic Tasks](https://docs.celeryq.dev/en/v5.6.2/userguide/periodic-tasks.html#introduction): tra ranh giới scheduler với worker và cảnh báo trùng lịch, chồng lấn tác vụ.
- [Celery 5.6.2 — Tasks](https://docs.celeryq.dev/en/v5.6.2/userguide/tasks.html#tasks): tra yêu cầu idempotency cùng ngữ nghĩa và giới hạn của xác nhận muộn `acks_late`.
- [Celery 5.6.2 — Worker Shutdown](https://docs.celeryq.dev/en/v5.6.2/userguide/workers.html#worker-shutdown): tra các kiểu kết thúc worker; đối chiếu vì sao không coi mọi kiểu dừng là cùng bảo đảm hoàn thành.
- [RFC 9110 — 15.3.3, 202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): tra ý nghĩa phản hồi đã tiếp nhận nhưng chưa hoàn tất, phân biệt với commit kết quả nghiệp vụ.
