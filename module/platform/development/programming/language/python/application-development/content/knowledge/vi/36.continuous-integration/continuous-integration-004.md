# Cung cấp cơ sở dữ liệu, broker và dịch vụ phụ trợ cho integration test

> **Trọng tâm bài học:** thiết kế phụ thuộc cho integration test bằng hợp đồng, trạng thái từng ca và hồ sơ readiness/cleanup có thể đối chiếu. **Nguyên tắc cốt lõi:** chỉ chấp nhận kết luận tương ứng với bằng chứng của mô hình; nghiệp vụ đúng không thay thế cho cách ly đúng hoặc thu hồi sạch.

## Mục tiêu học tập

- Phân biệt bằng chứng tích hợp nội bộ dùng double với bằng chứng tương thích adapter và hạ tầng thật.
- Lập danh mục phụ thuộc tối thiểu, hợp đồng và khóa sở hữu cho từng ca kiểm thử.
- Đối chiếu hồ sơ readiness theo phiên bản hợp đồng, trạng thái đầu và trách nhiệm thu hồi.
- Phân tích vết thông điệp để tách hoàn tất nghiệp vụ khỏi xác nhận giao nhận trong mô hình.
- Thiết kế hồ sơ cleanup cho cả chuẩn bị một phần và nhánh nghiệp vụ thất bại, không làm mất lỗi ban đầu.

Một ca kiểm thử tích hợp có thể đúng về nghiệp vụ nhưng vẫn không đáng tin nếu dữ liệu từ ca trước còn sót lại, hàng đợi dùng chung giữa hai ca, hoặc ứng dụng nhận một phụ thuộc chưa đủ điều kiện sử dụng. Vì vậy, “cung cấp phụ thuộc” không chỉ là chọn một cơ sở dữ liệu hay broker. Đó là xác định hợp đồng hành vi, quyền sở hữu trạng thái, điều kiện sẵn sàng và trách nhiệm thu hồi tài nguyên.

Trong phạm vi phát triển ứng dụng Python, những quyết định này áp dụng cho cả công cụ dòng lệnh, dịch vụ web và tác vụ nền. Lớp điều phối nghiệp vụ nên nhận các phụ thuộc rõ ràng, thay vì tự tìm một dịch vụ bên ngoài ngay khi được nhập hoặc được dựng đối tượng.

> **Phạm vi bài học:** chỉ lập kế hoạch ngoại tuyến cho ứng dụng và test double do nhóm sở hữu, với dữ liệu hoàn toàn tổng hợp. Các bảng, hồ sơ JSON và vết sự kiện dưới đây là tài liệu mô phỏng để đọc và đối chiếu, không phải kết quả đã chạy. Bài không khởi động cơ sở dữ liệu, broker, web server hay worker; không cung cấp workflow CI, lệnh vận hành, phép thăm dò, địa chỉ kết nối hoặc thông tin xác thực. Không cần thực thi bất kỳ ví dụ nào.

## 1. Xác định integration test đang tích hợp điều gì

Integration test kiểm tra sự phối hợp giữa nhiều thành phần. Tuy nhiên, mức độ bằng chứng phụ thuộc vào thành phần nào được giữ thật và thành phần nào được thay thế.

| Mức kiểm tra trong kế hoạch | Thành phần giữ nguyên | Thành phần thay thế | Kết luận được phép rút ra |
|---|---|---|---|
| Logic đơn lẻ | Một hàm hoặc một lớp nghiệp vụ | Các cộng tác viên được điều khiển | Quy tắc cục bộ phù hợp với đầu vào đã chọn |
| Tích hợp nội bộ ứng dụng | Bộ điều phối, ánh xạ dữ liệu, bộ tuần tự hóa thuộc ứng dụng | Repository, broker, nơi lưu tệp bằng double | Các thành phần Python phối hợp đúng trong hợp đồng mô hình |
| Tương thích adapter và sản phẩm hạ tầng | Adapter cùng sản phẩm, phiên bản và cấu hình mục tiêu | Chỉ thay các ranh giới không liên quan | Cần một phạm vi kiểm chứng riêng, ngoài bài này |

Bài này chỉ thiết kế mức thứ hai. Một double lưu bản ghi bằng cấu trúc dữ liệu trong bộ nhớ không kiểm chứng cú pháp SQL, driver hay mức cô lập giao dịch của một hệ quản trị cụ thể. Một double lưu thông điệp vào danh sách không kiểm chứng giao thức của một broker.

Trước khi đưa một phụ thuộc vào kế hoạch, trả lời sáu câu hỏi:

1. Hành vi nghiệp vụ nào cần nó?
2. Hợp đồng nhỏ nhất mà ứng dụng sử dụng là gì?
3. Ai sở hữu trạng thái của nó trong từng ca?
4. Bằng chứng tổng hợp nào đủ để cho phép lập kế hoạch ca kiểm thử?
5. Cần thu hồi những gì nếu chuẩn bị chỉ hoàn tất một phần?
6. Những điều gì vẫn chưa được kiểm chứng sau khi ca dùng double đạt kỳ vọng?

Viết được sáu câu trả lời này hữu ích hơn việc đưa mọi dịch vụ của sản phẩm vào một sơ đồ kiểm thử thật lớn.

## 2. Tình huống xuyên suốt: yêu cầu tạo báo cáo

Xét ứng dụng Python giả định cho phép gửi một yêu cầu tạo báo cáo và xem trạng thái của yêu cầu đó. Cùng một lớp nghiệp vụ có thể được gọi từ CLI hoặc lớp giao tiếp web; chúng ta chỉ xét sự phối hợp nội bộ, không dựng giao diện hay máy chủ.

Các quy tắc giả định của ứng dụng:

- Mỗi yêu cầu có `request_id` do dữ liệu của ca cung cấp.
- Yêu cầu hợp lệ tạo đúng một bản ghi nghiệp vụ và một thông điệp `ReportRequested`.
- Bộ xử lý nội bộ mô hình hóa việc tạo một hiện vật báo cáo, sau đó ghi trạng thái `completed`.
- Nếu nhận lại cùng `message_id`, không tạo hiện vật thứ hai.
- Nếu việc ghi hiện vật được mô hình hóa là thất bại, trạng thái không được đổi thành `completed`.

Dữ liệu mẫu không chứa người dùng thật, dữ liệu thật hoặc tên tài nguyên bên ngoài:

| Thuộc tính | Giá trị tổng hợp |
|---|---|
| Bộ hồ sơ | `plan-A` |
| Phân vùng ca | `case-01` |
| Lần thử trong bộ hồ sơ | `attempt-01` |
| Mã yêu cầu | `REQ-DEMO-01` |
| Mã thông điệp | `MSG-DEMO-01` |
| Loại báo cáo | `inventory-summary` |
| Hợp đồng bản ghi | `report-record-v2` |
| Hợp đồng thông điệp | `report-event-v1` |
| Bộ dữ liệu tham chiếu | `reference-v1`, gồm 2 mục bất biến |

Các số phiên bản trên là nhãn do bài học tự đặt cho hợp đồng ứng dụng, không phải phiên bản PostgreSQL, RabbitMQ hoặc thư viện Python.

