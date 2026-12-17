# Rolling update, blue-green hoặc canary theo năng lực hạ tầng

> **Trọng tâm bài học:** lựa chọn rolling update, blue-green hoặc canary bằng ma trận tương thích, bảng dung lượng từng mốc và bằng chứng theo phiên bản. **Nguyên tắc cốt lõi:** chỉ kết luận tiếp tục khi cả cửa tương thích, năng lực và bằng chứng đều đạt; thiếu bằng chứng phải giữ nguyên, còn vi phạm điều kiện cứng phải hủy phương án trên giấy.

## Mục tiêu học tập

- Phân biệt rolling update, blue-green và canary bằng cơ chế chuyển đổi, không bằng lời hứa “không downtime”.
- Tính khả năng chứa đồng thời phiên bản cũ, mới và phần tài nguyên dự phòng.
- Kiểm tra tương thích dữ liệu, API và thông điệp trước khi cân nhắc đổi phiên bản.
- Viết quyết định tiếp tục, giữ nguyên hoặc hủy dựa trên bằng chứng có ngưỡng rõ ràng.

Một bản phát hành Python có thể vượt qua kiểm thử nhưng vẫn không phù hợp để thay thế ngay toàn bộ phiên bản đang phục vụ. Tiến trình mới cần bộ nhớ, kết nối cơ sở dữ liệu và thời gian khởi động; phiên bản cũ có thể còn giữ phiên người dùng, yêu cầu đang xử lý hoặc công việc nền. Chọn chiến lược rollout là chọn cách hai phiên bản cùng tồn tại, cách phân phối yêu cầu và điều kiện dừng, không chỉ chọn tên một tính năng của nền tảng.

**Phạm vi thực hành:** đây là bài tập quyết định ngoại tuyến cho ứng dụng danh mục tài liệu do nhóm học tập tự sở hữu. Toàn bộ dung lượng, lưu lượng, phiên bản A/B, mã bằng chứng và số đo bên dưới đều do giáo trình dựng lên. Chúng không đến từ một hệ thống thật, không phải kết quả benchmark và không phải khuyến nghị cấu hình sản xuất. Chỉ đọc bảng, tính trên giấy và lập biên bản. Không triển khai, tạo lưu lượng, thử bão hòa, truy cập dịch vụ hay thực thi cấu hình nào. Không cần endpoint, tài khoản hoặc thông tin xác thực.

## 1. Ba câu hỏi phải trả lời trước khi chọn

### Thay cái gì?

Với ứng dụng Python, đơn vị thay thế có thể là một tiến trình WSGI/ASGI, một container hoặc một nhóm tiến trình nằm trong một bản sao dịch vụ. Phải thống nhất đơn vị trước khi tính. Bốn worker trong một container không tương đương bốn container độc lập về tài nguyên, vòng đời hay khả năng chịu lỗi.

Trong bài, **một bản sao web** là một đơn vị chạy ứng dụng có ngân sách tài nguyên và kết nối riêng. Những con số cho một bản sao đã bao gồm cấu hình worker giả định của nó. Không nhân thêm worker lần thứ hai.

### Khi nào người dùng thấy thay đổi?

- **Deployment** đưa tạo phẩm phần mềm vào một môi trường.
- **Rollout** tổ chức quá trình chuyển từ phiên bản đang dùng sang phiên bản mới.
- **Release** làm thay đổi khả dụng với người dùng hoặc nhóm người dùng.

Ba việc có thể xảy ra cùng lúc nhưng không bắt buộc. Một nhóm green đã tồn tại chưa có nghĩa người dùng đã được chuyển sang đó. Một cờ tính năng tắt có thể che một chức năng mới, nhưng không che được lỗi khởi động, thay đổi schema hoặc tăng mức dùng bộ nhớ của chính tiến trình.

### Nếu có lỗi, quay về cái gì?

“Quay về A” chỉ có nghĩa nếu A còn chạy được với dữ liệu, thông điệp và cấu hình hiện tại. Đưa yêu cầu trở lại A không tự hoàn tác những bản ghi B đã ghi. Khôi phục ứng dụng, xử lý dữ liệu sai và khôi phục một bản sao lưu là ba quyết định khác nhau.

Sơ đồ dưới đây chỉ mô tả luồng duyệt hồ sơ ngoại tuyến. Mỗi nhánh kết thúc bằng một kết luận trên giấy, không kích hoạt thay bản sao hoặc chuyển yêu cầu.

```mermaid
flowchart TD
    A["Chốt phiên bản và các giả định"] --> B{"Ma trận tương thích đạt?"}
    B -->|Không| H["Hủy phương án và ghi điều kiện vi phạm"]
    B -->|Có| C{"Dung lượng toàn đường đi đạt?"}
    C -->|Không| H
    C -->|Có| D["Đối chiếu bảng bằng chứng A và B"]
    D --> E{"Có vi phạm ngưỡng cứng?"}
    E -->|Có| H
    E -->|Không| F{"Đủ mẫu và hai cửa sổ hợp lệ?"}
    F -->|Không| I["Giữ nguyên hồ sơ đến hạn bằng chứng"]
    F -->|Có| G["Ghi kết luận được xét tiếp tục"]
    I --> J{"Đã hết hạn mà vẫn thiếu?"}
    J -->|Có| H
    J -->|Chưa| D
```

## 2. So sánh theo cơ chế và điều kiện sử dụng

| Chiến lược | Cách chuyển đổi | Năng lực cần có | Đánh đổi chính |
|---|---|---|---|
| Rolling update | Thay từng phần nhóm A bằng B; có giai đoạn A và B cùng phục vụ | Bộ quản lý vòng đời, kiểm tra sẵn sàng, ngân sách cho phần tăng thêm hoặc khả năng chấp nhận giảm số bản sao | Ít nhân đôi tài nguyên hơn blue-green đầy đủ, nhưng pha trộn phiên bản kéo dài; quay lại cũng là một quá trình thay thế |
| Blue-green | Giữ nhóm A và chuẩn bị nhóm B riêng; đổi nhóm nhận yêu cầu sau khi B đủ điều kiện | Chỗ cho hai nhóm đủ công suất, cách chuyển tuyến đáng tin cậy, thời gian giữ nhóm cũ | Đổi tuyến có thể nhanh hơn việc dựng lại A, nhưng chi phí đồng tồn tại cao và lỗi dữ liệu dùng chung vẫn còn |
| Canary | Cho B nhận một phần yêu cầu hoặc một nhóm người dùng trước; chỉ mở rộng khi bằng chứng đạt | Phân phối được nhóm thử, phân biệt số đo A/B, mẫu đủ và năng lực cho từng bước | Hạn chế phạm vi tiếp xúc ban đầu, nhưng phức tạp hơn và không chứng minh được lỗi chỉ xuất hiện ở mức sử dụng khác |

Không có thứ tự “rolling kém, blue-green tốt, canary tốt nhất”. Một canary không có số đo theo phiên bản dễ gây cảm giác an toàn giả. Một blue-green thiếu ngân sách kết nối cơ sở dữ liệu có thể không khả thi dù còn nhiều RAM.

Các chiến lược cũng có thể kết hợp: nhóm B được đưa vào theo kiểu rolling, rồi được mở tỷ lệ tiếp nhận theo kiểu canary. Khi đó phải kiểm tra cả quy tắc thay bản sao lẫn quy tắc phân phối yêu cầu; tên chiến lược không thay thế hai phép kiểm tra này.

