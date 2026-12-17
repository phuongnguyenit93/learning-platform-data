# Tổ chức kiến trúc yêu cầu theo mục tiêu, quy trình, quy tắc và dữ liệu

Một danh sách yêu cầu có thể có từng câu rõ ràng nhưng vẫn thiếu một câu chuyện chung. Quy trình cho phép đi tiếp trước khi kiểm tra chứng từ; bảng quyết định lại yêu cầu đủ chứng từ; báo cáo đo chờ nhưng dữ liệu không ghi lúc bắt đầu xử lý. Nếu chỉ kiểm tra từng tài liệu riêng, những khoảng trống giữa chúng có thể bị bỏ sót.

Kiến trúc yêu cầu tổ chức các thành phần và quan hệ để nhóm thấy chúng cùng hỗ trợ mục tiêu như thế nào. IIBA nhấn mạnh việc chọn mô hình phù hợp, tổ chức theo góc nhìn của các bên và làm rõ cách những yêu cầu, mô hình phối hợp thành một tổng thể. [Nguồn: IIBA – How to Define Requirements Architecture](https://production.iiba.org/contentassets/750ef60a2aaa4d4badb92351eb9865e8/define-requirements-architecture-insight.pdf).

Bài học thuộc chương **Phân loại yêu cầu** của module **BUSINESS_ANALYSIS**. Phạm vi là liên kết mục tiêu, quy trình BPMN, quy tắc DMN và dữ liệu với yêu cầu, bằng chứng nghiệm thu cùng chỉ số sau thay đổi. Đây cũng là nền tảng để phân tích Fit–Gap, đối soát SQL và đánh giá tác động khi thay phương án hoặc ranh giới hệ thống.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt kiến trúc yêu cầu với thư mục tài liệu, sơ đồ kỹ thuật và danh sách tính năng.
- Xác định các loại thành phần cùng loại quan hệ cần quản lý.
- Nối mục tiêu với hành vi, quy tắc, dữ liệu và cách kiểm chứng.
- Dùng kiến trúc để tìm chỗ thiếu, mâu thuẫn và phụ thuộc.
- Phân tích tác động một đề nghị thay đổi mà chưa tự thay quy tắc có hiệu lực.

## 2. Kiến trúc yêu cầu không chỉ là một cây phân cấp

Có thể phân rã một mục tiêu thành nhóm nhu cầu và yêu cầu. Tuy nhiên, nhiều quan hệ không phải cha–con: hai bước quy trình cùng dùng dữ liệu; một quy tắc chi phối nhiều yêu cầu; một chỉ số cần nhiều sự kiện. Cần mô tả cả những liên kết đó.

| Cách tổ chức | Hữu ích cho | Điều chưa tự trả lời |
|---|---|---|
| Thư mục theo tài liệu | Tìm và quản lý file. | Mục nào phụ thuộc quy tắc hoặc dữ liệu nào? |
| Cây mục tiêu–nhu cầu–yêu cầu | Giải thích lý do và mức phân rã. | Quan hệ ngang giữa quy trình, quyết định và dữ liệu. |
| Sơ đồ quy trình | Trình tự, bàn giao và trách nhiệm. | Mỗi bước phục vụ mục tiêu nào và dùng phiên bản quy tắc nào? |
| Sơ đồ hệ thống kỹ thuật | Thành phần triển khai và trao đổi. | Vì sao cần hành vi, quy tắc và thông tin đang được triển khai? |
| Kiến trúc yêu cầu | Kết nối những góc nhìn có liên quan để kiểm tra toàn bộ phạm vi. | Không thay chi tiết chuyên môn của từng mô hình hoặc quyền phê duyệt. |

Kiến trúc có thể được thể hiện bằng bảng, sơ đồ, công cụ quản lý yêu cầu hoặc kết hợp. Một sơ đồ lớn với nhiều đường nối không tự có ích nếu không biết đường nào nghĩa gì. Chỉ quản lý những liên kết giúp hiểu, kiểm chứng hoặc đánh giá thay đổi.

### 2.1. Bốn góc nhìn chính của bài

- **Mục tiêu:** tổ chức muốn cải thiện điều gì và ai sở hữu kết quả?
- **Quy trình:** công việc đi qua những bước nào, ai làm và ngoại lệ ở đâu?
- **Quy tắc:** điều kiện nào quyết định hành vi, trạng thái hoặc kết quả?
- **Dữ liệu:** thông tin nào được tạo, sử dụng, xác nhận và đối chiếu?

Các góc nhìn không thay nhau. Quy trình cho biết khi nào chọn cấp; quy tắc cho biết cấp nào; dữ liệu cung cấp số tiền, tình trạng chứng từ và ghi kết quả; mục tiêu giải thích vì sao cần xử lý đúng và đo được hiệu quả.

## 3. Định nghĩa các thành phần và quy ước chung

Một cấu trúc thực hành có thể có các loại sau:

| Loại | Ví dụ mã | Nội dung cần quản lý |
|---|---|---|
| Mục tiêu | G01 | Kết quả mong muốn, phạm vi, chủ sở hữu, cách đánh giá. |
| Nhu cầu | N01 | Người hoặc vai trò cần đạt điều gì trong bối cảnh nào. |
| Yêu cầu | R01 | Hành vi, điều kiện, chất lượng hoặc thông tin cần đáp ứng. |
| Thành phần quy trình | P01 | Bước, sự kiện hoặc đoạn luồng cùng trách nhiệm. |
| Quy tắc | BR01 | Điều kiện nghiệp vụ có nguồn, hiệu lực và người xác nhận. |
| Đối tượng/trường/sự kiện dữ liệu | D01 | Nghĩa, định danh, nguồn, thời điểm và cách sử dụng. |
| Tiêu chí hoặc ca kiểm chứng | T01 | Đầu vào, kết quả mong đợi và bằng chứng. |
| Chỉ số | M01 | Phép đo, mẫu số hoặc mốc, phạm vi và nguồn. |
| Câu hỏi/giả định | Q01 | Khoảng trống, tác động, đầu mối và mốc cần giải quyết. |

Mã chỉ là quy ước gợi ý, không phải chuẩn bắt buộc. Giữ mã ổn định và loại rõ; một ô dữ liệu không phải yêu cầu chỉ vì nằm trong cùng bảng. Quy tắc là căn cứ, còn yêu cầu diễn đạt giải pháp phải thực thi hoặc hỗ trợ nó như thế nào trong phạm vi.

### 3.1. Tránh sao chép một quy tắc thành nhiều bản độc lập

Nếu ngưỡng xuất hiện trong BPMN, DMN, đặc tả, hướng dẫn và ca kiểm thử, nên có một mã quy tắc làm điểm tham chiếu. Các mô hình có thể hiển thị nội dung để người đọc hiểu, nhưng phải biết chúng đang dùng phiên bản nào và kiểm tra khi quy tắc thay đổi.

Điều này không có nghĩa mọi công cụ phải đọc một cấu hình kỹ thuật chung. Đó là phương án triển khai cần đánh giá riêng. Ở mức phân tích, yêu cầu là giữ nguồn, nghĩa và hiệu lực nhất quán giữa các sản phẩm.

## 4. Đặt tên quan hệ để đường nối có nghĩa

Có thể dùng bộ quan hệ do nhóm thống nhất:

| Quan hệ | Ví dụ | Ý nghĩa cần giữ |
|---|---|---|
| Hỗ trợ | R01 hỗ trợ G01. | Đáp ứng yêu cầu góp phần vào mục tiêu, chưa bảo đảm một mình nó tạo đủ giá trị. |
| Phân rã thành | R tổng được phân rã thành R con. | Cùng mô tả các phần của một nhu cầu hoặc phạm vi. |
| Được ràng buộc bởi | R02 được ràng buộc bởi BR02. | Hành vi phải tuân theo điều kiện nghiệp vụ. |
| Được thực hiện tại | R03 được thực hiện tại P03. | Chỉ ra bước hoặc điểm áp dụng. |
| Cần thông tin | R03 cần D01 và D02. | Cần dữ liệu có nghĩa để quyết định hoặc ghi kết quả. |
| Tạo/cập nhật thông tin | P03 tạo sự kiện chọn cấp D03. | Chỉ ra nguồn và thời điểm hình thành dữ liệu. |
| Được kiểm chứng bởi | R03 được kiểm chứng bởi T03. | Bằng chứng xác nhận yêu cầu trong phạm vi ca. |
| Được đánh giá bằng | G01 được đánh giá bằng M01. | Nối mục tiêu với kết quả thực tế sau sử dụng. |
| Phụ thuộc | R04 phụ thuộc thông tin được xác nhận trong Q01. | Chưa đủ căn cứ hoặc điều kiện nếu phần phụ thuộc chưa giải quyết. |

Đây là quy ước của bài, không phải danh sách thuật ngữ chính thức bắt buộc. Có thể dùng cách đặt tên khác nếu không nhập nhằng.

### 4.1. Quan hệ không đồng nghĩa trình tự làm việc

R03 cần dữ liệu chứng từ đủ là phụ thuộc về nghĩa và hành vi. Nó không tự nói nhóm thiết kế dữ liệu phải làm xong mọi phần trước khi nhóm quy trình bắt đầu khảo sát. Kế hoạch thực hiện cần được thiết kế riêng theo phần phụ thuộc cụ thể.

Tương tự, vòng liên kết giữa yêu cầu, quy tắc và dữ liệu không có nghĩa quy trình nghiệp vụ phải lặp vô hạn. Sơ đồ kiến trúc mô tả quan hệ thông tin, khác sơ đồ luồng thực hiện.

## 5. Cách xây cấu trúc từ mục tiêu xuống và từ dữ liệu lên

### Bước 1: Chốt phạm vi và người sử dụng kiến trúc

Xác định đoạn quy trình, sản phẩm, đơn vị, kênh và thời điểm đang phân tích. Chọn những góc nhìn cần cho người quyết định, người dùng, kỹ thuật, dữ liệu hoặc kiểm thử. Không nhất thiết mọi người xem cùng một sơ đồ chi tiết.

### Bước 2: Ghi mục tiêu và nhu cầu

Mục tiêu phải có người sở hữu và cách đánh giá dự kiến. Nếu chưa có đường cơ sở hoặc mức mục tiêu, ghi việc cần làm rõ; không tự tạo tỷ lệ cải thiện.

Từ nhu cầu, chọn hành vi hoặc thông tin cần hỗ trợ. Tránh đổi “giảm sai cấp” thành “mua một hệ thống mới” ngay khi tạo nhánh đầu tiên. Có thể vẫn còn nhiều phương án đáp ứng.

### Bước 3: Làm rõ bước quy trình và quy tắc

Với mỗi điểm quyết định, ghi điều kiện, đầu vào, kết quả và ngoại lệ. Dùng BPMN khi cần thể hiện luồng/trách nhiệm và DMN khi cần biểu diễn logic quyết định. Không thêm quy tắc chỉ để sơ đồ luôn có đường đi; phần chưa rõ phải là câu hỏi có đầu mối.

### Bước 4: Kiểm tra thông tin cho mỗi hành vi

Dữ liệu cần có nguồn, nghĩa, khóa và thời điểm. Hỏi ai tạo, ai được xác nhận, ai dùng và cách lưu bằng chứng. Một cột trạng thái hiện tại chưa thay được lịch sử nếu yêu cầu cần biết lần đầu.

### Bước 5: Nối yêu cầu, ca kiểm chứng và chỉ số

Mỗi hành vi quan trọng cần ví dụ đầu vào–kết quả và bằng chứng phù hợp. Mục tiêu vận hành cần dữ liệu sau sử dụng; không thay bằng số ca kiểm thử đạt. Những yêu cầu chất lượng hoặc liên hệ thống có thể áp dụng cho nhiều bước, cần được liên kết rõ thay vì bỏ ở cuối tài liệu.

### Bước 6: Kiểm tra cả hai chiều

Đi từ mục tiêu xuống: có yêu cầu và dữ liệu nào hỗ trợ chưa? Đi từ chi tiết lên: trường, màn hình hoặc yêu cầu này phục vụ nhu cầu nào? Kiểm tra ngang: các mô hình có cùng hiểu điều kiện, trạng thái và thời điểm không?

Không ép mọi ô phải có một liên kết duy nhất. Một mục tiêu có nhiều yêu cầu hỗ trợ, một quy tắc chi phối nhiều hành vi và một trường dữ liệu có thể phục vụ xử lý lẫn đo lường. Ghi quan hệ thật thay vì tạo liên kết cho bảng trông đầy.

## 6. Tình huống chính: kiến trúc yêu cầu phiếu chi

### 6.1. Dữ kiện bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có mức mục tiêu giảm, danh mục chứng từ chi tiết, quyền xác nhận đủ hoặc cơ chế ủy quyền trong dữ kiện. Đây là những câu hỏi phải quản lý khi ảnh hưởng phạm vi. Việc chọn cấp không tự là quyết định chấp thuận chi.

### 6.2. Các thành phần khởi đầu

| Mã | Loại | Nội dung |
|---|---|---|
| G01 | Mục tiêu | Cải thiện thời gian chờ và giảm sai cấp; mức cụ thể cần đường cơ sở cùng xác nhận. |
| N01 | Nhu cầu | Đưa phiếu đủ điều kiện đến đúng cấp và giữ phiếu thiếu điều kiện ở bước cần xử lý. |
| N02 | Nhu cầu | Biết kết quả thực tế để chọn hành động cải thiện. |
| PROC01 | Bước quy trình | Kiểm tra số tiền tại tiếp nhận. |
| PROC02 | Bước quy trình | Kiểm tra chứng từ với phiếu có số tiền hợp lệ. |
| PROC03 | Bước quy trình | Chọn cấp với phiếu đủ hai điều kiện. |
| BR01 | Quy tắc | Số tiền là số nguyên dương. |
| BR02 | Quy tắc | Thiếu chứng từ thì trả lại trước chọn cấp. |
| BR03 | Quy tắc | Dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc, sau đủ điều kiện. |
| Q01 | Câu hỏi | Tiêu chí và quyền xác nhận chứng từ đầy đủ, cùng cách gửi lại. |
| Q02 | Câu hỏi | Nguồn dữ liệu, nghĩa sự kiện và phạm vi đo chờ/sai cấp. |

Mô tả này chỉ bao phủ đoạn đã xác định. Khi cần thêm xử lý duyệt, từ chối hoặc thanh toán, phải khảo sát và thống nhất phạm vi, không suy toàn bộ quy trình từ BR03.

### 6.3. Nhóm yêu cầu và liên kết mẫu

| Yêu cầu dự thảo | Mục tiêu/nhu cầu | Điểm áp dụng và quy tắc | Thông tin cần | Ca kiểm chứng |
|---|---|---|---|---|
| R01 – Kiểm tra tiền trước các bước sau; không định tuyến khi không hợp lệ. | N01 hỗ trợ G01. | PROC01, BR01. | Giá trị tiền, đơn vị, kết quả kiểm tra. | T01: 0, âm, có phần lẻ; chưa chọn cấp. |
| R02 – Với tiền hợp lệ nhưng chứng từ thiếu, trả lại và chưa chọn cấp. | N01. | PROC02, BR02; phụ thuộc Q01 với chi tiết chứng từ. | Tình trạng chứng từ, nguồn xác nhận và kết quả xử lý. | T02: 25 triệu thiếu chứng từ; chưa tạo lượt duyệt. |
| R03 – Với phiếu đủ điều kiện, chọn đúng cấp theo ngưỡng. | N01. | PROC03, BR03; cần kết quả PROC01–PROC02. | Số tiền, tình trạng đủ, cấp được chọn. | T03–T04: sát dưới và đúng 20 triệu. |
| R04 – Ghi dữ liệu và sự kiện đủ để đối chiếu định tuyến, chờ theo định nghĩa được xác nhận. | N02. | Các điểm tạo dữ liệu, Q02. | Mã phiếu/lượt, điều kiện tại thời điểm, cấp lần đầu, sự kiện thời gian. | T05: đối chiếu lượt từ sự kiện đến số báo cáo. |

R04 còn ở mức khái quát cho đến khi nghĩa dữ liệu và nguồn được xác nhận. Không được gọi nó đã sẵn sàng xây dựng chỉ vì đã gắn mã và đủ cột trong ma trận.

### 6.4. Một góc nhìn quan hệ minh họa

Sơ đồ sau minh họa liên kết, không phải BPMN hoặc đầy đủ toàn bộ kiến trúc:

```mermaid
flowchart TD
    G["G01: cải thiện chờ và sai cấp"] -->|được hỗ trợ bởi| N["N01: xử lý đúng điều kiện và cấp"]
    N -->|được cụ thể hóa bằng| R["R03: chọn cấp cho phiếu đủ điều kiện"]
    R -->|được thực hiện tại| P["PROC03: chọn cấp"]
    R -->|được ràng buộc bởi| B["BR03: dưới / từ 20 triệu"]
    R -->|cần thông tin| D["Số tiền và kết quả đủ điều kiện"]
    R -->|được kiểm chứng bởi| T["T03–T04: sát dưới và đúng mốc"]
    P -->|tạo thông tin| E["Sự kiện chọn cấp gắn với phiếu/lượt"]
    E -->|là nguồn đối chiếu cho| M["Chỉ số sai cấp theo định nghĩa"]
    G -->|được đánh giá bằng| M
```

Sơ đồ dùng hướng đọc “mục A được hỗ trợ bởi mục B” ở cạnh tương ứng. Nếu chọn quy ước cạnh ngược lại trong công cụ khác, cần ghi rõ và giữ nhất quán. Không suy chiều mũi tên này thành thứ tự thực hiện bước nghiệp vụ.

## 7. Dữ liệu phải đủ nghĩa để thực thi và kiểm chứng

Một góc nhìn dữ liệu khái niệm có thể bắt đầu bằng:

| Thông tin | Vai trò trong kiến trúc | Điều cần làm rõ |
|---|---|---|
| Mã phiếu | Liên kết đối tượng qua bước và nguồn. | Giữ ra sao khi sửa/gửi lại; khác mã lượt thế nào? |
| Số tiền, đơn vị | Đầu vào kiểm tra và chọn cấp. | Cách biểu diễn, đọc đầu vào; không tự làm tròn số không nguyên. |
| Kết quả chứng từ theo thời điểm | Xác định đủ điều kiện tại lúc chọn cấp. | Ai xác nhận, tiêu chí, hiệu lực và lịch sử thay đổi? |
| Mã lượt xử lý | Phân biệt những lần vào quy trình/hàng chờ nếu định nghĩa cần. | Khi nào tạo lượt mới và quan hệ với phiếu? |
| Sự kiện chọn cấp | Chứng minh cấp thực tế và lúc chọn. | Cấp lần đầu khác hiện tại; quy tắc áp dụng nếu đổi theo thời gian. |
| Sự kiện vào hàng chờ | Mốc đầu cho chờ theo định nghĩa dự kiến. | Chỉ tạo khi đủ điều kiện; gắn với lượt nào? |
| Sự kiện bắt đầu xử lý | Mốc cuối của chờ. | Không mặc định bằng mở màn hình hoặc quyết định cuối. |

Đây là nhu cầu thông tin khái niệm, chưa bắt buộc một bảng vật lý hoặc công nghệ lưu duy nhất. Có thể dùng nhiều thiết kế đáp ứng cùng nghĩa và bằng chứng. Nhóm kỹ thuật phối hợp lựa chọn; chủ nghiệp vụ/chủ dữ liệu xác nhận ý nghĩa và trách nhiệm.

### 7.1. Liên kết mục tiêu với chỉ số

Trong bài, chọn định nghĩa đề xuất sau để minh họa yêu cầu dữ liệu; chủ chỉ số thực tế phải xác nhận phạm vi và cách sử dụng:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ làm việc hay giờ liên tục, gửi lại, phiếu còn chờ và dữ liệu thiếu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, ghi riêng. Nếu mẫu số bằng 0, không có tập để tính chứ không tự là sai cấp 0%.

Một kiến trúc chỉ có `created_at`, `closed_at` và cấp hiện tại chưa đủ để tính hai chỉ số như trên. Cần nguồn sự kiện phù hợp hoặc quyết định cách đo khác có tên và nghĩa rõ. Thêm một mục “báo cáo chờ” vào danh sách chức năng chưa tạo ra dữ liệu còn thiếu.

## 8. Kiểm tra kiến trúc theo cả tập yêu cầu

Có thể rà soát bằng những câu hỏi:

- Mục tiêu nào chưa có nhu cầu, yêu cầu hoặc cách đánh giá hỗ trợ?
- Yêu cầu nào chưa có lý do hoặc nằm ngoài phạm vi đã thống nhất?
- Bước nào chưa có điều kiện đầu vào, ngoại lệ hoặc trách nhiệm rõ?
- Quy tắc nào được diễn đạt khác nhau trong các mô hình?
- Hành vi nào cần dữ liệu chưa có nguồn hoặc chưa rõ thời điểm?
- Trạng thái hiện tại có đang bị dùng thay lịch sử không?
- Ca kiểm chứng có bao phủ điều kiện thất bại và ranh giới không?
- Phần chưa rõ có người xử lý và mốc trước quyết định phụ thuộc không?

Một yêu cầu có ca kiểm thử chưa chứng minh toàn bộ mục tiêu sẽ đạt. Ngược lại, một chỉ số được định nghĩa rõ chưa chứng minh mọi hành vi có tiêu chí chấp nhận. Cần cả kiểm chứng giải pháp và đánh giá kết quả khi sử dụng.

Không đặt mục tiêu “mọi ô ma trận đều có liên kết” như thước đo chất lượng. Cần quan hệ đúng, đủ cho mục đích và có thể giải thích. Liên kết không có nghĩa hoặc quá nhiều đường không cần thiết làm việc đánh giá thay đổi khó hơn.

## 9. Bài thực hành: sửa một kiến trúc chưa nhất quán

### 9.1. Đầu vào giả lập

Dùng quy tắc mục 6 và định nghĩa đo minh họa mục 7.1. Một nhóm đưa ra cấu trúc nháp sau:

| Mục | Nội dung đang có |
|---|---|
| A1 – Mục tiêu | Giảm chờ và sai cấp; chưa có đường cơ sở hoặc tỷ lệ cải thiện đã chấp thuận. |
| A2 – Quy trình | Nhận phiếu → chọn cấp theo tiền → kiểm tra chứng từ. |
| A3 – Yêu cầu tiền | Số tiền phải là số nguyên dương, nhưng chưa liên kết với A2. |
| A4 – Quy tắc cấp | Trưởng bộ phận dưới 20 triệu, giám đốc trên 20 triệu. |
| A5 – Trạng thái | Người gửi tải tệp lên thì tự ghi “đủ chứng từ”; chưa có tiêu chí hoặc quyền xác nhận. |
| A6 – Dữ liệu | Mã phiếu, số tiền, cấp hiện tại, thời điểm tạo và đóng. |
| A7 – Báo cáo | Tính đóng trừ tạo và đặt tên thời gian chờ duyệt. |
| A8 – Ca kiểm chứng | Chỉ có phiếu 10 triệu đồng đủ chứng từ chuyển trưởng bộ phận. |
| A9 – Phân công | BA soạn nội dung; chưa xác định chủ quy tắc chứng từ, chủ chỉ số hoặc người có quyền nghiệm thu. |

Bốn dòng A2, A4, A5, A7 có thể chứa sai nghĩa hoặc hành vi; không phải đề xuất được phép triển khai. A6 chưa chứng minh không có nguồn dữ liệu khác, chỉ là phần nháp nhóm đang ghi.

Các phiếu dùng thử kiến trúc:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| P01 | 0 | Đủ |
| P02 | 1.000.000,5 | Đủ |
| P03 | 25.000.000 | Thiếu |
| P04 | 19.999.999 | Đủ |
| P05 | 20.000.000 | Đủ |

Dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị phần thập phân. P02 không nguyên. Chưa có cấp thực tế hoặc dấu thời gian cho năm phiếu này.

### 9.2. Yêu cầu

1. Chỉ ra ít nhất sáu khoảng trống hoặc mâu thuẫn, phân loại theo mục tiêu, quy trình, quy tắc, dữ liệu hoặc bằng chứng.
2. Viết lại luồng và quy tắc cấp đúng thứ tự.
3. Lập ma trận tối thiểu bốn yêu cầu, có mục tiêu/nhu cầu, bước, quy tắc, dữ liệu, ca kiểm chứng và phần đang chờ.
4. Xác định kết quả P01–P05 và những mắt xích mỗi ca kiểm tra.
5. Đề xuất thông tin cần bổ sung cho đo, tách điều cần xác nhận về nghĩa với phương án kỹ thuật.
6. Nếu có đề nghị đổi ngưỡng sang mức khác, nêu những thành phần cần đánh giá mà chưa tự sửa quy tắc hiện hành.

## 10. Tự đối chiếu

### 10.1. Các vấn đề của cấu trúc nháp

| Mục | Phát hiện | Hướng xử lý |
|---|---|---|
| A1 | Mục tiêu chưa có đường cơ sở hoặc mức cải thiện. | Ghi câu hỏi và kế hoạch dữ liệu, không tự tạo tỷ lệ. |
| A2–A3 | Kiểm tra tiền chưa nằm đúng điểm; chọn cấp trước chứng từ. | Nối A3 với bước đầu; thiếu tiền hợp lệ hoặc chứng từ thì chưa định tuyến. |
| A4 | “Trên” bỏ đúng mốc 20 triệu; thiếu điều kiện hợp lệ/đủ chứng từ. | Dùng dưới và từ 20 triệu sau đủ điều kiện. |
| A5 | Đồng nhất tải tệp với được xác nhận đủ khi chưa có căn cứ. | Làm rõ tiêu chí, quyền, trạng thái và nguồn xác nhận; chưa tự tạo điều kiện đủ. |
| A6 | Cấp hiện tại chưa là cấp đầu; thiếu nguồn thời điểm cần theo nghĩa đo. | Kiểm tra nguồn khác, định nghĩa phiếu–lượt–sự kiện và lịch sử. |
| A7 | Khoảng tạo–đóng bị gọi như chờ duyệt. | Giữ tên/ý nghĩa đúng hoặc bổ sung dữ liệu cho định nghĩa đã chọn. |
| A8 | Một ca thuận chưa kiểm tra ranh giới và điều kiện thất bại. | Thêm ca số tiền sai, thiếu chứng từ, sát dưới và đúng mốc; kiểm tra cả dữ liệu chưa tạo. |
| A9 | Chưa đủ thẩm quyền và trách nhiệm cho phần còn mở. | Xác minh chủ quy tắc/chỉ số/nghiệm thu, gắn câu hỏi với mốc trước quyết định. |

Luồng đúng có thể diễn đạt: nhận phiếu → kiểm tra tiền nguyên dương → nếu không hợp lệ thì phản hồi và chưa chọn cấp; nếu hợp lệ thì kiểm tra chứng từ → thiếu thì trả lại và chưa chọn cấp; đủ thì chọn trưởng bộ phận dưới 20 triệu hoặc giám đốc từ 20 triệu. Không tự thêm cơ chế ủy quyền, điều kiện ngân sách hoặc chính sách thanh toán chưa được cung cấp.

### 10.2. Kết quả các ca và liên kết

| Phiếu | Kết quả đúng | Liên kết được kiểm tra |
|---|---|---|
| P01 | Không hợp lệ; chưa chọn cấp. | PROC01/R01–BR01, phản hồi đầu vào và không có sự kiện định tuyến. |
| P02 | Không hợp lệ vì số tiền có phần lẻ; chưa chọn cấp. | BR01 và cách đọc dữ liệu; không tự làm tròn. |
| P03 | Trả lại bổ sung; chưa chọn cấp. | PROC02/R02–BR02, tình trạng chứng từ tại điểm xử lý và chưa có lượt duyệt. |
| P04 | Chuyển trưởng bộ phận. | PROC03/R03–BR03, phía dưới ngưỡng. |
| P05 | Chuyển giám đốc. | PROC03/R03–BR03, đúng mốc từ 20 triệu. |

Tiền tố PROC chỉ bước quy trình, R chỉ yêu cầu và BR chỉ quy tắc; mã P trong cột đầu chỉ phiếu thử. Giữ loại đối tượng rõ giúp người đọc lần đúng những liên kết cần kiểm tra.

Ma trận bốn dòng mục 6.3 là một phương án tối thiểu có thể dùng để sửa bài. Cần bổ sung nguồn, chủ sở hữu và trạng thái theo bối cảnh; R02 còn phụ thuộc tiêu chí chứng từ, R04 còn phụ thuộc nghĩa và nguồn dữ liệu. Ghi các câu hỏi Q01–Q02 và người xử lý đủ cụ thể, không đánh dấu mọi dòng đã sẵn sàng chỉ vì cấu trúc được hoàn thiện.

Bảng ca chỉ có đầu vào nên chưa tính được tỷ lệ sai cấp hoặc thời gian chờ thực tế. Một kết quả mong đợi đúng chưa là bằng chứng hệ thống đã làm đúng.

### 10.3. Thông tin đo cần bổ sung

Cần xác minh mã phiếu và lượt, tình trạng đủ tại lúc định tuyến, cấp được chọn lần đầu, thời điểm vào hàng chờ và bắt đầu xử lý. Chủ chỉ số xác nhận nghĩa, đơn vị đếm và phạm vi. Kỹ thuật/dữ liệu kiểm tra nguồn, khóa, độ đầy đủ và cách ghi; thiết kế bảng vật lý hoặc nhật ký là phương án để đáp ứng, chưa được chốt chỉ từ bảng yêu cầu.

Nếu dữ liệu lịch sử không có một sự kiện, không gán thời điểm tạo hoặc nhập dữ liệu thành sự kiện đó. Ghi giới hạn và trình cách đánh giá phù hợp. Không loại bản ghi chưa đánh giá được mà báo phần còn lại như toàn bộ hiện trạng.

### 10.4. Phân tích đề nghị thay ngưỡng

Đây là đề nghị giả định, chưa làm thay quy tắc của bài. Cần tìm đúng người có quyền sửa chính sách và phân tích những liên kết:

```text
BR03 – ngưỡng và hiệu lực
  → R03 và các yêu cầu liên quan
  → bảng quyết định, luồng, hướng dẫn và nội dung hiển thị
  → dữ liệu/cấu hình hoặc dấu vết phiên bản cần có
  → ca dưới, đúng và trên ngưỡng tương ứng
  → quy tắc tính đúng/sai theo thời điểm của báo cáo
  → công việc đang mở nếu chính sách thay đổi áp dụng đến chúng
```

Không tự tính lại giao dịch lịch sử theo một quy tắc chưa có hiệu lực. Cũng không tự chuyển toàn bộ phiếu đang mở sang cấp mới nếu chưa có chính sách áp dụng. Kiến trúc chỉ ra nơi cần xem xét; quyết định và kế hoạch cập nhật vẫn cần đúng quyền cùng bằng chứng.

## 11. Mở rộng kiến trúc khi có dữ liệu và hệ thống khác

**Hoàn tiền:** với đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng, cần nối mục tiêu đúng giao dịch với quy tắc nhận diện bản gửi lại, quy trình xử lý và dữ liệu yêu cầu/lần nhận/giao dịch. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Chỉ có trường tổng hoàn mà không truy được các lần hợp lệ có thể chưa đủ cho nhu cầu đối soát.

**Fit–Gap:** hai phương án CRM được đối chiếu với cùng nhu cầu, quy trình, quy tắc và dữ liệu trong phạm vi. Kiến trúc giúp nhận ra một tính năng đáp ứng giao diện nhưng chưa có dữ liệu hoặc tích hợp cần thiết. Không lấy số tính năng làm bằng chứng đủ cho mọi mục tiêu.

**Nhà cung cấp:** ba hồ sơ lựa chọn độc lập với bài Fit–Gap. Cần tách điều kiện bắt buộc, nguồn bằng chứng, người xác nhận và tiêu chí chấm điểm. Bên chưa chứng minh đủ điều kiện bị loại trước chấm; điểm cao không bù điều kiện thiếu. Các liên kết giúp giải thích tiêu chí phục vụ nhu cầu nào mà không nhập hai bộ bài thành một.

**API giao hàng:** sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; cần đối soát theo mã vận đơn và mã sự kiện. Nối nhu cầu trạng thái đáng tin cậy với quy tắc chuyển trạng thái, nguồn sự kiện, mốc xảy ra/nhận/xử lý và trách nhiệm khôi phục. “Đã nhận thông điệp” khác “đã xử lý đúng”. Kết luận thiếu phải có nguồn kỳ vọng cùng điều kiện chờ được thống nhất, không chỉ một trạng thái hiện tại.

## 12. Duy trì kiến trúc như một phần của công việc BA

Mỗi thay đổi có ý nghĩa cần cập nhật những nút và quan hệ bị ảnh hưởng, giữ phiên bản và điều kiện hiệu lực. Có thể tạo góc nhìn gọn cho nghiệp vụ, dữ liệu hoặc kiểm thử từ cùng bộ thông tin; tránh duy trì những bản kết luận trái nhau cho từng nhóm.

Trước bàn giao, thử một câu hỏi cụ thể: từ một ca sai ngưỡng có lần được về quy tắc, yêu cầu, bước xử lý, dữ liệu và mục tiêu không? Từ mục tiêu đo chờ có biết sự kiện nào cần ghi và ai xác nhận không? Nếu chưa, kiến trúc còn khoảng trống cần giải quyết hoặc công bố.

Trong hồ sơ năng lực BA, có thể lưu sơ đồ quan hệ, ma trận liên kết và một ví dụ tác động thay đổi bằng dữ liệu giả lập. Sản phẩm cần cho thấy cách các phần phối hợp để hỗ trợ quyết định và kiểm chứng, thay vì chỉ trình bày nhiều tài liệu đã được tạo ra.