### Danh mục phụ thuộc tối thiểu

| Phụ thuộc | Double trong kế hoạch | Trạng thái có thể thay đổi | Nội dung cố ý không mô hình hóa |
|---|---|---|---|
| Repository báo cáo | Kho bản ghi giả lập có hợp đồng rõ ràng | Bản ghi yêu cầu và trạng thái | SQL, driver, khóa, độ bền sau sự cố |
| Broker | Bộ sổ thông điệp giả lập | Chờ nhận, đang xử lý, dấu xử lý trùng | Giao thức mạng, định tuyến thực, xác nhận của broker thực |
| Kho hiện vật | Kho hiện vật giả lập | Khóa hiện vật và nội dung tổng hợp | Hệ thống tệp thật, dịch vụ lưu trữ, phân quyền bên ngoài |
| Đồng hồ | Nguồn thời gian cố định do ca sở hữu | Không có, nếu chỉ trả giá trị đã định | Thời gian thực và độ trễ hệ thống |

Không thêm cache chỉ vì kiến trúc sản phẩm thường có cache. Nếu ca không sử dụng cache và không kiểm tra hành vi liên quan, nó làm tăng số trạng thái phải quản lý mà không tăng bằng chứng cho ca này.

## 3. Đặt hợp đồng cho double trước khi đặt tên fixture

**Test double** là tên chung cho thành phần thay thế trong kiểm thử. Trong bài này:

- **Stub** cung cấp kết quả đã định, chẳng hạn đồng hồ luôn cho một thời điểm tổng hợp.
- **Fake** có mô hình hành vi nhỏ nhưng nhất quán, chẳng hạn kho bản ghi có quy tắc trùng khóa.
- **Spy** ghi nhận lời gọi hoặc sự kiện để đối chiếu, chẳng hạn sổ thông điệp được ứng dụng tạo ra.

Một đối tượng có thể kiêm nhiều vai trò. Điều cần mô tả là hành vi, không phải gắn nhãn cho đủ bộ thuật ngữ.

### Hợp đồng repository

Kế hoạch của repository double quy định:

- Một `request_id` chỉ tương ứng một yêu cầu trong phân vùng của ca.
- Đọc lại yêu cầu vừa ghi trả các trường nghiệp vụ đã cam kết trong mô hình.
- Chuyển trạng thái chỉ nhận các bước hợp lệ của ứng dụng.
- Lỗi được biểu diễn bằng loại lỗi ổn định ở ranh giới ứng dụng, không bằng chuỗi lỗi tùy ý.
- Khôi phục trạng thái đầu ca không thay đổi hai mục dữ liệu tham chiếu bất biến.

Nếu ứng dụng cần một ranh giới giao dịch, phải mô tả rõ: thay đổi nào cùng thành công, thay đổi nào bị loại bỏ khi thất bại, và sự kiện nào thể hiện hoàn tất. Không mặc định rằng fake có tính giao dịch chỉ vì nó mang tên repository.

### Hợp đồng broker double

Double phân biệt ít nhất bốn sự kiện:

1. Ứng dụng ghi nhận ý định phát một thông điệp.
2. Double ghi nhận thông điệp đã được nhận vào sổ của mình.
3. Bộ xử lý mô hình hóa việc xử lý nghiệp vụ.
4. Double ghi nhận xác nhận hoàn tất xử lý trong mô hình.

