# Căn cứ kiểm thử (test basis): yêu cầu, hợp đồng, mô hình và tài liệu

## 1. Kiểm thử phải có căn cứ: “đúng” theo điều gì?

Giả sử bạn kiểm tra tính năng đặt phòng họp. Người dùng chọn phòng A lúc 09:00–10:00, hệ thống báo **Đặt thành công**. Bạn có thể kết luận chức năng đúng chưa?

Chưa đủ. Cần biết: phòng có còn trống không; ai được phép đặt; quy tắc xử lý lịch trùng là gì; giờ hiển thị theo múi giờ nào; thao tác có thực sự tạo bản ghi; và hệ thống phải phản hồi ra sao nếu hai người đặt cùng lúc. **Không thể đánh giá đúng/sai một cách đáng tin cậy nếu chưa xác định căn cứ dùng để đối chiếu hành vi thực tế.**

Trong chương **Đối tượng và căn cứ** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này tập trung vào **test basis** — nguồn thông tin giúp người kiểm thử xác định *cần kiểm tra điều gì* và *dựa vào đâu để biết kết quả nào được chấp nhận*. Các nguồn quan trọng gồm yêu cầu, hợp đồng, mô hình và tài liệu liên quan.

Sau bài học, bạn có thể:

1. Phân biệt **đối tượng kiểm thử (test object)**, **căn cứ kiểm thử (test basis)**, **điều kiện kiểm thử (test condition)**, **test case**, **test oracle** và **test evidence**.
2. Nhận diện nguồn căn cứ phù hợp trong yêu cầu chức năng/phi chức năng, hợp đồng API, cấu trúc dữ liệu, mô hình trạng thái, kiến trúc và tài liệu nghiệp vụ.
3. Chuyển một căn cứ có phiên bản rõ ràng thành điều kiện, dữ liệu, thao tác và kết quả kỳ vọng kiểm chứng được.
4. Xử lý yêu cầu mơ hồ, thiếu thông tin hoặc mâu thuẫn mà không tự bịa kết quả đúng.
5. Thiết lập truy vết hai chiều giữa căn cứ, rủi ro, test case, defect và quyết định chất lượng.
6. Chọn test thủ công/tự động, cấp độ kiểm thử và độ sâu dựa trên nguồn căn cứ cùng rủi ro còn lại.

**Tình huống xuyên suốt:** một dịch vụ đặt phòng họp trong doanh nghiệp, có giao diện web và API. Quy tắc, response và ngưỡng trong bài đều là **giả định đã được thống nhất riêng cho ví dụ học tập**, không phải hợp đồng của một sản phẩm có thật.

## 2. Test basis là gì, và khác gì với đối tượng kiểm thử?

### 2.1. Khái niệm và vai trò

**Test basis (căn cứ kiểm thử)** là tập thông tin được dùng làm cơ sở để phân tích, thiết kế và đánh giá các phép kiểm thử. Căn cứ có thể là tài liệu được phê duyệt, mô hình, quy định, hợp đồng kỹ thuật, ví dụ nghiệp vụ được xác nhận hoặc nguồn thông tin phù hợp khác. Nó không nhất thiết là một tệp duy nhất, cũng không nhất thiết được trình bày dưới dạng văn bản dài.

Căn cứ kiểm thử giúp trả lời:

- **Tính năng được kỳ vọng làm gì?** Ví dụ: không đặt trùng phòng đang được sử dụng.
- **Điều kiện nào thay đổi hành vi?** Ví dụ: tài khoản khác đặt đồng thời.
- **Giao diện hệ thống cam kết những gì?** Ví dụ: API trả mã 409 cho khung giờ bị chiếm.
- **Dữ liệu và trạng thái hợp lệ là gì?** Ví dụ: giờ bắt đầu phải trước giờ kết thúc.
- **Yêu cầu chất lượng nào cần đo?** Ví dụ: thời gian phản hồi ở tải đã thống nhất.
- **Điều gì không nằm trong phạm vi?** Ví dụ: phiên bản hiện tại chưa hỗ trợ đặt phòng định kỳ.

### 2.2. Bộ thuật ngữ không nên nhầm lẫn

| Khái niệm | Câu hỏi trả lời | Ví dụ đặt phòng |
| --- | --- | --- |
| **Test object — Đối tượng kiểm thử** | Phần nào của hệ thống đang được kiểm tra? | Hàm kiểm tra lịch trùng, API đặt phòng, giao diện web, dịch vụ lưu lịch |
| **Test basis — Căn cứ kiểm thử** | Dựa trên thông tin nào để xác định điều đúng? | Quy tắc một phòng chỉ có một lịch Confirmed tại một thời điểm |
| **Test condition — Điều kiện kiểm thử** | Khía cạnh/thuộc tính nào cần kiểm chứng? | Không có hai lịch Confirmed chồng lấn cho cùng một phòng |
| **Test case — Ca kiểm thử** | Chạy dữ liệu và thao tác cụ thể nào, mong đợi gì? | Hai tài khoản gửi yêu cầu đặt phòng A lúc 09:00–10:00 gần đồng thời |
| **Test procedure/script** | Thực thi ca như thế nào, theo trình tự nào? | Seed phòng, gửi request, chờ xử lý, truy vấn trạng thái cuối |
| **Test oracle — Căn cứ xác định expected** | Vì sao kết quả kỳ vọng là đúng? | Quy tắc sức chứa phòng và hợp đồng API đã được chốt |
| **Test evidence — Bằng chứng kiểm thử** | Quan sát được điều gì trên build và môi trường nào? | Response, request ID, DB state, timestamp, log và kết quả assertion |

**Điểm then chốt:** test basis thường **chứa hoặc dẫn tới thông tin làm oracle**, nhưng không đồng nghĩa mọi dòng tài liệu đều là một oracle hoàn chỉnh. Một user story có thể nói “đặt phòng nhanh và thuận tiện” — điều đó là định hướng, song chưa đủ để xác định thời gian phản hồi nào là Pass.

### 2.3. Chuỗi từ căn cứ tới bằng chứng

~~~mermaid
flowchart TD
    A["Test basis: yêu cầu, hợp đồng, mô hình, tài liệu"] --> B["Làm rõ quy tắc và rủi ro"]
    B --> C["Test conditions cần kiểm tra"]
    C --> D["Test cases: input, state, steps, expected"]
    D --> E["Test procedure: chạy trên build và môi trường"]
    E --> F["Actual result và test evidence"]
    F --> G{"So sánh theo oracle hợp lệ"}
    G -- "Khớp" --> H["Pass trong phạm vi đã kiểm tra"]
    G -- "Lệch" --> I["Fail và điều tra defect"]
    G -- "Không đủ điều kiện" --> J["Blocked / yêu cầu làm rõ"]
~~~

Chữ **Pass** ở đây không chứng minh sản phẩm không còn khiếm khuyết: nó chỉ cho biết các phép kiểm tra đã thực hiện đáp ứng expected được xác định từ căn cứ hợp lệ trong điều kiện thực thi tương ứng.

## 3. Yêu cầu là một nhóm căn cứ kiểm thử quan trọng

### 3.1. Những dạng yêu cầu thường gặp