## 3. Cửa tương thích: kiểm tra trước cửa dung lượng

Tất cả chiến lược có giai đoạn hai phiên bản tồn tại đều cần một cửa tương thích. Blue-green không loại bỏ cửa này: kết nối cũ có thể chưa kết thúc, công việc nền vẫn tồn tại và cơ sở dữ liệu thường được dùng chung.

### 3.1. Ma trận dữ liệu của ứng dụng mẫu

Ứng dụng quản lý tài liệu có trường `title`. B bổ sung trường tùy chọn `note`; đây là phần mở rộng, không phải đổi tên `title`.

- **D0:** schema chỉ có dữ liệu cũ, chưa có `note`.
- **D1:** giữ nguyên `title`, thêm `note` cho phép rỗng. A không cần biết trường mới. B vẫn giữ nguyên hợp đồng của `title`, đọc được `note` rỗng.
- **D2:** giả định một thay đổi tương lai đã bỏ `title`. D2 được đưa vào để nhận diện trường hợp không được phép quay lại, không phải bước tiếp theo cần thực hiện.

| Mã ứng dụng | D0 | D1 | D2 |
|---|---|---|---|
| A: cần `title`, không sử dụng `note` | Tương thích | Tương thích theo giả định A bỏ qua cột mới | Không tương thích |
| B: cần `title` và cột `note`, chấp nhận giá trị `note` rỗng | Không tương thích | Tương thích | Không tương thích |

Kết luận trên giấy: A và B chỉ được cân nhắc chạy chung trên D1. Nếu D0 chưa được mở rộng, không chọn canary để “thử xem B có chạy không”. Nếu D2 đã xuất hiện, không có đường quay lại A hoặc B trong ma trận này.

Đây là tư duy **expand–migrate–contract**:

1. Mở rộng cấu trúc theo cách bản cũ còn chấp nhận được.
2. Chuyển ứng dụng và dữ liệu qua nhiều bước tương thích, với bằng chứng riêng cho từng bước.
3. Chỉ thu hẹp cấu trúc cũ sau khi mọi thành phần cũ đã rời đi và cửa quay lại liên quan đã đóng theo quyết định được duyệt.

Không gộp bước phá vỡ tương thích vào cùng quyết định chuyển tuyến chỉ để giảm số lần phát hành. Nếu cần thay đổi dữ liệu không thể quay lại, bài toán phải có kế hoạch riêng; không gọi thao tác đổi tuyến là “rollback toàn bộ”.

### 3.2. Ngoài schema còn những hợp đồng nào?

| Thành phần | Giả định của ví dụ | Bằng chứng ngoại tuyến cần có |
|---|---|---|
| API | B giữ trường phản hồi cũ, chỉ thêm `note` tùy chọn | Bảng hợp đồng cho client cũ và mới; không chỉ ảnh giao diện |
| Hàng đợi | Thông điệp Q1 thêm trường tùy chọn; cả consumer A và B đều bỏ qua trường chưa dùng | Ma trận producer A/B với consumer A/B cho cả Q0 và Q1 |
| Phiên người dùng | A và B đọc được cùng định dạng phiên và cấu hình liên quan | Bảng tình huống phiên được tạo bởi A rồi đọc bởi B, và chiều ngược lại |
| Cache | Định dạng dùng chung không bị B thay bằng dạng A không hiểu | Danh sách khóa, định dạng và quy tắc hết hạn giả định |
| Công việc nền | Có định danh công việc để tránh áp dụng lặp; phiên bản cũ đọc được dữ liệu B tạo | Bảng đầu vào/đầu ra và kết quả mong đợi khi nhận lại cùng công việc |
| Tạo phẩm Python | A và B gắn với tạo phẩm, phụ thuộc và cấu hình đã xác định | Biên bản phiên bản tạo phẩm; không dựa vào nhãn có thể bị thay nội dung |

Các ô “tương thích” là giả định phải được chứng minh trong dự án, không phải đặc tính mặc định của Python, JSON hay một framework. Ví dụ, nếu consumer A từ chối mọi trường lạ, Q1 không còn tương thích và quyết định phải dừng ở cửa này.