Một dấu xác nhận ở bước 2 không đủ để suy ra bước 3 đã thành công. Đây cũng là một phân biệt quan trọng khi đọc tài liệu sản phẩm: trong RabbitMQ 4.1, publisher confirms và consumer acknowledgements giải quyết hai chặng khác nhau, độc lập với nhau; publisher confirm không xác nhận consumer đã xử lý xong. Bài dùng phân biệt này để tránh thiết kế double gộp tất cả thành một cờ `success`. [Tài liệu RabbitMQ 4.1](https://www.rabbitmq.com/docs/4.1/confirms#are-publisher-confirms-related-to-consumer-delivery-acknowledgements)

Tên các sự kiện của double không đại diện cho đầy đủ ngữ nghĩa RabbitMQ. Chúng là hợp đồng tối thiểu của ví dụ học tập.

## 4. Chọn độ trung thực phù hợp, không đánh đồng double với sản phẩm

Một phụ thuộc đơn giản thường nhanh và dễ suy luận hơn, nhưng có thể bỏ sót hành vi quan trọng. Cần ghi phần thiếu ngay trong kế hoạch.

| Phương án được cân nhắc | Bằng chứng có thể cung cấp | Giới hạn cần ghi |
|---|---|---|
| Repository fake theo hợp đồng nghiệp vụ | Luồng ghi, đọc, đổi trạng thái, xử lý lỗi được mô hình hóa | Không chứng minh bất kỳ ngữ nghĩa SQL nào |
| SQLite trong bộ nhớ, nếu thuộc một kế hoạch khác | Hành vi thực của SQLite qua lớp truy cập đã chọn | Không phải bằng chứng tự động về PostgreSQL |
| Broker fake theo sổ sự kiện | Nội dung thông điệp, thứ tự nghiệp vụ, xử lý trùng theo mô hình | Không chứng minh định tuyến, độ bền hoặc phục hồi của broker thật |
| Stub kết quả ghi hiện vật | Nhánh thành công và lỗi nghiệp vụ | Không chứng minh tương thích dịch vụ lưu trữ |

Theo tài liệu Python 3.13, `sqlite3` cho phép cơ sở dữ liệu trong bộ nhớ qua giá trị `:memory:`. Tuy nhiên, context manager của kết nối không tự đóng kết nối. Đây là ví dụ cho thấy lựa chọn “trong bộ nhớ” vẫn cần kế hoạch vòng đời; nó không được dùng để mở cơ sở dữ liệu trong bài này. [Tài liệu Python 3.13 về sqlite3](https://docs.python.org/3.13/library/sqlite3.html#how-to-use-the-connection-context-manager)

Một khác biệt khác cần thận trọng: tài liệu PostgreSQL 17 nêu rằng thay đổi đối với sequence không được hoàn tác khi giao dịch bị hủy. Vì thế, không nên lập tiêu chí “sau rollback, mọi bộ đếm chắc chắn trở lại như cũ” cho mọi sản phẩm. Quy tắc đặt lại bộ đếm của fake phải được ghi là quy tắc của fake. [Tài liệu PostgreSQL 17 về transaction isolation](https://www.postgresql.org/docs/17/transaction-iso.html)

Các đối chiếu trên không biến bài thành kiểm thử sản phẩm hạ tầng. Chúng giúp xác định những khoảng trống cần ghi vào báo cáo chất lượng trước khi dùng kết quả cho quyết định phát hành.

## 5. Tách đồ thị phụ thuộc khỏi thứ tự thao tác tình cờ

Với tình huống này, đồ thị thiết kế có thể mô tả bằng văn bản:

```text
Hồ sơ của ca + hợp đồng + dữ liệu tổng hợp
    ├── Repository double
    ├── Broker double
    ├── Kho hiện vật double
    └── Đồng hồ cố định
            ↓
    Hồ sơ sẵn sàng của từng phụ thuộc
            ↓
    Bản thiết kế gắn phụ thuộc vào lớp nghiệp vụ
            ↓
    Vết sự kiện kỳ vọng của ca
            ↓
    Hồ sơ giải phóng và đối chiếu trạng thái cuối
```

Mũi tên thể hiện quan hệ tiên quyết trong kế hoạch, không phải một quy trình đang chạy. Repository, broker và kho hiện vật không phụ thuộc lẫn nhau trong giai đoạn chuẩn bị của ví dụ. Lớp nghiệp vụ mới phụ thuộc vào cả ba.

Sơ đồ Mermaid dưới đây làm rõ quan hệ hội đủ các phụ thuộc và nhánh điều kiện đầu không đạt. Đây là luồng quyết định trên hồ sơ, không phải hướng dẫn khởi động hay kiểm tra dịch vụ:

```mermaid
flowchart TD
    P["Hợp đồng và khóa sở hữu của ca"] --> R["Hồ sơ repository double"]
    P --> B["Hồ sơ broker double"]
    P --> A["Hồ sơ kho hiện vật double"]
    P --> T["Mô tả đồng hồ cố định"]
    R --> G{"Đủ mọi điều kiện đầu?"}
    B --> G
    A --> G
    T --> G
    G -->|Có| V["Đối chiếu vết nghiệp vụ kỳ vọng"]
    G -->|Không| X["Ghi BLOCKED và phần đã cấp"]
    V --> C["Đối chiếu cleanup theo sổ sở hữu"]
    X --> C
    C --> O["Báo cáo riêng chuẩn bị, nghiệp vụ, thu hồi"]
```

Nên tách hai loại dữ liệu:

- **Mô tả bất biến:** phiên bản hợp đồng, quy tắc lỗi, danh sách trường, dữ liệu tham chiếu chỉ đọc.
- **Trạng thái từng ca:** yêu cầu, thông điệp, hiện vật và dấu xử lý trùng.

Mô tả bất biến có thể được dùng chung về mặt thiết kế. Trạng thái từng ca phải có chủ sở hữu riêng. Không dùng việc “đã có sẵn từ ca trước” làm một quan hệ phụ thuộc ngầm.

### Phân vùng không chỉ gồm tên ca

Một khóa sở hữu hợp lý trong hồ sơ tổng hợp gồm:

```text
(plan_id, case_id, attempt_id, resource_id)
```

Hai ca khác nhau có thể cùng dùng `REQ-DEMO-01` nếu trạng thái thật sự tách biệt theo khóa sở hữu. Nếu kế hoạch cho phép chạy lại một ca, `attempt_id` giúp phân biệt hồ sơ cũ và hồ sơ mới. Một nhãn khác nhau mà vẫn trỏ vào cùng tập dữ liệu có thể thay đổi thì chưa tạo ra cách ly.

## 6. Readiness là bằng chứng có cấu trúc, không phải chờ đủ lâu

Ở đây, **readiness** là việc hồ sơ tổng hợp đáp ứng các điều kiện mà lớp nghiệp vụ yêu cầu. Không có phép kiểm tra mạng hoặc thao tác trên dịch vụ thật.

Các điều kiện tối thiểu cho từng phụ thuộc:

| Điều kiện | Repository | Broker | Kho hiện vật |
|---|---|---|---|
| Chủ sở hữu khớp ca | Bắt buộc | Bắt buộc | Bắt buộc |
| Phiên bản hợp đồng đúng | `report-record-v2` | `report-event-v1` | `artifact-v1` |
| Năng lực cần dùng đã được mô tả | Ghi, đọc, đổi trạng thái | Nhận, phân phối mô hình, xác nhận, xử lý trùng | Ghi, đọc, biểu diễn lỗi |
| Trạng thái ban đầu đúng | 0 bản ghi nghiệp vụ, 2 mục tham chiếu | 0 thông điệp chờ, 0 đang xử lý, 0 dấu xử lý trùng | 0 hiện vật |
| Chủ thể thu hồi đã biết | Có mục trong sổ sở hữu | Có mục trong sổ sở hữu | Có mục trong sổ sở hữu |

### Hồ sơ sẵn sàng tổng hợp

JSON dưới đây là **mẫu tài liệu**, không phải tệp cấu hình của thư viện hay dịch vụ:

```json
{
  "record_kind": "synthetic-readiness",
  "plan_id": "plan-A",
  "case_id": "case-01",
  "attempt_id": "attempt-01",
  "evidence_origin": "authored-example-not-observed",
  "dependencies": [
    {
      "resource_id": "repository-double-01",
      "contract": "report-record-v2",
      "owner": "plan-A/case-01/attempt-01",
      "mutable_records": 0,
      "reference_items": 2,
      "reference_revision": "reference-v1",
      "cleanup_registered": true,
      "readiness": "READY"
    },
    {
      "resource_id": "broker-double-01",
      "contract": "report-event-v1",
      "owner": "plan-A/case-01/attempt-01",
      "pending": 0,
      "in_flight": 0,
      "deduplication_marks": 0,
      "cleanup_registered": true,
      "readiness": "READY"
    },
    {
      "resource_id": "artifact-double-01",
      "contract": "artifact-v1",
      "owner": "plan-A/case-01/attempt-01",
      "objects": 0,
      "cleanup_registered": true,
      "readiness": "READY"
    }
  ],
  "planning_decision": "ELIGIBLE_IN_MODEL"
}
```

Hồ sơ giả định các năng lực trong bảng đã được mô tả trong hợp đồng tương ứng. Trong một bản kế hoạch đầy đủ hơn, có thể lưu danh sách năng lực trực tiếp trong từng mục. Không suy luận năng lực chỉ từ nhãn `READY`.

Quy tắc quyết định là phép hội: **mọi** phụ thuộc bắt buộc đều phải khớp chủ sở hữu, hợp đồng, trạng thái đầu và trách nhiệm thu hồi. Chỉ một mục không khớp cũng đủ để kết luận `BLOCKED_IN_MODEL`.

Ví dụ, nếu broker có `pending = 1` trong khi điều kiện đầu là 0, không được giữ `READY` vì “có thể ca trước quên xóa”. Cũng không xóa dữ liệu không rõ chủ sở hữu để làm hồ sơ đẹp hơn. Kết quả đúng là dừng lập kế hoạch ca đó, ghi rõ sự không nhất quán và xác định lại phạm vi sở hữu.

Không lấy một khoảng chờ cố định làm bằng chứng sẵn sàng. Với dữ liệu ngoại tuyến, chỉ cần so điều kiện; việc thêm thời gian chờ không thay đổi một hợp đồng sai hoặc một chủ sở hữu sai.

## 7. Thiết kế dữ liệu cơ sở dữ liệu và trạng thái giao dịch

Repository double cần giúp kiểm tra quy tắc ứng dụng nhưng không được thuận tiện đến mức che giấu lỗi. Một bản kế hoạch nên phân biệt:

| Nhóm dữ liệu | Vai trò | Quy tắc trong ví dụ |
|---|---|---|
| Định nghĩa bản ghi | Xác định trường bắt buộc và phiên bản | Giữ nguyên `report-record-v2` |
| Dữ liệu tham chiếu | Loại báo cáo hợp lệ, quy tắc định dạng | Hai mục bất biến của `reference-v1` |
| Dữ liệu nghiệp vụ | Yêu cầu và trạng thái | Bắt đầu rỗng ở mỗi ca |
| Dữ liệu quan sát | Vết đổi trạng thái để đối chiếu | Gắn khóa sở hữu của ca |

### Mô hình lỗi có chủ đích

Thay vì một lỗi ngẫu nhiên, mô tả trước các nhánh độc lập:

- Ghi yêu cầu thành công.
- Trùng mã yêu cầu trong cùng phân vùng.
- Một thay đổi dự kiến bị hủy trong mô hình giao dịch.
- Kết quả đọc không tìm thấy yêu cầu.

Mỗi nhánh có một tiêu chí đầu ra. Ví dụ, nhánh “ghi bị từ chối” yêu cầu không có bản ghi mới và không có thông điệp nghiệp vụ mới. Nhánh này không chứng minh cách driver thật biểu diễn lỗi; nó chỉ chứng minh ứng dụng xử lý loại lỗi đã thỏa thuận.

Không dùng số lượng hàng bằng 0 làm bằng chứng duy nhất rằng dữ liệu đã sạch. Một fake còn giữ bộ đệm, dấu xử lý trùng hoặc sổ thay đổi từ ca trước cũng có thể gây phụ thuộc giữa các ca. Danh mục trạng thái phải nêu đủ những phần ứng dụng có thể đọc được.

### Giới hạn của ý tưởng rollback

Khôi phục giao dịch trong mô hình repository không tự thu hồi thông điệp hoặc hiện vật ở phụ thuộc khác. Nếu kế hoạch nói “rollback xong là sạch”, hãy hỏi tiếp: sạch phần nào, do ai xác nhận, còn trạng thái ngoài repository thì sao?

Đối với một tình huống cần bảo đảm bản ghi và ý định phát sự kiện cùng được ghi nhận, có thể đưa khái niệm **outbox** vào thiết kế: ý định phát sự kiện được biểu diễn cùng ranh giới lưu trữ với dữ liệu nghiệp vụ. Tuy nhiên, một sơ đồ outbox hoặc fake vượt qua ca mẫu không chứng minh giao nhận đúng một lần. Vẫn cần mô tả lỗi, gửi lại và tính lặp an toàn ở mức hợp đồng. Bài này chỉ ghi nhận khoảng trống đó, không triển khai cơ chế vận hành.

## 8. Thiết kế broker và tác vụ nền bằng vết sự kiện

Broker double nên cho phép đối chiếu trạng thái trung gian, không chỉ tổng số lời gọi cuối cùng. Với một thông điệp trong ví dụ, dùng các nhãn học tập sau:

```text
PENDING → IN_FLIGHT → HANDLED → ACKNOWLEDGED
```

`HANDLED` nói về kết quả nghiệp vụ trong mô hình. `ACKNOWLEDGED` nói về việc double đã ghi nhận bước xác nhận. Một thông điệp không còn trong danh sách chờ vẫn có thể đang ở `IN_FLIGHT`; do đó, “hàng chờ rỗng” không có nghĩa là đã hoàn tất.

### Vết kỳ vọng cho nhánh thành công

| Thứ tự logic | Sự kiện tổng hợp | Bản ghi nghiệp vụ | Thông điệp chờ | Đang xử lý | Hiện vật |
|---|---|---:|---:|---:|---:|
| 0 | Điều kiện đầu đã được mô tả | 0 | 0 | 0 | 0 |
| 1 | Ghi yêu cầu `REQ-DEMO-01` | 1 | 0 | 0 | 0 |
| 2 | Ghi nhận `MSG-DEMO-01` vào broker double | 1 | 1 | 0 | 0 |
| 3 | Mô hình chuyển thông điệp sang bộ xử lý | 1 | 0 | 1 | 0 |
| 4 | Mô hình ghi hiện vật và trạng thái `completed` | 1 | 0 | 1 | 1 |
| 5 | Ghi nhận xác nhận trong double | 1 | 0 | 0 | 1 |

Hai mục tham chiếu bất biến không nằm trong cột “bản ghi nghiệp vụ”. Đến bước 5, hồ sơ của broker còn một dấu xử lý trùng cho `MSG-DEMO-01`; dấu này cũng phải được xét khi thu hồi.

Bảng là một thứ tự kỳ vọng của **mô hình đã đơn giản hóa**, không phải cam kết về tính nguyên tử giữa repository, broker và kho hiện vật.

### Các nhánh lỗi cần lập riêng

- **Thông điệp lặp:** cùng `message_id`, hiện vật vẫn chỉ có một; chính sách dấu xử lý trùng được nêu rõ.
- **Ghi hiện vật thất bại:** chưa có hiện vật, trạng thái chưa phải `completed`; không gán xác nhận thành công chỉ để kết thúc vết.
- **Lỗi sau bước nghiệp vụ nhưng trước xác nhận:** kết quả nghiệp vụ có thể đã có, còn trạng thái giao nhận chưa hoàn tất; kế hoạch phải chỉ ra cách đối chiếu khi lặp lại.
- **Sai phiên bản sự kiện:** ghi nhận không tương thích và chặn nhánh nghiệp vụ, không tự bỏ trường hoặc coi như thành công.

Các nhánh này độc lập. Không cộng dồn số thông điệp hoặc hiện vật giữa chúng. Một ca lỗi phải có hồ sơ đầu riêng, không kế thừa trạng thái từ nhánh thành công.

## 9. Ánh xạ quyền sở hữu sang fixture Python ở mức thiết kế

Trong dự án dùng pytest, fixture là một nơi phù hợp để thể hiện quan hệ phụ thuộc và vòng đời. Phạm vi rộng hơn giúp tái sử dụng nhưng cũng làm tăng lượng trạng thái có thể bị chia sẻ.

Tài liệu pytest 8.4 mô tả fixture có thể yêu cầu fixture khác. Với fixture dùng `yield`, phần sau `yield` phục vụ teardown và thứ tự teardown ngược với thứ tự chuẩn bị đã xác định. Nếu lỗi xảy ra trước `yield`, phần sau `yield` của chính fixture đó không được thực hiện; pytest vẫn cố teardown những fixture đã chuẩn bị thành công. Vì thế, một fixture gom nhiều thay đổi trạng thái có nguy cơ để sót phần đã chuẩn bị. [Tài liệu pytest 8.4 về teardown](https://docs.pytest.org/en/8.4.x/how-to/fixtures.html#teardown-cleanup-aka-fixture-finalization)

Trong bài chỉ lập bảng phân công, không viết fixture thao tác dịch vụ:

| Thành phần thiết kế | Phạm vi đề xuất cho ví dụ | Lý do |
|---|---|---|
| Mô tả hợp đồng bất biến | Có thể dùng chung | Không chứa dữ liệu thay đổi của ca |
| Repository double | Từng ca | Không chia sẻ yêu cầu và sổ thay đổi |
| Broker double | Từng ca | Không chia sẻ thông điệp hoặc dấu xử lý trùng |
| Kho hiện vật double | Từng ca | Không lẫn khóa hiện vật |
| Lớp nghiệp vụ được gắn các double | Từng ca | Không giữ tham chiếu đến trạng thái ca trước |

Quy tắc thiết kế là **mỗi phần thay đổi trạng thái phải có một chủ thể thu hồi rõ ràng**. Không nhất thiết tách mọi dòng chuẩn bị thành một fixture, nhưng phải biết phần nào đã hoàn tất khi phần tiếp theo thất bại.

Sổ sở hữu tối thiểu:

| Mục | Ai sở hữu | Khi nào được đưa vào sổ | Điều kiện thu hồi |
|---|---|---|---|
| `repository-double-01` | `plan-A/case-01/attempt-01` | Khi mô hình coi tài nguyên đã được cấp cho ca | Không còn tham chiếu nghiệp vụ; trạng thái ca được loại bỏ |
| `broker-double-01` | Cùng chủ sở hữu | Khi sổ thông điệp của ca tồn tại trong mô hình | Không còn bước xử lý; mọi trạng thái giao nhận của ca được giải quyết hoặc ghi thất bại |
| `artifact-double-01` | Cùng chủ sở hữu | Khi kho hiện vật của ca tồn tại trong mô hình | Hiện vật của ca được loại bỏ trong mô hình |

Nếu chuẩn bị broker bị đánh dấu thất bại sau khi repository đã được cấp, chỉ repository là một tài nguyên đã hoàn tất cần thu hồi, cộng với phần broker nào thực sự được ghi nhận là đã cấp. Không suy ra rằng tất cả đều đã tồn tại, cũng không bỏ quên repository vì “ca chưa bắt đầu”.

## 10. Cleanup là một kết quả cần đối chiếu

Thu hồi nên ngược chiều sử dụng: trước hết giải phóng tham chiếu của lớp nghiệp vụ trong mô hình, rồi thu hồi trạng thái từng phụ thuộc. Với các phụ thuộc độc lập, có thể chọn thứ tự cố định để hồ sơ dễ đọc. Ví dụ này chọn kho hiện vật, broker, sau cùng repository.

Các nguyên tắc:

1. Chỉ thu hồi trạng thái có khóa sở hữu khớp hồ sơ của ca.
2. Tài nguyên chưa từng được cấp được ghi là không cần thu hồi, không phải thu hồi thành công giả.
3. Một lỗi thu hồi không che mất lỗi nghiệp vụ ban đầu.
4. Một lỗi thu hồi không làm mất hồ sơ của những tài nguyên còn lại.
5. Lặp lại bước thu hồi đối với phần đã thu hồi phải cho kết quả ổn định như `ALREADY_RELEASED` trong mô hình.
6. Chỉ kết luận sạch sau khi đối chiếu trạng thái cuối, không chỉ dựa vào việc đã có một mục “cleanup”.

### Hồ sơ thu hồi kỳ vọng của nhánh thành công

Hồ sơ này đi cùng mẫu readiness ở trên. Đây vẫn là tài liệu tổng hợp, không phải nhật ký thực thi:

```json
{
  "record_kind": "synthetic-cleanup",
  "plan_id": "plan-A",
  "case_id": "case-01",
  "attempt_id": "attempt-01",
  "evidence_origin": "authored-example-not-observed",
  "application_references": "RELEASED_IN_MODEL",
  "release_order": [
    "artifact-double-01",
    "broker-double-01",
    "repository-double-01"
  ],
  "final_state": {
    "artifact_objects": 0,
    "broker_pending": 0,
    "broker_in_flight": 0,
    "broker_deduplication_marks": 0,
    "repository_mutable_records": 0,
    "repository_reference_items": 2,
    "repository_reference_revision": "reference-v1",
    "case_observation_entries_retained_in_double": 0
  },
  "ownership_match": true,
  "unresolved_resources": [],
  "cleanup_decision": "CLEAN_IN_MODEL"
}
```

Sổ quan sát của double được đặt lại trong mô hình, còn **bản báo cáo tổng hợp** dùng để học và đối chiếu được giữ riêng. Hai thứ này không mâu thuẫn: thu hồi trạng thái có thể ảnh hưởng ca sau không có nghĩa là xóa bằng chứng của ca trước.

Một báo cáo có `broker_pending = 0` nhưng `broker_in_flight = 1` không đạt điều kiện sạch. Tương tự, `repository_mutable_records = 0` nhưng dữ liệu tham chiếu chỉ còn một mục là thu hồi sai, dù không còn yêu cầu nghiệp vụ nào.

Không dùng một hành động thu hồi toàn cục để sửa hồ sơ không khớp chủ sở hữu. Trong phạm vi bài, cách xử lý là đánh dấu `UNRESOLVED_IN_MODEL`, lưu lý do và không cho bộ hồ sơ đó trở thành tiền đề cho ca khác.

## 11. Phân loại kết quả và chẩn đoán từ hồ sơ có sẵn

Tách ít nhất ba trục đánh giá, thay vì một nhãn xanh hoặc đỏ duy nhất:

| Trục | Câu hỏi |
|---|---|
| Chuẩn bị | Tất cả điều kiện đầu có đủ trong hồ sơ không? |
| Nghiệp vụ | Vết kỳ vọng có thỏa hợp đồng ứng dụng không? |
| Thu hồi | Trạng thái cuối có về đúng điều kiện đã cam kết không? |

Ví dụ các kết luận hợp lệ:

| Tình huống tổng hợp | Chuẩn bị | Nghiệp vụ | Thu hồi | Nhận định |
|---|---|---|---|---|
| Đủ điều kiện, đúng vết, sạch | Đạt | Đạt theo mô hình | Đạt theo mô hình | Bộ hồ sơ nhất quán, chưa chứng minh tương thích hạ tầng |
| Broker sai hợp đồng | Không đạt | Không đánh giá | Đối chiếu phần đã cấp | Lỗi điều kiện đầu, không gán là lỗi nghiệp vụ |
| Xuất hiện hai hiện vật cho cùng thông điệp | Đạt | Không đạt | Vẫn phải đối chiếu | Vi phạm lặp an toàn trong mô hình |
| Đúng nghiệp vụ nhưng còn dấu xử lý trùng | Đạt | Đạt theo mô hình | Không đạt | Không được tái sử dụng trạng thái này cho ca sau |
| Kho hiện vật chưa từng được cấp | Không đạt | Không đánh giá | Không cần thu hồi kho đó | Thu hồi những phần khác đã được cấp |

### Những thông tin nên có trong báo cáo CI dự kiến

Khi thiết kế cách báo cáo cho tích hợp liên tục, chỉ cần mô tả cấu trúc kết quả, chưa cần tạo workflow:

- Mã bộ hồ sơ, ca và lần thử.
- Các phiên bản hợp đồng ứng dụng và phiên bản tài liệu tham chiếu.
- Tên các double cùng giới hạn độ trung thực.
- Quyết định chuẩn bị, kết quả nghiệp vụ và kết quả thu hồi riêng biệt.
- Mã lý do ổn định, chẳng hạn `CONTRACT_MISMATCH` hoặc `OWNERSHIP_MISMATCH`.
- Chênh lệch cụ thể giữa trạng thái mong đợi và hồ sơ được cung cấp.
- Những khoảng trống tương thích cần được đánh giá trong phạm vi riêng.

Không đưa dữ liệu cá nhân, bí mật hoặc toàn bộ cấu hình môi trường vào bằng chứng. Trong bài, mọi dữ kiện đều là tổng hợp. Không chuyển một hồ sơ mẫu thành “kết quả CI đã đạt” vì nó có nhãn `READY` hoặc `CLEAN_IN_MODEL`.

## Sản phẩm mẫu: bộ hồ sơ đầu-cuối cho yêu cầu báo cáo

Sản phẩm bàn giao là **bản đặc tả đối chiếu ngoại tuyến**, không phải chương trình hoặc báo cáo CI đã chạy. Đầu vào là ca `plan-A/case-01/attempt-01` ở mục 2: `REQ-DEMO-01`, `MSG-DEMO-01`, loại báo cáo `inventory-summary`; ba double đúng hợp đồng, trạng thái thay đổi ban đầu rỗng, hai mục `reference-v1` bất biến và đồng hồ cố định. Hồ sơ readiness ở mục 6, vết ở mục 8 và hồ sơ cleanup ở mục 10 tạo thành một bộ duy nhất.

### Đầu ra hoàn chỉnh và tiêu chí chấp nhận

| Chặng đối chiếu | Given — dữ kiện được cho | When — điều kiện xét trên tài liệu | Then — kết luận kỳ vọng |
|---|---|---|---|
| Chuẩn bị | Ba double đúng khóa sở hữu; hợp đồng lần lượt `report-record-v2`, `report-event-v1`, `artifact-v1`; có chủ thể thu hồi | Mọi bộ đếm thay đổi bằng 0 và có 2 mục `reference-v1` | `ELIGIBLE_IN_MODEL`, đủ điều kiện xét vết nghiệp vụ |
| Ghi yêu cầu | `request_id = REQ-DEMO-01` hợp lệ và chưa tồn tại trong ca | Vết ghi yêu cầu và ý định thông điệp được mô tả | Một bản ghi, một thông điệp `MSG-DEMO-01`, chưa có hiện vật |
| Hoàn tất nghiệp vụ | Thông điệp trong vết đi từ chờ sang đang xử lý | Vết ghi một hiện vật và đổi bản ghi sang `completed` | Nghiệp vụ đạt theo mô hình, chưa được suy ra xác nhận đã hoàn tất |
| Xác nhận | Bản ghi đã `completed`, có một hiện vật | Vết có sự kiện xác nhận trong double | 0 chờ, 0 đang xử lý, còn 1 dấu xử lý trùng cho thông điệp |
| Thu hồi | Đã giải phóng tham chiếu nghiệp vụ; chủ sở hữu vẫn khớp | Đối chiếu lần lượt kho hiện vật, broker, repository | 0 trạng thái thay đổi và sổ quan sát trong double; giữ 2 mục `reference-v1`; `CLEAN_IN_MODEL` |

Bản tổng hợp sau đây là đầu ra dự kiến để người học so với các hồ sơ chi tiết. Các nhãn `PASS_IN_MODEL` chỉ biểu diễn kết quả mong đợi từ dữ kiện tổng hợp:

```json
{
  "record_kind": "synthetic-case-summary",
  "evidence_origin": "authored-example-not-observed",
  "owner": "plan-A/case-01/attempt-01",
  "request_id": "REQ-DEMO-01",
  "message_id": "MSG-DEMO-01",
  "contracts": {
    "repository-double-01": "report-record-v2",
    "broker-double-01": "report-event-v1",
    "artifact-double-01": "artifact-v1"
  },
  "preparation": "ELIGIBLE_IN_MODEL",
  "business": "PASS_IN_MODEL",
  "before_cleanup": {
    "request_status": "completed",
    "repository_mutable_records": 1,
    "artifact_objects": 1,
    "broker_pending": 0,
    "broker_in_flight": 0,
    "broker_deduplication_marks": 1
  },
  "cleanup": "CLEAN_IN_MODEL",
  "after_cleanup": {
    "application_references": "RELEASED_IN_MODEL",
    "repository_mutable_records": 0,
    "repository_reference_items": 2,
    "repository_reference_revision": "reference-v1",
    "artifact_objects": 0,
    "broker_pending": 0,
    "broker_in_flight": 0,
    "broker_deduplication_marks": 0,
    "case_observation_entries_retained_in_double": 0
  },
  "unresolved_resources": [],
  "infrastructure_compatibility": "NOT_ASSESSED"
}
```

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Khóa sở hữu thống nhất:** mọi hồ sơ dùng cùng bộ plan/ca/lần thử để tránh ghép readiness của lần này với cleanup của lần khác. Tên tài nguyên giống nhau tự nó không đủ chứng minh cùng chủ sở hữu.
2. **Tách ba kết luận:** `preparation`, `business` và `cleanup` độc lập, vì điều kiện đầu đạt không chứng minh nghiệp vụ đúng và nghiệp vụ đúng không chứng minh thu hồi sạch.
3. **Giữ trạng thái trước và sau cleanup:** dấu xử lý trùng là hợp lệ sau nghiệp vụ nhưng phải được thu hồi trước ca mới; còn dữ liệu tham chiếu phải được giữ nguyên. Chỉ ghi một tổng số bằng 0 sẽ làm mất sự phân biệt này.

**Nhánh ngoại lệ độc lập:** giữ điều kiện đầu hợp lệ nhưng cho dữ kiện “ghi hiện vật thất bại”. Đầu ra nghiệp vụ phải là không đạt, 0 hiện vật và trạng thái yêu cầu chưa phải `completed`; không tự thêm sự kiện xác nhận thành công. Broker phải được đối chiếu cả phần đang xử lý. Nếu hồ sơ cuối vẫn còn 1 mục `in_flight`, kết luận cleanup là `UNRESOLVED_IN_MODEL` với broker trong danh sách chưa giải quyết; không tái dùng trạng thái này cho ca khác. Chỉ khi một hồ sơ cuối phù hợp được cung cấp mới có thể kết luận sạch, và kết luận đó vẫn không đổi thất bại nghiệp vụ thành thành công. Nhánh này không cộng dồn với nhánh thành công trong JSON.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao làm kết luận yếu | Điều chỉnh trong bản kế hoạch |
|---|---|---|
| Tất cả double luôn báo thành công | Không có bằng chứng cho nhánh lỗi | Tách các kịch bản lỗi xác định trước |
| Dùng chung trạng thái thay đổi giữa các ca | Kết quả phụ thuộc thứ tự | Đặt trạng thái và chủ sở hữu theo từng ca |
| Xem broker rỗng là xử lý xong | Có thể còn mục đang xử lý | Đối chiếu cả pending, in-flight và kết quả nghiệp vụ |
| Gắn một cờ sẵn sàng mà không có điều kiện | Không biết cờ chứng minh điều gì | Ghi hợp đồng, dữ liệu đầu và quyền sở hữu |
| Thu hồi xong nhưng không đối chiếu | Có thể vẫn sót dấu hoặc mất dữ liệu tham chiếu | Ghi trạng thái cuối và chênh lệch |
| Coi fake như sản phẩm thật | Bỏ qua khác biệt quan trọng của adapter và hạ tầng | Công bố rõ mức bằng chứng và phần chưa kiểm chứng |
| Chạy lại để che lỗi không xác định | Làm mất nguyên nhân ban đầu | Giữ hồ sơ lỗi, phân loại trước khi sửa kế hoạch |

## Bài thực hành

Không viết hay chạy chương trình. Chỉ dùng dữ liệu được cho để lập quyết định và bảng trách nhiệm.

### Bài 1 (A): hồ sơ nào đủ điều kiện?

Một ca mới vẫn yêu cầu `report-record-v2`, `report-event-v1`, `artifact-v1`, 2 mục tham chiếu, không có dữ liệu nghiệp vụ và không có thông điệp. Cả ba tài nguyên phải thuộc `plan-B/case-02/attempt-01`.

Hồ sơ được cung cấp:

| Tài nguyên | Chủ sở hữu | Hợp đồng | Trạng thái tổng hợp |
|---|---|---|---|
| Repository | `plan-B/case-02/attempt-01` | `report-record-v2` | 0 bản ghi nghiệp vụ; 2 mục tham chiếu; đã có chủ thể thu hồi |
| Broker | `plan-B/case-02/attempt-01` | `report-event-v0` | 0 chờ; 0 đang xử lý; 0 dấu xử lý trùng; đã có chủ thể thu hồi |
| Kho hiện vật | `plan-B/case-01/attempt-01` | `artifact-v1` | 0 hiện vật; đã có chủ thể thu hồi |

Câu hỏi:

1. Quyết định chung là gì?
2. Có bao nhiêu vấn đề độc lập? Nêu chính xác từng vấn đề.
3. Tại sao toàn bộ bộ đếm bằng 0 vẫn chưa đủ?
4. Có thể tự gán lại chủ sở hữu kho hiện vật để tiếp tục không?

### Bài 2 (B): nghiệp vụ đạt nhưng thu hồi chưa sạch

Xét riêng một ca khác. Điều kiện đầu phù hợp mẫu của `case-01`. Sau vết nghiệp vụ đúng, hồ sơ cuối có:

- Repository: 0 bản ghi nghiệp vụ, 2 mục tham chiếu đúng phiên bản.
- Broker: 0 chờ, 1 đang xử lý, 0 dấu xử lý trùng.
- Kho hiện vật: 0 hiện vật.
- Tất cả chủ sở hữu đều khớp ca.

Hãy viết kết luận riêng cho nghiệp vụ và thu hồi. Không sửa hồ sơ bằng cách bỏ qua cột đang xử lý.

### Bài 3 (C): chuẩn bị chỉ hoàn tất một phần

Một ca độc lập ghi nhận repository đã được cấp, broker mới chỉ có mô tả hợp đồng nhưng chưa được cấp, kho hiện vật chưa được xét. Lỗi chuẩn bị xuất hiện tại bước broker. Hãy liệt kê:

- Tài nguyên đã có trách nhiệm thu hồi.
- Tài nguyên phải ghi là chưa được cấp.
- Vì sao không có kết quả nghiệp vụ của ca.
- Bằng chứng còn thiếu trước khi có thể kết luận toàn bộ phần đã cấp đã sạch.

### Bài 4 (D): thiết kế báo cáo cho thông điệp lặp

Một ca độc lập `plan-D/case-04/attempt-01` có đủ điều kiện đầu như ca mẫu: đúng ba hợp đồng, trạng thái thay đổi rỗng, 2 mục `reference-v1` và trách nhiệm thu hồi đã ghi nhận. Vết tổng hợp cho biết: một yêu cầu hợp lệ tạo một bản ghi và một thông điệp; lần xử lý đầu hoàn tất, tạo một hiện vật và một dấu xử lý trùng. Cùng `message_id` xuất hiện lần hai; double chỉ ghi nhận đã xử lý, không tạo thêm bản ghi hoặc hiện vật, và sau hai lần đều có xác nhận. Hồ sơ sau cleanup có mọi bộ đếm thay đổi và sổ quan sát trong double bằng 0, các tham chiếu nghiệp vụ đã giải phóng, giữ nguyên 2 mục `reference-v1`, chủ sở hữu khớp và không còn tài nguyên chưa giải quyết.

Hãy lập bảng gồm bốn dòng: trước nghiệp vụ, sau lần xử lý đầu, sau lần lặp và sau cleanup. Mỗi dòng ghi số bản ghi, hiện vật, thông điệp đang xử lý và dấu xử lý trùng. Sau đó viết ba kết luận chuẩn bị/nghiệp vụ/thu hồi, cùng hai giới hạn về điều bộ hồ sơ này chưa chứng minh. Không viết workflow hoặc chạy phép kiểm tra nào.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

**1 (A):** Kết luận `BLOCKED_IN_MODEL`. Có hai vấn đề độc lập: broker dùng `report-event-v0` thay vì `report-event-v1`; kho hiện vật thuộc `case-01` thay vì `case-02`. Bộ đếm rỗng không chứng minh tính tương thích hoặc quyền sở hữu. Không tự gán lại chủ sở hữu; cần một hồ sơ cấp đúng cho ca trước khi đánh giá lại.

**2 (B):** Kết quả nghiệp vụ được mô tả là đạt, nhưng thu hồi không đạt vì còn một mục `in_flight`. Bộ hồ sơ phải giữ hai kết luận này riêng biệt, ghi broker là phần chưa giải quyết và không dùng trạng thái đó cho ca tiếp theo.

**3 (C):** Repository là tài nguyên đã được cấp nên cần đối chiếu thu hồi. Broker và kho hiện vật được ghi là chưa cấp; không tạo một tuyên bố thu hồi thành công cho chúng. Nghiệp vụ không được đánh giá do chuẩn bị thất bại. Còn thiếu trạng thái cuối của repository, sự khớp chủ sở hữu và bằng chứng rằng các tham chiếu vào trạng thái của ca đã được giải phóng trong mô hình.

**4 (D):** Bảng kết quả từ dữ kiện đề bài:

| Mốc đối chiếu | Bản ghi | Hiện vật | Đang xử lý | Dấu xử lý trùng |
|---|---:|---:|---:|---:|
| Trước nghiệp vụ | 0 | 0 | 0 | 0 |
| Sau lần đầu và xác nhận | 1 | 1 | 0 | 1 |
| Sau lần lặp và xác nhận | 1 | 1 | 0 | 1 |
| Sau cleanup | 0 | 0 | 0 | 0 |

Chuẩn bị `ELIGIBLE_IN_MODEL`, nghiệp vụ `PASS_IN_MODEL`, thu hồi `CLEAN_IN_MODEL`. Lần lặp không tăng số bản ghi hoặc hiện vật vì hợp đồng dùng dấu xử lý trùng; dấu chỉ bị thu hồi ở cuối vòng đời ca. Hai giới hạn là chưa chứng minh giao nhận/độ bền của broker thật và chưa chứng minh ngữ nghĩa giao dịch của cơ sở dữ liệu thật. Các kết quả đều là kết luận từ hồ sơ tổng hợp, không phải quan sát thực thi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao fake qua được luồng tạo báo cáo vẫn chưa chứng minh adapter tương thích cơ sở dữ liệu mục tiêu?
2. Stub đồng hồ và spy thông điệp cung cấp hai loại thông tin khác nhau như thế nào?
3. Vì sao không thể coi publisher confirm là bằng chứng consumer hoàn tất nghiệp vụ?
4. Nếu một fixture dùng `yield` lỗi trước `yield`, vì sao kế hoạch vẫn cần biết những phần nào đã được cấp?
5. Tại sao giữ bản báo cáo của ca trước không mâu thuẫn với đặt lại sổ quan sát bên trong double?
6. Một bản ghi nghiệp vụ và ý định phát sự kiện được mô tả cùng ranh giới lưu trữ có đủ chứng minh giao nhận đúng một lần không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Fake chỉ biểu diễn hợp đồng do nhóm định nghĩa, không biểu diễn đầy đủ SQL, driver, khóa và giao dịch của sản phẩm. Vì vậy kết luận chỉ giới hạn ở phối hợp nội bộ ứng dụng.
2. Stub đồng hồ cung cấp đầu vào cố định để suy luận ổn định; spy thông điệp giữ vết đầu ra hoặc tương tác để đối chiếu. Một bên điều khiển dữ kiện, bên kia cung cấp quan sát trong mô hình.
3. Publisher confirm và consumer acknowledgement thuộc hai chặng độc lập; xác nhận broker nhận thông điệp không xác nhận consumer đã xử lý nghiệp vụ. Kế hoạch cần các sự kiện riêng thay vì một cờ thành công chung.
4. Phần sau `yield` của chính fixture lỗi chưa được đi tới, trong khi một số tài nguyên có thể đã được cấp trước lỗi. Sổ sở hữu giúp phân công thu hồi phần đó và không bỏ sót phần của fixture đã chuẩn bị thành công.
5. Sổ quan sát trong double có thể ảnh hưởng ca tiếp theo nên phải đặt lại theo vòng đời; bản báo cáo tách riêng chỉ lưu bằng chứng để đọc. Giữ tài liệu không có nghĩa tái dùng trạng thái thay đổi của double.
6. Không. Mô tả đó giải quyết một ranh giới ghi nhận ý định, chưa chứng minh cách chuyển tiếp, gửi lại, nhận trùng hoặc xác nhận. Phải nêu các giới hạn và quy tắc lặp an toàn, không nâng kết luận mô hình thành cam kết hạ tầng.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ ca chỉ đối chiếu hồ sơ tổng hợp, không có kết luận đã chạy CI hay dịch vụ thật.
- [ ] Mỗi phụ thuộc có hợp đồng và năng lực được ứng dụng dùng, không chỉ có nhãn `READY`.
- [ ] Mọi tài nguyên khớp `plan_id`, `case_id`, `attempt_id` của đúng bộ hồ sơ.
- [ ] Điều kiện đầu đối chiếu đủ bản ghi, thông điệp chờ/đang xử lý, dấu xử lý trùng và hiện vật.
- [ ] Dữ liệu tham chiếu gồm đúng 2 mục `reference-v1`, tách khỏi bộ đếm bản ghi nghiệp vụ.
- [ ] Vết kỳ vọng tách xử lý nghiệp vụ khỏi xác nhận, có nhánh thông điệp lặp và ghi hiện vật thất bại.
- [ ] Sổ sở hữu phân biệt tài nguyên đã cấp với chưa cấp khi chuẩn bị dừng giữa chừng.
- [ ] Hồ sơ cleanup ghi giải phóng tham chiếu, kiểm tra trạng thái cuối và các tài nguyên chưa giải quyết.
- [ ] Báo cáo giữ riêng kết quả chuẩn bị, nghiệp vụ, thu hồi và lỗi ban đầu, không gộp thành một cờ xanh.
- [ ] Hồ sơ không chứa địa chỉ kết nối, bí mật hoặc dữ liệu cá nhân và công bố rõ phần tương thích hạ tầng chưa được đánh giá.

## 12. Tóm tắt quyết định thiết kế

Một kế hoạch phụ thuộc tốt cho integration test cần làm rõ bốn điểm: **hợp đồng nào, trạng thái của ai, sẵn sàng theo bằng chứng gì, thu hồi được xác nhận ra sao**.

Với ví dụ trong bài:

- Chỉ giữ các phụ thuộc cần cho luồng yêu cầu báo cáo.
- Dùng double có hợp đồng và giới hạn độ trung thực rõ ràng.
- Tách dữ liệu tham chiếu bất biến khỏi trạng thái nghiệp vụ từng ca.
- Đánh giá readiness từ hồ sơ tổng hợp, không từ nhãn hoặc thời gian chờ.
- Phân biệt nhận thông điệp, xử lý nghiệp vụ và xác nhận trong mô hình.
- Thu hồi theo sổ sở hữu, kể cả khi chuẩn bị chỉ hoàn tất một phần.
- Không gộp thành công nghiệp vụ với thành công thu hồi.
- Không xem bằng chứng ngoại tuyến là bằng chứng đã chạy CI hoặc đã tương thích cơ sở dữ liệu và broker thật.

Các tài liệu phiên bản được dẫn tại từng nội dung giúp kiểm tra những nhận định cụ thể về pytest 8.4, Python 3.13, PostgreSQL 17 và RabbitMQ 4.1. Các hồ sơ, nhãn hợp đồng và quy tắc tình huống còn lại đều do bài học định nghĩa để phục vụ việc lập kế hoạch, không phụ thuộc vào một môi trường đang vận hành.

## Tài liệu tham khảo

- [pytest 8.4 — Teardown/Cleanup](https://docs.pytest.org/en/8.4.x/how-to/fixtures.html#teardown-cleanup-aka-fixture-finalization)
  Tra cứu quan hệ fixture, phần teardown sau `yield` và hành vi khi chuẩn bị fixture thất bại.
- [Python 3.13 — sqlite3: connection context manager](https://docs.python.org/3.13/library/sqlite3.html#how-to-use-the-connection-context-manager)
  Đối chiếu giới hạn quản lý vòng đời kết nối; không dùng “trong bộ nhớ” làm lý do bỏ trách nhiệm thu hồi.
- [PostgreSQL 17 — Transaction Isolation](https://www.postgresql.org/docs/17/transaction-iso.html)
  Tra cứu lưu ý về sequence để nhận diện khoảng cách giữa quy tắc rollback của fake và sản phẩm cơ sở dữ liệu.
- [RabbitMQ 4.1 — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/4.1/confirms#are-publisher-confirms-related-to-consumer-delivery-acknowledgements)
  Phân biệt hai chặng xác nhận, làm cơ sở tách trạng thái broker double khỏi kết quả nghiệp vụ.