| Dạng căn cứ | Nội dung thường chứa | Điều có thể suy ra để kiểm thử |
| --- | --- | --- |
| **Mục tiêu nghiệp vụ** | Tại sao sản phẩm tồn tại, lợi ích kỳ vọng | Kịch bản và rủi ro có ý nghĩa, tiêu chí validation |
| **User story / use case** | Ai làm gì, trong bối cảnh và mục đích nào | Luồng chính, luồng thay thế, điều kiện bắt đầu/kết thúc |
| **Acceptance criteria** | Những điều kiện cần đạt để câu chuyện được chấp nhận | Test condition và expected nghiệp vụ cụ thể |
| **Yêu cầu chức năng** | Quy tắc nhập liệu, quyền, trạng thái, tính toán, xử lý lỗi | Ca hợp lệ, không hợp lệ, biên và chuyển trạng thái |
| **Yêu cầu phi chức năng** | Hiệu năng, độ tin cậy, bảo mật, khả dụng, tiếp cận | Bài đo tải, phục hồi, phân quyền, keyboard, khả năng sử dụng |
| **Quy tắc dữ liệu** | Miền giá trị, duy nhất, quan hệ, tính toàn vẹn | Test ràng buộc, dữ liệu trùng, kiểm tra nhất quán |
| **Quy định/chính sách áp dụng** | Nghĩa vụ hoặc giới hạn phải đáp ứng trong phạm vi sản phẩm | Kiểm tra tuân thủ theo bản và bối cảnh đã xác nhận |

Yêu cầu có thể xuất hiện trong ticket, tiêu chí nghiệm thu, tài liệu BRD/SRS, cuộc họp đã ghi nhận, backlog hay quyết định thiết kế được phê duyệt. **Nơi lưu không làm cho nội dung tự động chính xác**: cần xét phiên bản, trạng thái phê duyệt và người có thẩm quyền.

### 3.2. Yêu cầu có thể kiểm thử cần đủ rõ

So sánh hai câu:

> “Hệ thống cho phép đặt phòng nhanh, không bị trùng.”

Câu này nêu ý định nhưng thiếu cách đánh giá. Hãy làm rõ thành những yêu cầu ví dụ:

- **REQ-01:** Với một phòng có sức chứa một cuộc họp tại một thời điểm, tối đa một lịch ở trạng thái **Confirmed** được phép chiếm dụng một khoảng thời gian bất kỳ.
- **REQ-02:** Nếu khoảng mới chồng lấn với lịch Confirmed hiện có trong cùng phòng, dịch vụ từ chối yêu cầu, không tạo thêm lịch Confirmed.
- **REQ-03:** Tại tải tham chiếu 50 người dùng ảo đồng thời trong 10 phút trên môi trường hiệu năng đã quy định, **p95 thời gian phản hồi** của API đặt phòng phải không vượt 2 giây; tỷ lệ lỗi được đo và báo cáo riêng.

REQ-03 có ngưỡng **giả định phục vụ ví dụ**. Trong dự án thật, cần chốt tải, dữ liệu, percentile, cách đo, trạng thái lỗi được tính và môi trường trước khi dùng nó làm tiêu chí Pass/Fail.

### 3.3. Những thành phần cần làm rõ trước khi viết expected

- **Đối tượng và phạm vi:** phòng nào, tài khoản nào, tổ chức nào, phiên bản sản phẩm nào?
- **Điều kiện trước:** phòng còn trống, quyền đã xác thực, trạng thái đơn/lịch ban đầu.
- **Quy tắc chính:** thời gian hợp lệ, điều kiện chiếm chỗ, thứ tự ưu tiên.
- **Ngoại lệ:** hết chỗ, mất kết nối, dữ liệu thiếu hoặc không hợp lệ.
- **Đầu ra:** thông báo, status code, số bản ghi, dữ liệu lưu, trạng thái sau thao tác.
- **Ranh giới và đơn vị:** 08:00–18:00 tính theo múi giờ nào; thời điểm cuối có bao gồm không?
- **Đầu mối xác nhận:** ai là người có quyền chốt những điểm chưa rõ?

Một yêu cầu chưa rõ vẫn là **đầu vào cho phân tích**, nhưng không nên tùy tiện biến thành expected rồi gọi sản phẩm là lỗi khi actual khác giả định cá nhân.

## 4. Hợp đồng kỹ thuật (contract) là căn cứ kiểm thử ở ranh giới hệ thống

### 4.1. Hợp đồng API mô tả những gì?

Một **API contract** có thể quy định:

- Đường dẫn, phương thức, tham số path/query/header.
- Yêu cầu xác thực và quyền truy cập.
- Cấu trúc request/response, kiểu dữ liệu, trường bắt buộc, enum.
- Status code và mã lỗi nghiệp vụ.
- Quy tắc retry, idempotency, timeout và phiên bản giao thức.
- Giới hạn kích thước, phân trang, định dạng ngày giờ.
- Hành vi tương thích giữa phiên bản client và server.

Ví dụ, hợp đồng có thể yêu cầu **POST /v1/bookings** với các trường `roomId`, `startAt`, `endAt`, header `Idempotency-Key`. Nếu thiếu `roomId`, hệ thống phải từ chối bằng cách đã quy định; nếu phòng đã kín, hệ thống phải trả phản hồi xung đột theo hợp đồng.

### 4.2. Schema xác minh hình dạng; nghiệp vụ xác minh ý nghĩa

Một request minh họa:

~~~json
{
  "roomId": "ROOM-A",
  "startAt": "2027-03-05T09:00:00+07:00",
  "endAt": "2027-03-05T10:00:00+07:00"
}
~~~

Schema có thể xác minh `roomId` là chuỗi không rỗng và `startAt`/`endAt` là các chuỗi ngày giờ theo chuẩn được quy định. Nhưng **đúng schema chưa chắc đúng nghiệp vụ**:

- `endAt` phải sau `startAt`.
- Giờ đặt phải nằm trong khung được phép.
- Phòng phải tồn tại và được phép đặt.
- Khung thời gian không được chồng lấn lịch Confirmed.
- Người gửi phải có quyền thao tác với phòng/tổ chức tương ứng.

Vì thế, cần **kết hợp căn cứ hợp đồng kỹ thuật và căn cứ nghiệp vụ**. Một test API chỉ kiểm tra HTTP 201 chưa đủ chứng minh trạng thái lịch cuối đúng.

### 4.3. Bảng hợp đồng API minh họa

Trong toàn bộ ví dụ dưới đây, nhóm giả định đã chốt:

| Tình huống | Hợp đồng response | Điều cần xác minh |
| --- | --- | --- |
| Tạo lịch hợp lệ lần đầu | **201 Created**, trả `bookingId`, `status=CONFIRMED` | Đã lưu đúng một lịch hợp lệ |
| Gửi lại **cùng key và cùng payload** cho cùng người dùng | **200 OK**, trả đúng `bookingId` trước đó | Không tạo lịch bổ sung |
| Dùng cùng key nhưng payload khác | **409 Conflict**, mã lỗi `IDEMPOTENCY_KEY_REUSED` | Không tạo hoặc sửa lịch ngoài dự kiến |
| Phòng đã bị chiếm trong khung chồng lấn | **409 Conflict**, mã lỗi `SLOT_UNAVAILABLE` | Không tạo thêm lịch Confirmed |
| Dữ liệu không hợp lệ theo quy tắc thời gian | **422 Unprocessable Content**, mã lỗi `INVALID_TIME_RANGE` | Không thay đổi dữ liệu |
| Tài khoản không được phép hủy lịch người khác | **403 Forbidden** theo giả định hợp đồng của ví dụ | Không hủy hoặc sửa lịch của người khác |

Trong dự án khác, API có thể trả mã hoặc cấu trúc khác. **Các status code ở đây là quy ước của hợp đồng ví dụ, không phải quy tắc buộc mọi dịch vụ phải dùng giống hệt.**

### 4.4. Contract testing và kiểm thử đầu-cuối bổ sung cho nhau

- **Contract testing:** xác minh bên cung cấp và bên tiêu thụ tương tác theo giao diện đã thống nhất, gồm cấu trúc và các hành vi được mô tả.
- **Integration testing:** kiểm tra thành phần tương tác trong cấu hình tích hợp thực hoặc gần thực.
- **System/end-to-end testing:** xem luồng người dùng hoàn chỉnh hoạt động ra sao, gồm UI, API, dữ liệu và phụ thuộc.