Việc khởi động nhiều bản sao cũng không phải lý do để mỗi bản tự thay schema. Tài liệu FastAPI lưu ý những bước trước khi khởi động, như migration, thường cần một tiến trình chịu trách nhiệm để tránh công việc nhạy cảm bị lặp song song. [FastAPI: các bước trước khi khởi động](https://fastapi.tiangolo.com/deployment/concepts/#previous-steps-before-starting).

## 4. Mô hình dung lượng ngoại tuyến

### 4.1. Bộ dữ kiện tự chứa

Mỗi hồ sơ hạ tầng trong bài là một lựa chọn độc lập cho cùng ứng dụng mẫu, không cộng chúng lại thành một cụm lớn.

| Ký hiệu | Giá trị giả định | Ý nghĩa |
|---|---:|---|
| `N` | 4 bản sao A | Nhóm đang phục vụ theo kế hoạch |
| `D` | 90 yêu cầu/giây | Nhu cầu thiết kế giả định, không phải lưu lượng sẽ tạo |
| `R` | 15 yêu cầu/giây | Phần dự phòng nhu cầu bắt buộc trong phép tính |
| `qA`, `qB` | 30 yêu cầu/giây/bản sao | Mức phục vụ được phân bổ trong mô hình; không phải giới hạn bão hòa |
| Tài nguyên một bản sao | 0,5 vCPU và 512 MiB RAM | Ngân sách giả định đã bao gồm worker và chi phí bên trong bản sao |
| Kết nối tối đa một bản sao | 10 | Giới hạn tổng cho các tiến trình bên trong bản sao, không phải 10 cho mỗi worker |
| Ngân sách DB | 120 kết nối | Trần phân bổ giả định cho toàn bộ thành phần liên quan |
| Kết nối cho phần ngoài web | 20 | Đã giữ cho worker nền và thành phần khác |
| `T` | 1 slot | Quỹ bảo thủ cho một bản sao chờ kết thúc hoặc thay thế; không được tính vào công suất phục vụ |

Một **slot** chứa được một bản sao theo ngân sách trên. Số slot của từng hồ sơ đã trừ phần cho hệ điều hành và các thành phần không thuộc web. Nó không chỉ là thương số của tổng RAM: còn phải có vị trí đặt phù hợp, CPU và các ràng buộc khác. Bài giả định những điều kiện này đã được quy đổi vào số slot.

| Hồ sơ | Slot web khả dụng | Khả năng phân phối yêu cầu và quan sát |
|---|---:|---|
| Hẹp | 4 | Phân phối thông thường; không có tỷ trọng A/B có thể kiểm chứng |
| Vừa | 6 | Phân phối thông thường; có số đo theo bản phát hành |
| Rộng | 9 | Có tỷ trọng A/B kiểm chứng được và số đo tách riêng |

Quỹ `T = 1` là **chính sách của bài toán**, không phải mặc định của một controller. Nếu kế hoạch có thể có hai bản sao chờ kết thúc cùng lúc thì mô hình phải đổi thành `T ≥ 2`. Không được giữ `T = 1` chỉ để làm phép tính vừa tài nguyên.

### 4.2. Các điều kiện cần giữ

Với giả định mức phục vụ cộng được và yêu cầu phân bố đúng như kế hoạch:

```text
Nhu cầu có dự phòng = D + R = 90 + 15 = 105 yêu cầu/giây
Số bản sao phục vụ tối thiểu = làm tròn lên(105 / 30) = 4

Công suất các bản sao thực sự sẵn sàng nhận yêu cầu ≥ 105
Số slot nhóm A + số slot nhóm B + T ≤ số slot khả dụng
20 + 10 × (số slot nhóm A + số slot nhóm B + T) ≤ 120 kết nối
```

Dòng kết nối tính trường hợp quỹ `T` được sử dụng và bản đó vẫn giữ pool. Nếu một bản đang khởi động đã giữ kết nối nhưng chưa phục vụ, vẫn phải tính phần kết nối của nó. Ngược lại, không cộng công suất của bản chưa sẵn sàng vào vế phục vụ.

Không suy ra năng lực của B bằng cách đếm bản sao nếu B có cấu hình worker, RAM hoặc truy vấn khác A. Tài liệu FastAPI giải thích các worker là nhiều tiến trình và thông thường không dùng chung bộ nhớ; thêm worker có thể tăng tổng bộ nhớ cần dùng. Vì vậy, thay worker phải kéo theo xét lại ngân sách một bản sao, không phải là cách tăng công suất miễn phí. [FastAPI: tiến trình và bộ nhớ](https://fastapi.tiangolo.com/deployment/concepts/#replication-processes-and-memory).

## 5. Rolling update: kiểm tra điểm yếu nhất, không chỉ điểm kết thúc

Một kế hoạch rolling mẫu trên giấy giữ ít nhất bốn bản sao phục vụ và chỉ chuẩn bị thêm một bản B tại một thời điểm. Các hàng dưới đây là các mốc logic; không phải lịch thao tác hay cam kết rằng nền tảng luôn đi qua đúng những mốc này.

| Mốc | A đang phục vụ | B đang phục vụ | B đang chuẩn bị | Công suất phục vụ | Slot chính |
|---|---:|---:|---:|---:|---:|
| Ban đầu | 4 | 0 | 0 | 120 | 4 |
| Chuẩn bị B đầu tiên | 4 | 0 | 1 | 120 | 5 |
| B đã đủ điều kiện, A đầu tiên đã rời nhóm phục vụ | 3 | 1 | 0 | 120 | 4 |
| Chuẩn bị B tiếp theo | 3 | 1 | 1 | 120 | 5 |
| Hoàn tất trên mô hình | 0 | 4 | 0 | 120 | 4 |

Đơn vị công suất là yêu cầu/giây. Đỉnh slot chính là 5; cộng quỹ `T = 1` thành **6 slot**. Đỉnh kết nối theo ngân sách là `20 + 6 × 10 = 80`, không vượt 120.

- Hồ sơ Vừa đáp ứng mô hình này: đủ 6 slot và ngân sách DB.
- Hồ sơ Hẹp không đáp ứng. Nếu sửa thành dừng một A trước để dành chỗ, pha yếu chỉ còn `3 × 30 = 90`, nhỏ hơn yêu cầu 105 có dự phòng.
- Không thể làm cho hồ sơ Hẹp đạt điều kiện bằng cách xóa `R` sau khi đã chốt kế hoạch. Lựa chọn đúng là hoãn, bổ sung năng lực hoặc có một kế hoạch gián đoạn được chấp thuận riêng.

### Liên hệ với Kubernetes, không phải manifest để áp dụng

Trong Deployment của Kubernetes, `maxUnavailable` giới hạn số Pod có thể không khả dụng; tỷ lệ phần trăm được làm tròn xuống. `maxSurge` cho phép số Pod tăng thêm; tỷ lệ được làm tròn lên. Hai giá trị không được đồng thời bằng 0. Với bốn bản sao, 25% tương ứng một Pod cho mỗi phép tính. Vì thế không nên suy “mặc định là an toàn” khi bài toán cần luôn đủ bốn bản phục vụ.

Pod đang kết thúc còn có thể giữ tài nguyên, nên `N + maxSurge` không phải trần tài nguyên tuyệt đối trong mọi thời điểm. `progressDeadlineSeconds` báo thiếu tiến triển; nó không tự khôi phục phiên bản cũ. Các ngữ nghĩa này đã được đối chiếu ở tài liệu chính thức, không suy từ hành vi của một cụm cụ thể. [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Những trường trên là minh họa khái niệm. Bài không giả định phiên bản Kubernetes/Argo/FastAPI nào đang được cài, không dùng trường thử nghiệm và không cung cấp cấu hình triển khai. Nếu đánh giá một phiên bản nền tảng cụ thể, cần dùng tài liệu đúng phiên bản đó trước khi chuyển các con số trên giấy thành cấu hình.

## 6. Blue-green: đủ hai nhóm nhưng chưa đủ mọi điều kiện

Trong ví dụ đầy đủ, blue là A với bốn bản sao, green là B cũng có bốn bản sao.

```text
Trước chuyển:   A nhận phần yêu cầu người dùng; B đã có đủ năng lực dự kiến.
Khi chuyển:     quyền nhận yêu cầu mới chuyển sang B; yêu cầu cũ còn có vòng đời riêng.
Cửa quay lại:   giữ A đủ năng lực và còn tương thích; chưa loại bỏ cấu trúc A cần.
Sau chấp thuận: kết thúc giai đoạn giữ A theo tiêu chí đã ghi trong kế hoạch.
```

Ngân sách bảo thủ là `4 + 4 + 1 = 9 slot`, và `20 + 9 × 10 = 110` kết nối. Hồ sơ Rộng đáp ứng hai phép tính; hồ sơ Vừa không đáp ứng phương án blue-green đầy đủ này.

Một green chỉ có một bản sao có thể dùng để xem xét một số điều kiện chuẩn bị, nhưng không có năng lực tiếp nhận toàn bộ nhu cầu 105 trong mô hình. “Có hai màu” không đồng nghĩa “đủ năng lực để đổi nhóm”. Nhân đôi lớp web cũng không đồng nghĩa nhân đôi cơ sở dữ liệu, hàng đợi và giới hạn phụ thuộc phía sau.

Không coi đổi tuyến là tức thời tuyệt đối. Tài liệu Argo Rollouts mô tả độ trễ lan truyền khi thay selector của Service và lý do giữ nhóm cũ trong khoảng chờ trước khi giảm nhóm đó. Đây là một ví dụ cụ thể cho việc phải tính thời gian đồng tồn tại, không phải bằng chứng mọi hạ tầng đều có cùng thời gian chuyển. [Argo Rollouts: BlueGreen](https://argoproj.github.io/argo-rollouts/features/bluegreen/).

Bằng chứng mong đợi cho phương án này phải phân biệt:

- Green đã sẵn sàng ở cấp tiến trình và đáp ứng hợp đồng ứng dụng.
- Green có ngân sách nhận toàn bộ nhu cầu dự kiến, không chỉ đủ một yêu cầu kiểm tra.
- Các yêu cầu còn ở A và các kết nối dài có quy tắc kết thúc rõ ràng.
- A vẫn đọc được dữ liệu B ghi trong cửa quay lại.
- Nhóm được giữ để quay lại thật sự có đủ năng lực, không chỉ còn tạo phẩm trên kho lưu trữ.

## 7. Canary: tách tỷ trọng yêu cầu khỏi số bản sao

### 7.1. Một B không tự động là canary 10%

Nếu A có bốn bản sao và B có một, phân phối đều trên năm bản sao chỉ tạo tỷ lệ xấp xỉ 20% cho B theo giả định đơn giản. Nó không chứng minh B nhận đúng 10%. Kết nối giữ lâu, phiên gắn với một nhóm và công việc có thời lượng khác nhau còn làm mức sử dụng lệch thêm.

Tài liệu Argo Rollouts nêu rằng khi không có traffic management, tỷ lệ canary được xấp xỉ bằng số bản sao; kiểm soát chi tiết hơn cần khả năng quản lý lưu lượng tương ứng. Không dùng một con số tỷ trọng trong kế hoạch làm bằng chứng tỷ trọng thực tế đã đạt. [Argo Rollouts: Canary](https://argoproj.github.io/argo-rollouts/features/canary/).

Trong mô hình dưới đây, hồ sơ Rộng **được giả định** có bộ phân phối tỷ trọng kiểm chứng được. Tỷ trọng `f` là phần yêu cầu vào B; nó không nhất thiết là cùng tỷ lệ người dùng hoặc cùng tỷ lệ chi phí xử lý. Nếu một nhóm người dùng có tác vụ nặng hơn, phải lập mô hình nhu cầu của nhóm đó riêng.

### 7.2. Kiểm tra toàn bộ đường đi, không chỉ bước đầu

Để giữ cửa quay lại đơn giản, kế hoạch mẫu giữ đủ bốn A trong suốt các mức canary. Mỗi nhóm được phân bổ một phần của cả nhu cầu và dự phòng:

```text
Năng lực B cần có ≥ f × 105
Năng lực A cần có ≥ (1 − f) × 105
Số B tối thiểu = làm tròn lên(f × 105 / 30)
```

| Tỷ trọng B giả định | Nhu cầu có dự phòng của B | Số B tối thiểu | Số A vẫn giữ | Tổng slot kể cả T | Kết nối theo ngân sách |
|---|---:|---:|---:|---:|---:|
| 10% | 10,5 | 1 | 4 | 6 | 80 |
| 25% | 26,25 | 1 | 4 | 6 | 80 |
| 50% | 52,5 | 2 | 4 | 7 | 90 |
| 75% | 78,75 | 3 | 4 | 8 | 100 |
| 100% trong cửa quay lại | 105 | 4 | 4 | 9 | 110 |

Nhu cầu được ghi bằng yêu cầu/giây. Các mức tỷ trọng chỉ là các hàng để đánh giá trên giấy, không phải lịch cần thực hiện.

Hồ sơ Vừa có 6 slot, nên dù giả sử bổ sung được bộ phân phối tỷ trọng, nó cũng chỉ chứa được hai hàng đầu trong kế hoạch **giữ nguyên bốn A**. Không thể phê duyệt cả canary bằng chứng “bước 10% vừa tài nguyên”. Hồ sơ Rộng chứa được đường đi này theo các giả định đã cho.

Một kế hoạch khác có thể giảm A khi tăng B để bớt tài nguyên, nhưng khi hủy, phần A còn lại có thể không tiếp nhận được toàn bộ yêu cầu ngay. Muốn lựa chọn đó phải đánh giá lại thời gian phục hồi năng lực, điểm yếu của từng bước và quỹ tài nguyên. Không được dùng kết quả của kế hoạch giữ bốn A để bảo đảm cho kế hoạch đã giảm A.

Nếu B chỉ được phân bổ `qB = 24` thay vì 30, B cuối cùng cần `làm tròn lên(105 / 24) = 5` bản sao. Giữ bốn A và một slot dự phòng khi đó cần `4 + 5 + 1 = 10 slot`, vượt hồ sơ Rộng. Đây là lý do phải ghi giả định năng lực theo phiên bản, không lấy “đếm đủ bốn B” làm tiêu chí hoàn tất.

## 8. Cửa bằng chứng: tiếp tục, giữ nguyên hay hủy?

### 8.1. Định nghĩa trước khi nhìn bảng

Ba quyết định trong bài có ý nghĩa:

- **TIẾP TỤC:** đủ bằng chứng cho mức hiện tại và đủ điều kiện của mức kế tiếp; chỉ là kết luận trên giấy.
- **GIỮ NGUYÊN:** chưa thấy vi phạm nhưng bằng chứng còn thiếu, mất số đo hoặc chưa đủ mẫu; không tự tăng tỷ trọng chỉ vì hết thời gian chờ.
- **HỦY PHƯƠNG ÁN:** đã vi phạm điều kiện cứng hoặc không còn đường đi khả thi; ghi lại điều kiện khôi phục được phép và báo người chịu trách nhiệm trong biên bản giả định.

Việc thiếu bằng chứng không đồng nghĩa thất bại ứng dụng, nhưng cũng không phải thành công. Đặt trước thời hạn cho trạng thái giữ nguyên; nếu hết thời hạn mà chưa giải được điều kiện thiếu, phương án không được tự tiếp tục.

### 8.2. Bộ ngưỡng của bài tập

Các ngưỡng sau do giáo trình chọn để luyện lập luận, không phải SLO phổ quát:

| Cửa | Điều kiện để được xét tiếp tục | Khi không đạt |
|---|---|---|
| Tương thích | Mọi ô cần thiết trong ma trận A/B, dữ liệu và thông điệp đều đạt | Hủy phương án pha trộn phiên bản |
| Năng lực | Bước hiện tại và bước kế tiếp đều giữ các bất đẳng thức dung lượng | Không chuyển sang bước thiếu năng lực |
| Mẫu quan sát | Ít nhất 1.000 bản ghi yêu cầu của B trong mỗi cửa sổ 5 phút; hai cửa sổ hợp lệ liên tiếp | Giữ nguyên; hết hạn bằng chứng thì hủy đề xuất |
| Lỗi yêu cầu | Tỷ lệ lỗi B ≤ 1% **và** không cao hơn A quá 0,3 điểm phần trăm trong cùng cửa sổ | Hủy khi vi phạm; không lấy trung bình nhiều cửa sổ để che vi phạm |
| Độ trễ | p95 của B ≤ 250 ms **và** ≤ 1,2 lần p95 của A trong cùng cửa sổ | Hủy khi vi phạm |
| Đúng dữ liệu | Không có bản ghi sai bất biến nghiệp vụ hoặc công việc bị áp dụng lặp trong tập bằng chứng | Hủy ngay, xem xét dữ liệu riêng; không coi đổi tuyến là sửa dữ liệu |
| Khả năng quan sát | Có nhãn phiên bản, cửa sổ, số mẫu và định nghĩa lỗi nhất quán | Giữ nguyên; không đi tiếp với số đo tổng không tách A/B |

Lỗi yêu cầu ở đây là lỗi máy chủ hoặc timeout trên tổng số yêu cầu được ghi nhận; các lỗi do client nhập không hợp lệ được thống kê riêng. p95 là độ trễ mà ít nhất 95% mẫu trong tập không vượt qua. Không lấy trung bình hai p95 để tạo p95 toàn hệ thống. “Điểm phần trăm” là hiệu của hai tỷ lệ: từ 0,2% lên 0,5% là tăng 0,3 điểm phần trăm, không phải tăng tương đối 0,3%.

Mẫu đủ theo ngưỡng bài tập chỉ đủ để áp dụng quy tắc bài tập, không chứng minh lỗi hiếm không tồn tại. A và B còn phải có tập công việc so sánh được; nếu B chỉ nhận yêu cầu đọc nhẹ còn A nhận cả thao tác nặng, phép so sánh trực tiếp cần được phân nhóm lại.

### 8.3. Đọc các cửa sổ tổng hợp giả lập

Trong bảng này B có tỷ trọng yêu cầu 10%. Mỗi hàng là một cửa sổ giả định 5 phút độc lập về phép thống kê. H1–H3 là chuỗi để xét hai lần đạt liên tiếp; X là nhánh thay thế, không nối sau H3. Không có yêu cầu nào thực sự được gửi để tạo bảng.

| Cửa sổ | A: lỗi/tổng mẫu | p95 A | B: lỗi/tổng mẫu | p95 B | Kết luận theo ngưỡng |
|---|---|---:|---|---:|---|
| H1 | 11/5.400 | 180 ms | 0/600 | 190 ms | Giữ nguyên: thiếu mẫu B dù chưa thấy lỗi |
| H2 | 18/9.000 | 180 ms | 3/1.000 | 205 ms | Đạt cửa sổ thứ nhất; chưa đủ hai cửa sổ |
| H3 | 18/9.000 | 180 ms | 4/1.000 | 210 ms | Đạt cửa sổ thứ hai; được xét tiếp tục nếu cửa khác cũng đạt |
| X | 18/9.000 | 180 ms | 10/1.000 | 205 ms | Hủy: lỗi B tăng 0,8 điểm phần trăm so với A |

Tự đối chiếu:

- H2: A lỗi 0,2%; B lỗi 0,3%; chênh 0,1 điểm phần trăm. Ngưỡng p95 so với A là `180 × 1,2 = 216 ms`, nên 205 ms đạt.
- H3: B lỗi 0,4%; chênh 0,2 điểm phần trăm. 210 ms vẫn không vượt 216 ms và không vượt 250 ms.
- X: B lỗi đúng 1%, đạt điều kiện tuyệt đối nhưng không đạt điều kiện chênh lệch; dấu **và** trong bộ ngưỡng khiến kết quả là hủy.
- Hai cửa sổ H2 và H3 đủ điều kiện quan sát trong bài. Chúng không tự xác nhận tương thích, dung lượng hay quyền chuyển sang mức 50% của hồ sơ Vừa.

Tổng mẫu trong các cửa sổ không nhằm xác nhận công suất 90 yêu cầu/giây của mô hình. Bảng quan sát và bảng năng lực là hai loại bằng chứng khác nhau; không dùng số mẫu này để tự suy ra mức phục vụ tối đa.

## 9. Bằng chứng mong đợi của một quyết định phát hành

Một quyết định có thể được kiểm tra lại phải trả lời “dựa trên bản nào, dữ liệu nào, giới hạn nào?”. Không cần ghi dữ liệu người dùng hoặc bí mật vào hồ sơ.

| Mã bằng chứng giả định | Nội dung cần trình bày | Dấu hiệu chưa đủ |
|---|---|---|
| E-COMPAT | Ma trận A/B với D1, Q0/Q1, API, phiên và cache; kết quả mong đợi và ngoại lệ | Chỉ ghi “test xanh”, không rõ chiều tương thích |
| E-CAP | Nhu cầu 105, năng lực theo phiên bản, đỉnh slot và kết nối của từng mốc, quỹ chờ kết thúc | Chỉ tính số bản sao sau cùng |
| E-READY | Điều kiện ứng dụng sẵn sàng nhận việc, giả định khởi động và kết thúc yêu cầu | Chỉ chứng minh tiến trình còn sống |
| E-OBS | Cửa sổ, số mẫu, định nghĩa lỗi, p95 theo A/B và nhóm tác vụ | Một biểu đồ tổng không có mẫu hoặc phiên bản |
| E-RETURN | Tạo phẩm A, tương thích sau khi B ghi dữ liệu, năng lực A còn giữ và giới hạn đường quay lại | Chỉ ghi “có nút rollback” |
| E-DECISION | Chiến lược đã chọn, lý do loại các phương án khác, ngưỡng dừng và người chịu trách nhiệm | Tự đổi ngưỡng sau khi thấy số liệu xấu |

Các mã trên là nhãn bài tập, không chỉ đến tệp hoặc báo cáo thật. “Bằng chứng mong đợi” nghĩa là cần có loại thông tin đó khi đánh giá, không có nghĩa bài này đã đo hoặc xác minh một hệ thống.

Đối với WSGI/ASGI, cần xét thêm yêu cầu dài, kết nối giữ lâu và việc đóng tài nguyên trước khi tiến trình kết thúc. Với worker nền, tỷ trọng HTTP không kiểm soát tỷ trọng công việc trong hàng đợi. Một canary web 10% không chứng minh worker mới chỉ xử lý 10% công việc; đó là một kế hoạch phân phối khác phải có bằng chứng riêng.

## 10. Chọn phương án cho ba hồ sơ

| Hồ sơ | Quyết định phù hợp với dữ kiện bài | Lý do loại phương án khác |
|---|---|---|
| Hẹp: 4 slot | Không phê duyệt chuyển phiên bản liên tục theo các phương án đã mô hình hóa | Rolling có tăng thêm cần 6 slot; giảm một bản làm mất phần dự phòng nhu cầu; blue-green và canary giữ A đều thiếu chỗ |
| Vừa: 6 slot | Rolling là lựa chọn đơn giản nhất nếu cửa tương thích và điều kiện ứng dụng đều đạt | Blue-green đầy đủ cần 9 slot; thiếu phân phối tỷ trọng và thiếu năng lực đi hết canary giữ bốn A |
| Rộng: 9 slot | Cân nhắc blue-green khi ưu tiên đổi nhóm và giữ A; cân nhắc canary khi ưu tiên giới hạn tiếp xúc ban đầu và có bằng chứng A/B đủ tốt | Cả hai vừa mô hình tài nguyên nhưng có đánh đổi khác nhau; rolling vẫn là lựa chọn hợp lệ cho thay đổi thông thường |

Với một thay đổi nhỏ, tương thích đầy đủ trên hồ sơ Vừa, chọn rolling thường dễ giải thích hơn việc xây thêm cơ chế phân phối canary. Với một thay đổi hành vi cần theo dõi theo nhóm trên hồ sơ Rộng, canary có lý do rõ ràng hơn. Với nhu cầu giữ nhóm A đủ công suất để đổi lại trong cửa quyết định, blue-green có lợi nếu tài nguyên và dữ liệu cho phép.

Đây là kết luận từ các giả định cụ thể của bài, không phải bảo đảm phổ quát. Nếu DB chỉ cho 80 kết nối, rolling của hồ sơ Vừa vẫn chạm nhưng không vượt ngân sách đã tính; blue-green của hồ sơ Rộng cần 110 nên bị loại dù còn đủ 9 slot. Nếu đổi số worker làm một bản sao cần 20 kết nối thay vì 10, phải tính lại cả hai.

## 11. Sản phẩm mẫu: hồ sơ quyết định ngoại tuyến hoàn chỉnh

**Đầu vào:** ứng dụng danh mục tài liệu tự sở hữu chuyển A sang B, dùng D1; chọn hồ sơ Rộng có 9 slot và khả năng phân phối tỷ trọng A/B kiểm chứng được theo giả định. Các giá trị được khóa cho hồ sơ này là `D = 90`, `R = 15`, `qA = qB = 30` yêu cầu/giây/bản sao, bốn A ban đầu, `T = 1`, 10 kết nối/bản sao, 20 kết nối ngoài web và trần DB 120. Yêu cầu của tình huống là duy trì ít nhất 105 yêu cầu/giây theo mô hình, giới hạn phần yêu cầu vào B ở mức đầu và giữ đủ A cho cửa quay lại. Sản phẩm cần nộp là một biên bản ra quyết định từ các bảng tĩnh, không phải cấu hình hoặc hướng dẫn triển khai.

### Bảng tương thích và bản ghi kết quả mong đợi

Các hàng sau là tiêu chí chấm cho hồ sơ dựng sẵn. Chữ “đạt” chỉ được điền khi dữ kiện tình huống cho đúng kết quả mong đợi; bảng không tuyên bố đã kiểm tra ứng dụng thật.

| Mã bản ghi | Tình huống đầu vào | Kết quả mong đợi để đánh dấu đạt |
|---|---|---|
| C1 | A đọc tài liệu D1 có `title` và `note` rỗng hoặc có giá trị | A vẫn đọc đúng `title`, bỏ qua `note`; không cần đảo dữ liệu về D0 |
| C2 | B đọc tài liệu D1 cũ có `title`, `note` rỗng | B giữ nguyên `title` và chấp nhận `note` rỗng, không từ chối tài liệu cũ |
| C3 | Producer A/B gửi Q0/Q1 cho consumer A/B theo giả định mục 3.2 | Cả bốn chiều producer–consumer chấp nhận từng định dạng; trường thêm ở Q1 không làm consumer A từ chối |
| C4 | Client cũ đọc phản hồi B; phiên tạo bởi A được B đọc và ngược lại | Hợp đồng trường cũ được giữ; hai chiều đọc phiên đạt và cache dùng chung không bị đổi sang dạng A không hiểu |
| C5 | Cùng một công việc nền xuất hiện lại trong dữ kiện | Định danh giúp nhận diện bản lặp; bất biến nghiệp vụ không bị áp dụng thêm lần nữa |

Nếu hồ sơ chỉ có chữ “tương thích” mà không nêu được kết quả của C1–C5, E-COMPAT chưa đầy đủ. Riêng C3 phải bao phủ cả Q0 và Q1, không lấy một chiều B đọc Q0 làm đại diện cho mọi chiều.

### Biên bản đầu ra mẫu

Để đi hết nhánh thành công trên giấy, tình huống này **giả định** C1–C5 đều có kết quả mong đợi, E-READY mô tả rõ điều kiện sẵn sàng và vòng đời yêu cầu, E-RETURN xác nhận A còn dùng được với D1. Dữ kiện quan sát dùng H1–H3 của mục 8.3, không phải số đo mới. Các cửa này được ghi riêng để không biến một phép tính tài nguyên đúng thành bằng chứng ứng dụng đã đúng.

| Trường hồ sơ | Nội dung hoàn chỉnh của bản mẫu |
|---|---|
| Phạm vi | Quyết định học tập cho A → B trên D1; chỉ đọc bảng, không thao tác hệ thống |
| Phương án chọn | Canary giữ bốn A theo bảng mục 7.2; B cần lần lượt 1, 1, 2, 3, 4 bản ở các tỷ trọng giả định 10%, 25%, 50%, 75%, 100% |
| E-CAP | Mỗi nhóm đủ phần nhu cầu có dự phòng của mình; bốn A giữ được 120 ≥ 105 khi cần quay lại. Toàn đường đi cần tối đa `4 + 4 + 1 = 9 ≤ 9` slot; DB `20 + 9 × 10 = 110 ≤ 120`. Mức hiện tại 10% và mức kế tiếp 25% cùng cần 6 slot, 80 kết nối |
| Phương án không chọn | Rolling vẫn khả thi nhưng không tự cung cấp tỷ trọng nhỏ A/B có thể kiểm chứng; blue-green đầy đủ cũng vừa 9 slot nhưng không đáp ứng ưu tiên quan sát B theo các mức tiếp xúc nhỏ của tình huống |
| E-COMPAT, E-READY | C1–C5 đạt theo dữ kiện giả lập; bản đang chuẩn bị chưa được cộng vào công suất phục vụ; yêu cầu cũ có quy tắc kết thúc |
| E-OBS | H1 giữ nguyên do B chỉ có 600 mẫu; H2 và H3 là hai cửa sổ liên tiếp đạt mẫu, lỗi và p95 theo bộ ngưỡng mục 8.2 |
| Hạn bằng chứng | Hồ sơ này chỉ cho phép xét tối đa ba cửa sổ giả lập H1–H3; nếu tới cuối cửa sổ thứ ba vẫn chưa đủ hai cửa sổ đạt liên tiếp thì hủy đề xuất, không tự gia hạn |
| E-RETURN | A còn tạo phẩm, phụ thuộc và cấu hình đã xác định; A đọc được D1 sau dữ liệu B ghi theo C1; không thu hẹp schema trong cửa quay lại |
| Kết luận chính | TIẾP TỤC TRÊN GIẤY ở cuối H3: đủ điều kiện xét hàng 25% từ hàng 10% vì các cửa giả định đều đạt và mốc kế tiếp vẫn nằm trong ngân sách; không phải quyền thực hiện triển khai |
| Điều kiện dừng | Thiếu mẫu, mất nhãn phiên bản hoặc thiếu bằng chứng: GIỮ NGUYÊN tới hạn. Sai dữ liệu, không tương thích, vượt ngưỡng lỗi/p95 hoặc thiếu năng lực ở mốc kế tiếp: HỦY PHƯƠNG ÁN |
| Trách nhiệm và giới hạn | Vai trò phụ trách phát hành giả định ký kết luận và ghi cửa nào không đạt; quyết định quay về A không được ghi là đã hoàn tác dữ liệu |

**Ba lựa chọn thiết kế đáng chú ý:**

1. **Tách cửa tương thích khỏi cửa dung lượng:** D1 cho phép giữ `title` và trường tùy chọn mới; đủ 9 slot cũng không thể bù cho một consumer A từ chối Q1. Vì vậy mọi kết luận đều kèm E-COMPAT, không chỉ E-CAP.
2. **Tính toàn đường đi thay vì chỉ mốc 10%:** hàng đầu cần 6 slot và 80 kết nối, nhưng giữ nguyên bốn A tới 100% cần 9 slot và 110 kết nối. Quỹ `T` vẫn dùng ngân sách mà không được cộng công suất; hồ sơ Rộng vừa cả đỉnh này chứ không chỉ vừa bước đầu.
3. **Tách bằng chứng quan sát khỏi quyền thực hiện:** H2–H3 chỉ làm đạt cửa E-OBS của bài. Giữ ngưỡng và hạn bằng chứng trong biên bản giúp người đọc kiểm tra lại kết luận, không tự suy thành kết quả của một hệ thống thật.

**Nhánh ngoại lệ:** thay riêng kết quả C3 bằng “consumer A từ chối Q1”. Dù H2–H3 và ngân sách vẫn đạt, bản ghi E-DECISION phải đổi thành HỦY PHƯƠNG ÁN PHA TRỘN A/B, ghi C3 là cửa vi phạm và yêu cầu một thiết kế thông điệp tương thích được đánh giá lại trên giấy. Không tăng tỷ trọng để tìm thêm bằng chứng; không ghi “quay lại A đã sửa dữ liệu”. Nếu thay dữ kiện D1 bằng D0 thì B cũng không đạt cửa tương thích ngay từ đầu theo ma trận mục 3.1.

## Bài thực hành

Không chạy chương trình hoặc thao tác hệ thống. Chỉ dùng bảng của bài để trả lời, rồi so với phần tự đối chiếu.

Mỗi bài là một ca độc lập. Trừ dữ kiện được đổi riêng trong đề, dùng `D = 90`, `R = 15`, `qA = qB = 30` yêu cầu/giây/bản sao, bốn A, `T = 1`, 10 kết nối/bản sao, 20 kết nối ngoài web và trần DB 120. Bài 1–2 luyện tính ngân sách; bài 3–5 xử lý điều kiện biên và giả định sai; bài 6 tổng hợp thành sản phẩm. Với bài 1–5, đầu ra cần có kết luận đạt/không đạt hoặc giữ/hủy, kèm phép tính hay cửa bằng chứng quyết định kết luận; bài 6 nộp biên bản có đủ các trường được yêu cầu.

### Đề bài

1. Hồ sơ Vừa đang có đúng 6 slot. Đồng nghiệp đề nghị rolling giảm tối đa một bản sao vì “ba bản còn phục vụ đủ 90”. Đề nghị có đạt chính sách dự phòng không?
2. Hồ sơ Rộng có 9 slot nhưng ngân sách DB chỉ còn 90 kết nối, các số khác giữ nguyên. Blue-green đầy đủ có được chấp thuận không? Canary giữ bốn A có thể đi hết bảng không?
3. Hồ sơ Rộng nhận chuỗi H1, H2, H3. Một ô trong E-COMPAT cho biết consumer A không đọc được Q1 do B tạo. Có được xét tăng tỷ trọng B sau H3 không?
4. Nhóm A có bốn bản sao, B có một; bộ phân phối chỉ chọn đều bản sao, không có cơ chế tỷ trọng riêng. Ghi “canary 10%” có đúng với giả định không?
5. Trên hồ sơ Rộng, ngân sách DB trở lại 120 nhưng `qB = 24`. Nếu muốn giữ bốn A cho cửa quay lại, quyết định cuối đường đi thay đổi thế nào?
6. Viết một biên bản ngắn chọn rolling cho hồ sơ Vừa. Nêu ít nhất một lý do loại blue-green, một điều kiện tương thích, một cửa bằng chứng và một trường hợp phải dừng.

### Đáp án gợi ý

<details>
<summary>Xem đáp án và lý do cho sáu bài thực hành</summary>

1. Không. Ba bản cho 90 yêu cầu/giây, nhưng chính sách cần `D + R = 105`. Không được đổi định nghĩa “đủ” ở giữa quyết định.
2. Blue-green cần 110 kết nối theo ngân sách bảo thủ nên không đạt 90. Canary giữ bốn A đạt đến hàng 50% với 90 kết nối; hàng 75% cần 100 và hàng 100% cần 110, nên không được phê duyệt toàn đường đi. Không cộng các hàng thành một nhu cầu tổng.
3. Không. Cửa tương thích là điều kiện cứng. Số đo web tốt không sửa được việc consumer cũ không đọc thông điệp mới.
4. Không. Mô hình phân phối đều cho khoảng `1 / (4 + 1) = 20%`. Ngay con số này cũng là kỳ vọng đơn giản, không phải bằng chứng tỷ trọng xử lý thực tế.
5. B cần năm bản sao ở mức cuối. Giữ bốn A và quỹ một slot cần 10 slot, vượt 9. Phải bác bỏ kế hoạch hiện tại, không thử ép B đến mức bão hòa để tìm một con số đẹp hơn.
6. Một mẫu biên bản đạt yêu cầu có thể viết như sau.

```text
Quyết định học tập: chọn rolling cho hồ sơ Vừa, chưa có thao tác triển khai.
Phạm vi: ứng dụng danh mục tài liệu A → B, dùng D1 tương thích hai chiều cần thiết.
Ngân sách: tối thiểu 4 bản phục vụ; đỉnh 5 slot chính + 1 slot dự phòng;
           kết nối theo kế hoạch 80 ≤ 120.
Loại blue-green đầy đủ: cần 9 slot, vượt 6.
Không chọn canary giữ A: thiếu phân phối tỷ trọng và thiếu chỗ cho toàn đường đi.
Bằng chứng cần có: E-COMPAT, E-CAP, E-READY, E-OBS, E-RETURN.
Dừng xét tiếp tục: thiếu bằng chứng thì giữ nguyên; vi phạm tương thích,
                  ngưỡng lỗi/độ trễ hoặc ngân sách thì hủy phương án.
Giới hạn: quay về A không hoàn tác dữ liệu; không thu hẹp schema trong cửa quay lại.
Người chịu trách nhiệm quyết định: vai trò phụ trách phát hành của tình huống mẫu.
```

</details>

## Lỗi thường gặp và cách sửa

- **“Readiness đạt nên bản mới đúng.”** Sẵn sàng nhận yêu cầu là một cửa kỹ thuật, không phải bằng chứng đúng nghiệp vụ hoặc đúng dữ liệu. **Cách sửa:** giữ E-READY riêng, bổ sung C1–C5 và cửa đúng dữ liệu vào hồ sơ; chỉ đánh dấu đạt khi từng kết quả mong đợi được đáp ứng trong tình huống.
- **“Blue-green nên không có downtime.”** Đường chuyển tuyến, kết nối cũ và phụ thuộc dùng chung vẫn quyết định gián đoạn có xảy ra hay không. **Cách sửa:** ghi rõ quy tắc giữ A, kết thúc yêu cầu cũ và năng lực B tiếp nhận đủ 105; bỏ kết luận bảo đảm không gián đoạn nếu hồ sơ chưa chứng minh các điều kiện đó.
- **“Canary ít phần trăm nên không ảnh hưởng hệ thống chung.”** Một thay đổi ghi dữ liệu hoặc sử dụng phụ thuộc chung vẫn có thể tác động ra ngoài nhóm canary. **Cách sửa:** đối chiếu ma trận dữ liệu và thông điệp trước tỷ trọng; nếu C3 không đạt thì ghi hủy pha trộn A/B dù mọi số đo web đều đạt.
- **“Quay lại chỉ là dựng lại image cũ.”** Còn cần phụ thuộc, cấu hình, dữ liệu tương thích, năng lực tiếp nhận và thời gian phục hồi phù hợp. **Cách sửa:** hoàn thiện E-RETURN với tạo phẩm A xác định, D1 còn đọc được và số A đủ năng lực; tách xử lý dữ liệu sai thành quyết định riêng thay vì ghi đã hoàn tác mọi thay đổi.
- **“Số bản sao đủ nên DB chắc chắn đủ.”** Pool của những bản chưa phục vụ hoặc đang chờ kết thúc vẫn có thể chiếm ngân sách kết nối. **Cách sửa:** tính `20 + 10 × (A + B + T)` ở mốc đỉnh, kể cả bản đang chuẩn bị; blue-green 9 slot cần 110 kết nối nên phải loại khi trần chỉ là 90.
- **“Hết thời gian chờ là tự tăng.”** Thời gian là một điều kiện của bằng chứng, không phải bằng chứng thành công. **Cách sửa:** ghi trước hạn bằng chứng và yêu cầu hai cửa sổ hợp lệ liên tiếp; H1 chỉ có 600 mẫu phải giữ nguyên, hết hạn vẫn thiếu thì hủy đề xuất.
- **“Bước đầu vừa nên kế hoạch vừa.”** Phải kiểm tra đỉnh đồng tồn tại và mọi bước tiếp theo, bao gồm cửa quay lại. **Cách sửa:** lập toàn bảng canary tới 100% trước khi chọn; hồ sơ Vừa chỉ có 6 slot phải loại kế hoạch giữ bốn A cần tới 9 slot, không dùng hàng 10% để phê duyệt toàn bộ.

## Câu hỏi tự kiểm tra

1. Deployment, rollout và release khác nhau ở đối tượng thay đổi nào? Vì sao có nhóm green chưa có nghĩa người dùng đã thấy chức năng mới?
2. Vì sao một bản sao trong quỹ `T` có thể được tính vào ngân sách kết nối nhưng không được cộng vào công suất phục vụ?
3. Vì sao không được lấy trung bình p95 của hai cửa sổ rồi coi đó là p95 của tập gộp?
4. Điều kiện lỗi tuyệt đối và điều kiện chênh lệch với A bảo vệ hai điều gì khác nhau? “Tăng 0,3 điểm phần trăm” khác tăng tương đối 0,3% ra sao?
5. Vì sao một hồ sơ canary web đạt chưa đủ để kết luận tỷ trọng công việc của worker nền cũng được kiểm soát?
6. Vì sao E-RETURN phải nhận diện tạo phẩm, phụ thuộc và cấu hình A, thay vì chỉ ghi tên một nhãn phiên bản có thể đổi nội dung?

<details>
<summary>Xem đáp án và giải thích cho sáu câu hỏi tự kiểm tra</summary>

1. **Deployment** đưa tạo phẩm vào môi trường; **rollout** tổ chức việc chuyển phiên bản; **release** làm chức năng khả dụng cho người dùng. Nhóm green có thể mới được chuẩn bị hoặc tính năng vẫn bị tắt, nên sự tồn tại của nhóm chưa xác nhận thay đổi đã được phát hành cho người dùng.
2. Bản đang chờ kết thúc hoặc thay thế có thể vẫn giữ pool DB nhưng chưa hoặc không còn nhận việc mới. Vì thế ngân sách phải dự phòng tài nguyên nó chiếm, còn công suất chỉ cộng các bản thực sự sẵn sàng phục vụ; cộng cả hai sẽ làm đẹp giả tạo vế năng lực.
3. p95 phụ thuộc phân bố và số mẫu của toàn tập, không chỉ hai giá trị tóm tắt. Trung bình hai p95 không giữ được thứ tự mẫu hoặc trọng số của từng tập; muốn p95 gộp phải có dữ liệu hoặc biểu diễn phân bố cho phép tính đúng. Trong bài, mỗi cửa sổ phải được xét riêng theo quy tắc đã khóa.
4. Ngưỡng tuyệt đối chặn tỷ lệ lỗi B quá cao; ngưỡng chênh lệch phát hiện B xấu đi so với A ngay cả khi chưa vượt trần tuyệt đối. Từ 0,2% lên 0,5% là tăng 0,3 điểm phần trăm nhưng tăng tương đối 150%, nên nhầm hai đơn vị sẽ làm sai quyết định.
5. Bộ phân phối HTTP không quyết định consumer nào lấy thông điệp hay số công việc từng worker xử lý. Hồ sơ worker cần bằng chứng phân phối riêng và ma trận producer–consumer; không được sao chép nhãn “10%” từ web sang hàng đợi.
6. Đường quay lại cần tái nhận diện đúng phần mềm và môi trường mà A phụ thuộc. Nhãn có thể trỏ sang nội dung khác nên không đủ kiểm tra lại giả định; hồ sơ phải xác định tạo phẩm, phụ thuộc, cấu hình và tương thích dữ liệu còn hiệu lực để kết luận E-RETURN đạt.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đây là hồ sơ học tập ngoại tuyến cho ứng dụng tự sở hữu; không có bước thực thi, địa chỉ dịch vụ hoặc thông tin xác thực.
- [ ] Khóa đơn vị một bản sao, `D`, `R`, `qA`, `qB`, quỹ `T`, số slot và ngân sách kết nối; không nhân worker thêm lần nữa.
- [ ] Điền kết quả mong đợi cho cả hai chiều A/B đọc D1 và các chiều producer–consumer của Q0/Q1; ghi rõ ô nào không tương thích.
- [ ] Bao phủ API, phiên, cache và công việc lặp; không dùng kết quả readiness thay cho bất biến nghiệp vụ.
- [ ] Tính công suất của riêng bản sẵn sàng ở mốc yếu nhất và đối chiếu với `D + R`, không chỉ với `D`.
- [ ] Tính đỉnh đồng tồn tại gồm bản chuẩn bị và quỹ `T`; kiểm tra đồng thời slot lẫn kết nối DB cho mọi mốc.
- [ ] Nếu chọn canary, tách tỷ trọng yêu cầu khỏi tỷ lệ bản sao và chứng minh trên giấy rằng toàn đường đi cùng cửa quay lại đều vừa ngân sách.
- [ ] Ghi cửa sổ, nhãn A/B, số mẫu, định nghĩa lỗi và p95; xét cả ngưỡng tuyệt đối lẫn ngưỡng so với A theo từng cửa sổ.
- [ ] Nêu đủ ba quyết định tiếp tục/giữ nguyên/hủy, hạn bằng chứng và các vi phạm buộc dừng; không tự sửa ngưỡng sau khi xem bảng.
- [ ] Hoàn thành E-RETURN với tạo phẩm A xác định, dữ liệu còn tương thích và năng lực còn giữ; ghi riêng việc xử lý dữ liệu sai.
- [ ] Biên bản nêu phương án chọn, lý do loại phương án khác và vai trò quyết định; mọi kết luận đều chỉ về dữ kiện giả lập được dùng.

**Điểm cần nhớ:** chọn chiến lược sau khi xác định tương thích và ngân sách, không làm ngược lại. Rolling tối ưu việc thay dần; blue-green tối ưu việc đổi nhóm với điều kiện giữ được hai nhóm; canary tối ưu cách giới hạn tiếp xúc và học từ bằng chứng. Cả ba chỉ đáng tin khi có tiêu chí dừng, đường quay lại còn hợp lệ và một bản tính dung lượng không bỏ quên giai đoạn chuyển tiếp.

## Tài liệu tham khảo

- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Tra cứu ngữ nghĩa rolling update, `maxSurge`, `maxUnavailable`, bản đang kết thúc và giới hạn của việc phát hiện thiếu tiến triển.
- [Argo Rollouts: BlueGreen](https://argoproj.github.io/argo-rollouts/features/bluegreen/) — Tra cứu việc tách nhóm hoạt động/chuẩn bị và lý do phải xét giai đoạn giữ nhóm cũ khi chuyển tuyến.
- [Argo Rollouts: Canary](https://argoproj.github.io/argo-rollouts/features/canary/) — Tra cứu quan hệ giữa tỷ lệ bản sao và tỷ trọng yêu cầu khi có hoặc không có cơ chế quản lý lưu lượng.
- [FastAPI: Deployment Concepts](https://fastapi.tiangolo.com/deployment/concepts/) — Tra cứu worker, bộ nhớ theo tiến trình, nhân bản ứng dụng và các bước cần làm trước khi khởi động; dùng để rà giả định tài nguyên và vòng đời ứng dụng Python.