Một contract test Pass với mock **không chứng minh** dịch vụ bên ngoài ở môi trường thật luôn xử lý timeout, lỗi, dữ liệu hoặc thứ tự sự kiện như mock. Ngược lại, một luồng end-to-end Pass trong trường hợp bình thường chưa đủ bảo đảm tất cả mã lỗi được tuân thủ.

## 5. Mô hình là căn cứ để nhận diện trạng thái và chuyển tiếp

### 5.1. Vì sao cần mô hình nếu đã có yêu cầu?

Yêu cầu bằng lời thường dễ bỏ sót nhánh. Mô hình giúp hình dung:

- **Trạng thái:** Draft, Confirmed, Cancelled.
- **Chuyển trạng thái:** thao tác nào hợp lệ và thao tác nào bị từ chối.
- **Quan hệ dữ liệu:** phòng, lịch, người đặt, quyền sở hữu.
- **Luồng dữ liệu:** request đi qua API, dịch vụ đặt chỗ, DB, hệ thống thông báo.
- **Tương tranh:** hai yêu cầu cùng đọc trạng thái “còn trống” có thể cạnh tranh ra sao.

Mô hình được dùng làm căn cứ khi **phù hợp với yêu cầu đã chốt**. Nếu mô hình chưa được duyệt hoặc mâu thuẫn với nghiệp vụ, hãy ghi câu hỏi cần giải quyết thay vì coi hình vẽ là chân lý.

### 5.2. Mô hình trạng thái đặt phòng

Đối với ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: Tạo lịch hợp lệ
    Draft --> Draft: Dữ liệu sai / không còn chỗ
    Confirmed --> Confirmed: Retry cùng key / không tạo thêm lịch
    Confirmed --> Cancelled: Chủ sở hữu hủy trước ngưỡng
    Confirmed --> Confirmed: Hủy sai quyền hoặc quá hạn
    Cancelled --> Cancelled: Xem lại lịch đã hủy
~~~

Cần nhớ `Draft` trong sơ đồ có thể chỉ là **trạng thái ở phía UI**, không nhất thiết là bản ghi được lưu vào DB. Nếu thiết kế thật không có trạng thái Draft, test phải dùng đúng trạng thái được hệ thống định nghĩa.

Một mô hình hữu ích cho phép suy ra **test chuyển trạng thái** và **chuyển trạng thái không hợp lệ**:

| Trạng thái trước | Sự kiện | Kết quả kỳ vọng theo mô hình |
| --- | --- | --- |
| Draft | Đặt phòng hợp lệ | Confirmed |
| Draft | Đặt khung đã bị chiếm | Không tạo Confirmed |
| Confirmed | Gửi lại cùng key và payload | Vẫn cùng một lịch Confirmed |
| Confirmed | Chủ sở hữu hủy đủ sớm | Cancelled |
| Confirmed | Người không sở hữu yêu cầu hủy | Vẫn Confirmed, từ chối |
| Confirmed | Hủy sau mốc cho phép | Vẫn Confirmed, từ chối |
| Cancelled | Xem thông tin | Thể hiện lịch đã hủy, không tái chiếm chỗ |

### 5.3. Mô hình thời gian giúp thiết kế test biên

Giả sử quy tắc của ví dụ nói:

- Phòng được đặt trong khung **08:00 đến 18:00 theo Asia/Ho_Chi_Minh**.
- Thời điểm bắt đầu được phép từ 08:00; thời điểm kết thúc tối đa 18:00.
- Khoảng đặt được biểu diễn **[startAt, endAt)**: gồm điểm bắt đầu, không gồm điểm kết thúc.
- Thời lượng hợp lệ từ **30 đến 120 phút**, kể cả hai đầu biên.
- Chủ sở hữu được phép hủy khi **thời điểm bắt đầu cách hiện tại ít nhất 120 phút**, tính theo thời điểm tuyệt đối.

Với khoảng nửa mở [start, end), lịch A từ **09:00–10:00** và lịch B từ **10:00–11:00** **không chồng lấn**. Nếu B bắt đầu lúc **09:59:59**, hai lịch chồng lấn.

Kiểm tra hủy ở mốc bắt đầu 10:00 cùng ngày:

| Thời điểm yêu cầu hủy theo giờ Việt Nam | Còn trước lịch bao lâu? | Kỳ vọng |
| --- | --- | --- |
| 07:59:59 | 120 phút 1 giây | Được hủy |
| **08:00:00** | **120 phút** | **Được hủy** |
| **08:00:01** | **119 phút 59 giây** | **Bị từ chối** |

Mốc ví dụ giúp xác định các ca giá trị biên. Để chạy được, test cần kiểm soát đồng hồ hoặc cung cấp thời gian giả lập phù hợp, tránh thay đổi đồng hồ dùng chung gây nhiễu.

### 5.4. Mô hình dữ liệu và kiến trúc cũng là căn cứ

Một data model giả định chứa các thực thể:

- `Room(roomId, name, capacity)`
- `Booking(bookingId, roomId, ownerId, startAt, endAt, status)`
- `IdempotencyRecord(ownerId, key, payloadFingerprint, bookingId)`

Đây là **mô hình khái niệm**, không phải schema triển khai bắt buộc. Nó gợi ý các điều kiện kiểm thử:

- `roomId` phải tham chiếu phòng tồn tại.
- Một booking chỉ thuộc về một chủ sở hữu được xác định.
- Nhiều yêu cầu retry cùng key/payload không tạo nhiều booking.
- Trạng thái cuối của booking phải nhất quán với kết quả API.
- Kiểm tra chồng lấn phải dựa trên phòng và khoảng thời gian, kể cả yêu cầu đồng thời.

Kiểm thử thiết kế dữ liệu không chỉ xem các kiểu cột: **ràng buộc nghiệp vụ khi cập nhật đồng thời** có thể cần test tích hợp với DB thật.

## 6. Tài liệu và nguồn khác cũng có thể là căn cứ

### 6.1. Không giới hạn vào tài liệu đặc tả có tên “Requirements”

| Nguồn | Ví dụ nội dung | Cách sử dụng | Cần cẩn trọng |
| --- | --- | --- | --- |
| **Tài liệu kiến trúc** | Luồng API, queue, cache, ranh giới dịch vụ | Chọn cấp kiểm thử và điểm quan sát | Sơ đồ có thể không cập nhật theo code |
| **Thiết kế UI / prototype** | Trạng thái màn hình, thông báo, hành trình | Kiểm tra giao diện và tương tác | Mockup chưa chứng minh nhu cầu người dùng |
| **User guide / tài liệu vận hành** | Cách thao tác, kỳ vọng người dùng | Xác nhận luồng và phát hiện sai lệch tài liệu | Hướng dẫn cũ có thể ghi hành vi lỗi thời |
| **Chính sách bảo mật và phân quyền** | Vai trò, quyền trên tài nguyên | Sinh test quyền truy cập và audit | Cần biết phiên bản và phạm vi áp dụng |
| **Tiêu chuẩn/quy định** | Nghĩa vụ hay tiêu chí phải đáp ứng | Xác định kiểm tra tuân thủ phù hợp | Cần đối chiếu văn bản áp dụng và tư vấn chuyên môn khi cần |
| **Hợp đồng với đối tác** | Giao diện, deadline, trạng thái lỗi | Kiểm thử tích hợp, hợp đồng, SLA | Sandbox có thể khác môi trường thật |
| **Lịch sử defect và sự cố** | Failure từng xảy ra, nguyên nhân, khu vực rủi ro | Ưu tiên regression và kiểm thử khám phá | Sự cố cũ không mặc nhiên định nghĩa hành vi đúng hiện tại |
| **Log / dữ liệu vận hành** | Tần suất luồng, độ trễ, tỉ lệ lỗi | Chọn kịch bản đại diện và rủi ro | Log là **bằng chứng quan sát**, chưa chắc là nguồn expected |

**Điểm phân biệt:** tài liệu có thể đóng vai trò **nguồn quy tắc** hoặc chỉ là **nguồn bối cảnh/rủi ro**. Một hành vi đang tồn tại trong production không tự trở thành hành vi đúng chỉ vì “hệ thống vẫn chạy như vậy”.

### 6.2. Code có thể là căn cứ kiểm thử không?

Mã nguồn và thiết kế có thể dùng làm căn cứ để xây các kiểm tra ở mức **cấu trúc**, phát hiện nhánh không được kiểm tra hoặc giải thích vì sao một lỗi chỉ xuất hiện trong điều kiện nhất định.

Tuy nhiên, khi mục tiêu là kiểm tra **đúng với nghiệp vụ**, lấy chính mã đang kiểm tra làm nguồn expected độc lập có nguy cơ **lặp lại cùng sai sót**. Ví dụ, nếu tính expected bằng một hàm sử dụng cùng công thức sai với hàm sản phẩm, test sẽ Pass dù hai hàm đều sai.

Nên phân biệt:

- **Nguồn expected độc lập:** quy tắc nghiệp vụ đã được chốt, công thức kiểm chứng độc lập, hợp đồng API.
- **Nguồn tìm điều kiện kiểm thử:** mã, nhánh, mô hình, defect lịch sử, log.
- **Nguồn ghi kết quả:** response, dữ liệu thực tế, ảnh, trace, số liệu hiệu năng.

## 7. Bài toán xuyên suốt: xây bộ căn cứ cho chức năng đặt phòng

Để có thể thiết kế test case mà không suy đoán, ta tổng hợp một **bộ test basis minh họa**.

### 7.1. Các yêu cầu nghiệp vụ đã chốt

| ID | Căn cứ nghiệp vụ minh họa | Điểm dễ sai |
| --- | --- | --- |
| **BR-01** | Chỉ đặt phòng trong ngày từ 08:00–18:00 theo múi giờ Asia/Ho_Chi_Minh | Nhầm UTC hoặc dùng giờ địa phương của server |
| **BR-02** | Thời lượng đặt từ 30–120 phút, gồm các biên; khoảng thời gian phải có end sau start | Sai dấu so sánh và quy tắc độ dài |
| **BR-03** | Không có hai booking Confirmed **chồng lấn** cho cùng phòng khi phòng chỉ có một suất tại một thời điểm | Race condition, kiểm tra overlap sai |
| **BR-04** | Chủ sở hữu chỉ được hủy trước giờ bắt đầu **ít nhất 120 phút**; tại đúng mốc 120 phút vẫn được phép | Sai biên hoặc sai múi giờ |
| **BR-05** | Người dùng không được hủy booking của người khác | Thiếu kiểm tra quyền |
| **BR-06** | Retry cùng người dùng, cùng key và cùng payload không tạo booking bổ sung | Thiếu idempotency |
| **BR-07** | Phản hồi thất bại không được làm thay đổi booking hợp lệ ngoài ý muốn | Lỗi transaction và trạng thái |
| **BR-08** | Khách đặt phòng phải thấy trạng thái cuối rõ ràng sau khi API xử lý | UI và server không nhất quán |

### 7.2. Hợp đồng kỹ thuật đã chốt cho ví dụ

| Contract ID | Quy tắc |
| --- | --- |
| **API-01** | POST /v1/bookings nhận `roomId`, `startAt`, `endAt` dạng ngày giờ có offset; cần xác thực và header `Idempotency-Key` |
| **API-02** | Tạo lần đầu hợp lệ trả 201 và `bookingId`, `status=CONFIRMED` |
| **API-03** | Gửi lại cùng user/key/payload trả 200 với `bookingId` cũ, không tạo thêm dữ liệu |
| **API-04** | Khung đã bị chiếm trả 409/`SLOT_UNAVAILABLE`; key tái sử dụng với payload khác trả 409/`IDEMPOTENCY_KEY_REUSED` |
| **API-05** | Thời gian hoặc cấu trúc dữ liệu nghiệp vụ không hợp lệ trả 422/`INVALID_TIME_RANGE` |
| **API-06** | DELETE /v1/bookings/{id} chỉ cho chủ sở hữu hủy; từ chối sai quyền bằng 403; hủy trễ theo BR-04 bằng 409/`CANCELLATION_CUTOFF`; hủy thành công trả 200/`CANCELLED` |

### 7.3. Mô hình và tài liệu hỗ trợ

- **MODEL-STATE-01:** Draft → Confirmed → Cancelled; retry cùng key không tạo booking mới.
- **MODEL-TIME-01:** Khoảng nửa mở [startAt, endAt); hai khoảng chạm đầu/cuối không chồng lấn.
- **MODEL-DATA-01:** booking có roomId, ownerId, time range và status; điều kiện nhất quán dữ liệu cuối.
- **DOC-UI-01:** Thiết kế hiển thị trạng thái Confirmed, Failed và cách người dùng xem lại booking.
- **NFR-01:** Mục tiêu p95 API không quá 2 giây ở tải 50 người dùng ảo trong 10 phút trên môi trường tham chiếu, kèm tỷ lệ lỗi được báo cáo riêng.

Bộ quy tắc này được coi là **đã thống nhất trong bài tập**. Trong dự án thật, mỗi mục cần có phiên bản, trạng thái phê duyệt và chủ sở hữu. Chưa được chốt thì ghi “Open Question”, không gán expected tùy ý.

## 8. Từ test basis đến test condition

### 8.1. Tách quy tắc thành điều kiện có thể kiểm tra

Một yêu cầu có thể sinh nhiều test condition. Ví dụ BR-03:

> “Không có hai booking Confirmed chồng lấn cho cùng một phòng.”

Có thể tách thành:

1. Đặt khung trống bình thường.
2. Đặt lại đúng khung đã có booking Confirmed.
3. Đặt khoảng bị chồng lấn **một phần đầu**.
4. Đặt khoảng bị chồng lấn **một phần cuối**.
5. Đặt khoảng **bao trùm** lịch hiện tại.
6. Đặt khoảng **nằm trong** lịch hiện tại.
7. Đặt khoảng **chạm biên** mà không chồng lấn.
8. Gửi **hai yêu cầu gần đồng thời** cho cùng phòng và khoảng.
9. Gửi cùng request nhiều lần do timeout.
10. Đặt cùng thời gian nhưng **phòng khác**.

Các điều kiện này vừa giúp kiểm tra đúng đắn của phép so sánh thời gian vừa giúp phát hiện lỗi do trạng thái và đồng thời.

### 8.2. Bảng chuyển đổi căn cứ → điều kiện

| Nguồn | Test condition (mô tả khía cạnh) | Dữ liệu/điều kiện đại diện | Điểm quan sát |
| --- | --- | --- | --- |
| BR-01, BR-02 | Chấp nhận đúng biên giờ và thời lượng | 08:00–08:30; 17:30–18:00; 07:59–08:29 | Response và booking cuối |
| BR-03, MODEL-TIME-01 | Hai khoảng chạm nhau không xung đột | Booking A 09:00–10:00; B 10:00–11:00 | Cả hai Confirmed nếu đủ các điều kiện khác |
| BR-03, MODEL-DATA-01 | Không ghi trùng khi cạnh tranh | Hai tài khoản cùng đặt 09:00–10:00 | Tối đa một booking Confirmed |
| BR-04, MODEL-STATE-01 | Hủy đúng biên 120 phút | Bắt đầu 10:00; hủy lúc 08:00:00 và 08:00:01 | Cancelled hoặc giữ Confirmed theo biên |
| BR-05, API-06 | Hủy sai chủ sở hữu bị từ chối | Tài khoản B hủy lịch của A | 403, trạng thái cuối không đổi |
| BR-06, API-03 | Retry cùng key/payload là idempotent | Gửi cùng yêu cầu hai lần | Cùng bookingId, một bản ghi |
| API-04 | Trả đúng lỗi xung đột | Lịch Confirmed đang chiếm khung | 409 và mã lỗi có quy định |
| DOC-UI-01, BR-08 | Giao diện phản ánh đúng kết quả | API lỗi hoặc chờ | Không báo thành công giả |

**Lưu ý:** một test condition không nhất thiết chỉ có một test case. Để kiểm tra biên hủy, cần ít nhất các ca **ngay trước, đúng tại và ngay sau** mốc 120 phút.

## 9. Từ điều kiện đến test case và test oracle

### 9.1. Test case đủ để người khác tái hiện

**TC-BOOK-OVERLAP-01 — Hai khoảng chạm biên không được coi là trùng**

- **Test basis:** BR-03, MODEL-TIME-01, API-02.
- **Mục tiêu:** xác minh cách xử lý khoảng nửa mở [start, end).
- **Preconditions:** phòng ROOM-A chưa có lịch khác; tài khoản đủ quyền; môi trường và build được ghi nhận.
- **Dữ liệu:** lịch A 09:00–10:00, lịch B 10:00–11:00 cùng ngày theo offset +07:00; hai idempotency key khác nhau.
- **Các bước:** (1) Tạo lịch A; (2) xác nhận A được lưu; (3) gửi yêu cầu tạo B; (4) truy vấn dữ liệu cuối.
- **Expected:** hai booking hợp lệ cùng phòng nhưng **không chồng lấn** được Confirmed; response tạo B là 201 nếu mọi điều kiện khác đúng.
- **Actual:** chưa có khi thiết kế.
- **Evidence:** request/response, ID booking, timestamp, truy vấn trạng thái cuối, phiên bản build.
- **Status ban đầu:** Not Run.

Tại sao expected là hai booking? Vì **MODEL-TIME-01** quy định khoảng nửa mở. Nếu mô hình thời gian chưa được phê duyệt, kết quả “chạm biên có hợp lệ không” phải được hỏi rõ trước khi chốt oracle.

### 9.2. Test case về phân quyền

**TC-BOOK-AUTH-01 — Không cho người khác hủy lịch**

| Trường | Giá trị |
| --- | --- |
| Basis | BR-05, API-06, MODEL-STATE-01 |
| Preconditions | A sở hữu booking `B123` ở trạng thái Confirmed; B là tài khoản khác, không có quyền quản lý lịch của A |
| Input | DELETE /v1/bookings/B123 với token của B |
| Expected response | HTTP 403 theo hợp đồng ví dụ |
| Expected side effect | Booking B123 **vẫn Confirmed**; owner và thời gian không đổi |
| Evidence | HTTP response, request ID, truy vấn trạng thái cuối của B123, thông tin quyền thử nghiệm được ẩn danh |
| Postcondition | Thu hồi dữ liệu thử nghiệm theo quy trình |
| Status | Not Run trước khi thực thi |

Nếu chỉ kiểm tra response 403 mà không kiểm tra trạng thái dữ liệu, một defect cập nhật DB trước khi từ chối vẫn có thể bị bỏ sót.

### 9.3. Test case về biên thời gian

**TC-BOOK-CANCEL-BOUNDARY-01 — Hủy đúng mốc 120 phút được phép**

- **Basis:** BR-04, MODEL-STATE-01, API-06.
- **Giả định dữ liệu:** booking Confirmed của A bắt đầu 10:00 ngày thử, theo giờ Việt Nam; đồng hồ test có thể được điều khiển ở mức được phép.
- **Precondition:** tài khoản A là owner, booking chưa hủy.
- **Bước:** đặt thời điểm thực thi logic hủy tại **08:00:00**, gửi DELETE /v1/bookings/{id}, đọc response và booking cuối.
- **Expected:** 200/`CANCELLED`; booking chuyển sang Cancelled.
- **Ca bổ sung:** với booking độc lập bắt đầu 10:00, gửi hủy ở **08:00:01** → 409/`CANCELLATION_CUTOFF`, trạng thái vẫn Confirmed.
- **Bằng chứng:** đồng hồ tham chiếu, offset, request ID, response, trạng thái cuối và build.

Đây là ví dụ cho việc kết hợp **yêu cầu nghiệp vụ + mô hình trạng thái + hợp đồng kỹ thuật** để có oracle nhiều lớp.

## 10. Test basis có thể mơ hồ hoặc mâu thuẫn: xử lý thế nào?

### 10.1. Những mâu thuẫn thường gặp

| Tình huống | Hệ quả nếu tự đoán | Cách xử lý |
| --- | --- | --- |
| User story nói hủy trước 1 giờ, API design nói 2 giờ | Test có thể kết luận sai vì expected không thống nhất | Mở câu hỏi, xác định owner, chốt thay đổi và phiên bản |
| UI mockup hiển thị “Đã hủy” trước khi server xác nhận | Trải nghiệm sai trạng thái, test theo mockup mâu thuẫn nghiệp vụ | Review UI/flow và quy tắc cuối có thẩm quyền |
| OpenAPI dùng 409, ví dụ response cũ dùng 422 | Client và server có thể tích hợp sai | Xác định hợp đồng áp dụng cho phiên bản đang kiểm tra |
| Model cho hủy từ Confirmed, đặc tả mới cho phép hoàn tác hủy | State model thiếu chuyển trạng thái | Cập nhật model, test condition và acceptance criteria |
| BR-03 nói “không trùng”, nhưng không định nghĩa chạm biên | Dễ viết assertion sai | Chốt quy ước [start, end) hay cách biểu diễn khác |
| NFR ghi “phản hồi nhanh” | Không thể kết luận p95 Pass/Fail | Định lượng tải, percentile, môi trường và cách đo |

### 10.2. Quy trình xử lý một điểm chưa rõ

1. **Ghi nguyên văn vấn đề**: trích dẫn ID, phiên bản và hai nội dung đang khác nhau.
2. **Mô tả tác động đến test**: ca nào chưa có expected, khách hàng có thể chịu ảnh hưởng gì.
3. **Đề xuất phương án với ví dụ cụ thể**: tại đúng mốc 120 phút, hệ thống cho hay từ chối?
4. **Gửi người có thẩm quyền**: product owner, người quản lý API, kiến trúc sư hoặc đầu mối quy định.
5. **Lưu quyết định có dấu vết**: ai chốt, ngày, ID thay đổi, phiên bản hiệu lực.
6. **Cập nhật các artifact liên quan**: yêu cầu, contract, model, test case và test data.
7. **Chạy lại hoặc thiết kế bổ sung** các ca chịu tác động bởi quyết định.

**Không áp đặt mặc định** rằng “API luôn thắng user story” hay “tài liệu mới nhất luôn đúng”. Nguồn có thẩm quyền phụ thuộc quy trình quản trị yêu cầu và phạm vi từng loại quyết định. Tài liệu mới nhất có thể vẫn chỉ là bản nháp.

### 10.3. Khi nào dùng giả định tạm?

Để tiến hành thiết kế trước khi có quyết định, có thể ghi:

> **ASSUMPTION-A01 (chưa phê duyệt):** khoảng đặt phòng dùng [start, end); TC-BOOK-OVERLAP-01 đang ở trạng thái *draft/pending clarification*. Chưa dùng để kết luận sản phẩm Fail hoặc Pass theo yêu cầu nghiệp vụ.

Một giả định tạm giúp nhóm chuẩn bị công việc, nhưng phải **đánh dấu rõ trạng thái** và không chuyển thành oracle chính thức chỉ vì đã viết test.

## 11. Độ tin cậy và phiên bản của căn cứ kiểm thử

### 11.1. Checklist đánh giá nguồn trước khi dùng

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Thẩm quyền** | Ai sở hữu và phê duyệt nội dung? Nó có thuộc quyền quyết định của họ? |
| **Trạng thái** | Draft, reviewed, approved hay obsolete? |
| **Phiên bản / hiệu lực** | Áp dụng cho release/build/API version nào và từ khi nào? |
| **Tính đầy đủ** | Có điều kiện trước, ngoại lệ, dữ liệu, ngưỡng, quyền không? |
| **Nhất quán** | Có mâu thuẫn với các nguồn bắt buộc khác? |
| **Khả năng kiểm tra** | Có thể xác định Pass/Fail và điểm quan sát không? |
| **Khả năng truy vết** | Có ID hoặc đường dẫn nguồn ổn định, lịch sử quyết định không? |
| **Rủi ro** | Nếu quy tắc hiểu sai, hậu quả lớn đến đâu? |

Nguồn chưa hoàn chỉnh không có nghĩa mọi việc phải dừng. Có thể tiếp tục các test có oracle rõ và tách riêng những test cần làm rõ.

### 11.2. “Đúng tài liệu nhưng sai phiên bản” vẫn là sai

Giả sử API v1 trả 201 khi tạo lịch và 200 cho retry; phiên bản v2 thay cách biểu diễn response. Một test v1 có thể Fail với v2 dù sản phẩm đã hoạt động đúng theo hợp đồng v2. Hoặc ngược lại, test v2 Pass nhưng build phát hành vẫn dùng v1.

Vì vậy test result cần gắn với:

- **Requirement baseline**: phiên bản yêu cầu, acceptance criteria.
- **API contract version**: OpenAPI, schema, các quyết định tương thích.
- **Model version**: mô hình trạng thái/dữ liệu có hiệu lực.
- **Test version**: test case/script và test data tương ứng.
- **Build/environment**: phiên bản ứng dụng, cấu hình, dependencies tại thời điểm chạy.

Trường hợp thay đổi căn cứ giữa sprint, cần đánh giá **test impact**: yêu cầu nào đổi, test case nào cần sửa, các kết quả cũ còn giá trị ở phạm vi nào.

## 12. Truy vết hai chiều: từ yêu cầu tới test và từ lỗi về nguồn

### 12.1. Ma trận truy vết minh họa

| Basis / yêu cầu | Test condition | Test ID | Cấp độ gợi ý | Trạng thái ban đầu |
| --- | --- | --- | --- | --- |
| BR-01, BR-02, API-05 | Giờ ngoài khung/độ dài không hợp lệ | TC-TIME-INVALID-01 | API | Not Run |
| BR-03, MODEL-TIME-01 | Khoảng chạm biên không chồng lấn | TC-BOOK-OVERLAP-01 | API + integration | Not Run |
| BR-03, MODEL-DATA-01 | Hai request cạnh tranh một chỗ | TC-BOOK-CONCURRENT-01 | Integration | Not Run |
| BR-04, API-06 | Hủy đúng mốc 120 phút | TC-BOOK-CANCEL-BOUNDARY-01 | API | Not Run |
| BR-05, API-06 | Người khác không được hủy | TC-BOOK-AUTH-01 | API + security | Not Run |
| BR-06, API-03 | Retry cùng key/payload | TC-BOOK-IDEMPOTENT-01 | API + integration | Not Run |
| BR-07, API-04 | Thất bại không làm thay đổi dữ liệu | TC-BOOK-CONFLICT-01 | Integration | Not Run |
| BR-08, DOC-UI-01 | UI không báo thành công khi API lỗi | TC-UI-STATE-01 | System | Not Run |
| NFR-01 | p95 theo tải đã chốt | TC-PERF-01 | Performance | Not Run |

Đây là **ma trận thiết kế**, không phải kết quả đã thực thi. “Có liên kết test case” không có nghĩa “đã kiểm tra đạt”.

### 12.2. Vì sao phải truy vết hai chiều?

**Chiều từ basis đến test:** nếu BR-04 thay thời hạn hủy từ 120 phút thành 90 phút, ta biết cần cập nhật test boundary, dữ liệu và expected liên quan.

**Chiều từ test/defect về basis:** khi TC-BOOK-AUTH-01 Fail, ta truy được BR-05 và API-06 để xác nhận expected, mô tả tác động và giúp triage.

Truy vết nên thể hiện tối thiểu:

~~~text
BR-04 (yêu cầu hủy) ─┐
MODEL-STATE-01 ──────┼──> TC-BOOK-CANCEL-BOUNDARY-01
API-06 (response) ───┘               │
                                     ├──> Run 2027-03-01 / build X / Pass, Fail...
                                     └──> BUG-... (nếu có, kèm bằng chứng)
~~~

Dấu thời gian và build ở trên chỉ là ví dụ cấu trúc ghi vết. Không cần công cụ quá phức tạp nếu nhóm nhỏ, nhưng **ID và phiên bản phải đủ rõ** để tránh gắn lỗi vào một yêu cầu đã lỗi thời.

### 12.3. Requirement coverage không đồng nghĩa quality coverage

Có thể tính **tỷ lệ yêu cầu có ít nhất một test case liên kết**, nhưng con số này không nói lên:

- Test case đã chạy hay chưa.
- Oracle có đúng không.
- Giá trị biên và tổ hợp rủi ro đã được xét đủ chưa.
- Kết quả từ build mới nhất hay build cũ.
- Các yêu cầu đã phản ánh đúng nhu cầu sử dụng hay chưa.

Hãy bổ sung chiều **rủi ro × trạng thái thực thi × điểm chưa kiểm tra** thay vì chỉ tô xanh mọi hàng có một test ID.

## 13. Áp dụng test basis trong các cấp độ và loại kiểm thử

### 13.1. Căn cứ thường thay đổi theo cấp độ

| Cấp độ/hoạt động | Căn cứ thường dùng | Đối tượng | Ví dụ |
| --- | --- | --- | --- |
| **Review tĩnh** | Yêu cầu, design, API contract | Tài liệu/mã/thiết kế | Phát hiện mô hình chưa nêu hủy sai quyền |
| **Unit/component** | Thiết kế thuật toán, hàm, quy tắc số | Hàm/đơn vị logic | Kiểm tra điều kiện overlap của hai khoảng |
| **Integration** | API/schema, luồng kiến trúc, data model | Liên kết API–service–DB | Hai request đồng thời chỉ tạo một Confirmed |
| **System** | Use case, yêu cầu chức năng/phi chức năng | Toàn bộ hệ thống | UI đặt phòng và phản ánh trạng thái đúng |
| **Acceptance/validation** | Mục tiêu nghiệp vụ, nhu cầu người dùng, acceptance criteria | Hệ thống trong bối cảnh sử dụng | Nhân viên đặt được phòng và biết lịch đã xác nhận |
| **Security** | Mô hình quyền, chính sách, threat model | Tài nguyên và ranh giới tin cậy | Người B không thể hủy lịch của A |
| **Performance** | NFR, tải thực tế, kiến trúc | Hành vi ở tải | p95 và tỷ lệ lỗi theo tải tham chiếu |

Không có sự ánh xạ cứng “mỗi loại căn cứ chỉ dùng được tại một cấp”. Một yêu cầu BR-03 có thể dẫn tới unit test về overlap, integration test đồng thời và system test từ UI.

### 13.2. Thủ công và tự động dựa trên cùng căn cứ

- **Tự động hóa:** phù hợp với quy tắc rõ, expected tính được, dữ liệu khởi tạo ổn định, cần lặp lại theo mỗi build.
- **Kiểm thử thủ công có cấu trúc:** hữu ích cho luồng có tương tác người dùng, đánh giá thông báo và kịch bản cần điều chỉnh quan sát.
- **Kiểm thử khám phá:** dùng test basis và rủi ro làm định hướng, đồng thời tìm tình huống chưa được mô tả trong căn cứ.
- **Review/đánh giá tĩnh:** có thể phát hiện thiếu hoặc mâu thuẫn căn cứ trước khi chạy code.

Một script có thể Pass nhiều lần theo **hợp đồng sai** nếu cả service và test sao chép cùng giả định sai. Cần kết hợp verification với validation để kiểm tra cả **tính đúng theo căn cứ** và **tính phù hợp của căn cứ với nhu cầu**.

## 14. Từ test basis đến bằng chứng đáng tin cậy

### 14.1. Hai test có cùng steps nhưng khác căn cứ sẽ có kết luận khác

Giả sử UI cho phép người dùng B hủy lịch của A. Nếu hệ thống là ứng dụng quản lý phòng họp mà chỉ owner được phép hủy, đây có thể là **failure phân quyền** theo BR-05.

Nhưng nếu sản phẩm khác cho phép điều phối viên được ủy quyền hủy lịch thay người đặt, expected sẽ phụ thuộc vai trò và quyền cụ thể. Test không thể kết luận đúng/sai chỉ dựa vào hành động **“B hủy lịch A”** mà thiếu **căn cứ phân quyền và precondition tài khoản**.

### 14.2. Thông tin thực thi cần lưu

| Nhóm thông tin | Dùng để làm gì? |
| --- | --- |
| Basis ID / version | Biết expected dựa trên nguồn nào |
| Test ID / script revision | Biết ca đã chạy khác ca đang đọc hiện nay hay không |
| Build / config / environment | Liên kết kết quả với bản phần mềm và điều kiện thực thi |
| Test data / initial state | Tái hiện điều kiện kích hoạt |
| Steps / timestamp / timezone | Tái lập chuỗi thao tác và ranh giới thời gian |
| Expected / actual / status | Giải thích Pass, Fail, Blocked hay Not Run |
| Request ID / log / API / DB state | Chứng minh hành vi ở điểm quan sát phù hợp |
| Defect ID / decision | Theo dõi xử lý, sửa lỗi và rủi ro còn lại |

Bằng chứng minh họa có thể là response hoặc ảnh chụp màn hình, nhưng **không được đưa token, mật khẩu hoặc thông tin cá nhân thật vào tài liệu chia sẻ**. Trong môi trường có dữ liệu nhạy cảm, cần dùng dữ liệu giả lập và quy trình bảo vệ của tổ chức.

### 14.3. Biên bản thực thi minh họa

| Trường | Ví dụ |
| --- | --- |
| Test | TC-BOOK-AUTH-01 |
| Basis | BR-05 v1, API-06 v1 |
| Build | booking-demo-X (giả định) |
| Preconditions | B123 Confirmed, owner A; tài khoản B không có quyền hủy |
| Expected | HTTP 403; B123 vẫn Confirmed |
| Actual (giả lập) | HTTP 403; B123 vẫn Confirmed |
| Result minh họa | Pass |
| Evidence | Request ID, response, trạng thái sau thao tác, môi trường/timestamp |
| Limitation | Chưa thử token hết hạn hoặc quyền điều phối viên |

**Actual ở trên chỉ là dữ liệu giả lập để học cách ghi nhận**, không phải kết quả chạy ứng dụng thật. Chỉ đánh dấu Pass cho hệ thống thực sau khi có phép chạy và bằng chứng tương ứng.

## 15. Chọn thứ tự kiểm thử theo rủi ro từ căn cứ

### 15.1. Không phải tất cả test condition có giá trị ngang nhau

Căn cứ mô tả **điều gì cần đúng**, còn mức rủi ro giúp xác định **điều gì nên kiểm tra trước** trong nguồn lực hữu hạn.

| Rủi ro sản phẩm | Nguồn căn cứ | Tác động nếu sai | Ưu tiên minh họa |
| --- | --- | --- | --- |
| Hai người được xác nhận cùng phòng/giờ | BR-03, MODEL-DATA-01 | Gián đoạn cuộc họp, dữ liệu đặt chỗ không nhất quán | Cao: concurrent/integration |
| Người lạ hủy lịch của người khác | BR-05, API-06 | Mất quyền kiểm soát tài nguyên, phá hoại lịch | Cao: authorization/API |
| Hủy sai gần ngưỡng 120 phút | BR-04, MODEL-STATE-01 | Người dùng không thể hủy đúng chính sách | Trung bình/cao tùy quy định |
| Thông báo UI sai sau API lỗi | BR-08, DOC-UI-01 | Người dùng tin rằng đã có lịch | Cao nếu gây bỏ lỡ cuộc họp |
| Phản hồi chậm khi tải lớn | NFR-01 | Khó sử dụng, request lặp và quá tải | Theo lượng dùng/tác động thực tế |

**Không có một điểm số chung** cho mọi dự án; cần đối chiếu mức phơi nhiễm, tác động, tần suất thay đổi, khả năng phát hiện và phục hồi. Nếu căn cứ còn thiếu, khoảng trống đó cũng là một rủi ro cần ghi lại.

### 15.2. Xem khoảng trống của căn cứ như một đầu vào kiểm soát rủi ro

Ví dụ chưa có quy tắc về **hủy lịch sau khi phòng đã được sử dụng**. Tester nên:

1. Ghi **GAP-01: chưa xác định điều kiện hủy sau thời điểm bắt đầu**.
2. Liên kết các ca bị ảnh hưởng; đánh dấu chờ làm rõ.
3. Đề nghị chủ sản phẩm quyết định.
4. Sau khi chốt, cập nhật contract/model/test.
5. Không lặng lẽ coi hành vi hiện tại là chuẩn.

Khoảng trống của test basis có thể gây ra defect trong thiết kế/triển khai, vì vậy phát hiện và giải quyết sớm có giá trị ngang với việc tìm bug sau khi có code.

## 16. Lỗi tư duy thường gặp

| Nhận định chưa đúng | Vì sao dễ gây sai lệch | Cách làm tốt hơn |
| --- | --- | --- |
| “Mọi thứ viết trong tài liệu đều đúng.” | Có bản nháp, bản lỗi thời, mâu thuẫn giữa các nguồn | Kiểm tra owner, phiên bản, trạng thái và quyền quyết định |
| “Test basis và test object là một.” | Một bên là nguồn expected, một bên là phần đang kiểm tra | Ghi rõ đối tượng và căn cứ trong test case |
| “Chỉ cần có user story là đủ để test.” | Story có thể thiếu lỗi, biên, trạng thái hoặc NFR | Phân tích acceptance, contract, model và rủi ro |
| “API trả 200/201 thì tính năng đúng.” | Response có thể đúng nhưng dữ liệu cuối sai | Kiểm tra side effect và trạng thái có thẩm quyền |
| “OpenAPI schema bao phủ mọi nghiệp vụ.” | Schema chủ yếu mô tả giao diện và định dạng | Kết hợp quy tắc nghiệp vụ, mô hình và dữ liệu |
| “Mô hình vẽ ra là chân lý.” | Model có thể chưa được duyệt hoặc khác triển khai và yêu cầu | Review, xác nhận và versioning model |
| “Code hiện tại là expected tốt nhất.” | Copy cùng defect vào test có thể cho Pass giả | Dùng nguồn nghiệp vụ độc lập cho các claim nghiệp vụ |
| “Tài liệu mới nhất luôn được ưu tiên.” | Bản mới nhất có thể chưa được phê duyệt | Theo quyết định/baseline áp dụng, không đoán |
| “Mỗi yêu cầu có một test là đủ.” | Một yêu cầu có nhiều điều kiện biên, trạng thái, môi trường | Truy vết tới điều kiện và rủi ro, không chỉ số lượng |
| “Có test ID nghĩa là đã được kiểm tra.” | Test có thể Not Run hoặc Blocked | Theo dõi kết quả theo build, version và trạng thái |
| “Không có yêu cầu thì không thể làm gì.” | Vẫn có thể phân tích, review, hỏi và khám phá rủi ro | Chia rõ giả định với expected đã được xác nhận |

## 17. Bài thực hành: xây test basis cho chức năng hủy đặt phòng

### 17.1. Đề bài

Bạn nhận bốn nguồn thông tin **giả định**:

- **User story US-07:** “Là người đặt phòng, tôi muốn hủy lịch trước khi buổi họp bắt đầu để người khác có thể sử dụng phòng.”
- **Acceptance criteria AC-07:** “Chỉ chủ sở hữu được hủy; được hủy khi còn ít nhất 120 phút trước giờ bắt đầu.”
- **API contract v1:** `DELETE /v1/bookings/{id}`; thành công trả 200 và status Cancelled; sai quyền trả 403; quá ngưỡng hủy trả 409.
- **UI mockup draft:** Nút Hủy vẫn hiển thị sau khi buổi họp đã bắt đầu, không có thông điệp giải thích hạn chót.

Giả sử tài khoản A sở hữu booking ROOM-A từ 10:00–11:00 ngày 05/03/2027 theo giờ Việt Nam. Tài khoản B không có quyền quản lý booking của A.

**Yêu cầu thực hành:**

1. Xác định **test object** và **test basis** riêng biệt, nêu ID/phiên bản căn cứ.
2. Chỉ ra ít nhất **hai chỗ mơ hồ hoặc cần giải quyết** giữa các nguồn.
3. Viết **bốn test condition**: đúng biên, sau biên, sai quyền, trạng thái sau hủy.
4. Thiết kế **hai test case** có ID, precondition, input, steps, expected, evidence và cleanup.
5. Viết một trường hợp **không thể chốt oracle** vì cần thêm quyết định.
6. Dựng ma trận nhỏ liên kết AC-07/API v1 tới test case.
7. Giả sử API trả 200 nhưng booking vẫn Confirmed; giải thích vì sao đây có thể là Fail dù status code đúng.
8. Nếu API contract v2 đổi mã từ 409 sang 422, mô tả cách đánh giá ảnh hưởng đến test và các client.
9. Nêu những rủi ro còn chưa được kiểm tra khi hai test case đều Pass.

### 17.2. Ví dụ test case để đối chiếu

**TC-CANCEL-EXACT-120 — Chủ sở hữu hủy đúng mốc 120 phút**

| Trường | Nội dung |
| --- | --- |
| **Test object** | API hủy booking cùng nguồn dữ liệu trạng thái cuối |
| **Test basis** | AC-07, API contract v1, quy tắc thời gian đã xác nhận |
| **Precondition** | Booking Confirmed, owner A, startAt = 2027-03-05T10:00:00+07:00 |
| **Dữ liệu** | Gửi DELETE với tài khoản A khi đồng hồ tham chiếu = 2027-03-05T08:00:00+07:00 |
| **Steps** | Seed booking → kiểm tra owner/state → thực thi yêu cầu hủy → đọc response → đọc lại booking |
| **Expected** | HTTP 200; trạng thái chuyển thành Cancelled |
| **Actual** | Để trống cho đến khi test thật |
| **Evidence** | Build, clock, request ID, response, trạng thái DB/API sau khi hủy |
| **Cleanup** | Xóa hoặc đánh dấu booking thử nghiệm theo quy trình được phép |
| **Status ban đầu** | Not Run |

**TC-CANCEL-NONOWNER — B không được hủy lịch của A**

- **Basis:** AC-07 và API contract v1.
- **Precondition:** booking của A còn Confirmed; tài khoản B không có quyền liên quan.
- **Steps:** đăng nhập B → gọi DELETE cho booking của A → truy vấn trạng thái bằng tài khoản có quyền kiểm tra.
- **Expected:** HTTP 403 và booking vẫn Confirmed.
- **Evidence:** request ID, role thử nghiệm, response, trạng thái cuối được ẩn danh.
- **Giới hạn:** ca này chưa kiểm tra điều phối viên có quyền ủy thác hoặc xử lý token hết hạn; nếu có các vai trò đó, cần căn cứ riêng.

### 17.3. Gợi ý xử lý thông tin mâu thuẫn

- **US-07** “hủy trước buổi họp” rộng hơn quy tắc **AC-07** “trước ít nhất 120 phút”. Nếu cả hai đã được xác nhận, acceptance criteria là điều kiện cụ thể hóa. Tuy nhiên cần xem người có quyền chốt đã phê duyệt quy tắc 120 phút chưa.
- **UI mockup draft** hiển thị nút Hủy sau giờ bắt đầu có thể gây kỳ vọng sai. Cần hỏi: nút có bị vô hiệu hóa, có thông báo giải thích hay cần ẩn? Chưa thể tự xem draft là yêu cầu cuối.
- **Ngày giờ cụ thể** phải có offset/múi giờ và đồng hồ kiểm soát được.
- **Sai quyền** cần kiểm tra cả HTTP response **và việc dữ liệu không bị sửa**.
- **Contract v2 đổi response** sẽ ảnh hưởng assertion, tài liệu client, compatibility test và kết quả kiểm tra cũ.

### 17.4. Tiêu chí tự đánh giá

Một bài làm đạt yêu cầu nếu:

- Ghi rõ mỗi expected bắt nguồn từ **nguồn nào, phiên bản nào**.
- Phân biệt căn cứ **đã duyệt** với **nháp/giả định/cần xác nhận**.
- Có test cho tình huống **hợp lệ, không hợp lệ, biên và trạng thái**.
- Có điểm quan sát thích hợp, không chỉ kiểm tra mã HTTP.
- Có truy vết và mô tả khoảng trống sau kiểm thử.
- Người khác có thể tái hiện mà không phải đoán thời gian, dữ liệu hay quyền.

## 18. Quy trình ngắn để áp dụng trong công việc

Khi được giao kiểm thử tính năng mới, hãy làm theo trình tự:

1. **Xác định test object:** phiên bản nào, thành phần nào, phạm vi nào.
2. **Thu thập test basis:** yêu cầu, contract, model, UI và tài liệu liên quan.
3. **Kiểm tra thẩm quyền và phiên bản:** phân biệt baseline được duyệt với bản nháp.
4. **Đánh dấu khoảng trống:** mơ hồ, mâu thuẫn, thiếu ràng buộc, thiếu oracle.
5. **Xác định test condition theo rủi ro:** trạng thái, biên, lỗi, đồng thời, quyền.
6. **Viết test case có truy vết:** dữ liệu, precondition, steps, expected, môi trường và điểm quan sát.
7. **Chạy và lưu bằng chứng:** actual, Pass/Fail/Blocked, build, log, request ID.
8. **Duy trì thay đổi:** khi requirement/contract/model đổi, phân tích tác động và cập nhật test.
9. **Báo cáo giới hạn:** rủi ro nào đã có bằng chứng, rủi ro nào chưa được kiểm tra.

Căn cứ kiểm thử tốt giúp tester biết **“đúng theo điều gì”**, giúp developer hiểu **“vì sao actual bị coi là sai”** và giúp người phụ trách sản phẩm biết **“điều gì đã được xác minh”**. Hãy luôn nối ba điểm: **nguồn yêu cầu đáng tin cậy → phép kiểm tra có oracle rõ → bằng chứng có thể truy vết**. Đó là nền tảng để kiểm thử mang lại giá trị thay vì chỉ tạo ra một danh sách kết quả Pass.
