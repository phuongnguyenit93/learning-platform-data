# Tiền điều kiện và trạng thái ban đầu cần thiết

## 1. Vì sao một test case cần mô tả trạng thái trước khi thực hiện?

Một ứng dụng đặt lịch sửa xe cho phép khách chọn khung giờ, gửi yêu cầu và chờ cửa hàng xác nhận. Tester viết test case: “Khi khách hủy lịch, hệ thống chuyển lịch sang CANCELLED và giải phóng chỗ.” Test chạy trên môi trường của một tester thì PASS, nhưng khi chạy lại trên CI thì FAIL. Một lần khác, test tưởng như PASS nhưng thực tế lịch đã bị hủy từ trước nên thao tác hủy lần nữa không kiểm tra được hành vi cần xác minh.

Nguyên nhân là test case không mô tả rõ **trạng thái ban đầu** và các điều kiện cần có trước khi thực hiện. Test có thể phụ thuộc vào:

- Lịch đang ở trạng thái nào?
- Lịch có thuộc về khách đang đăng nhập không?
- Khung giờ còn chỗ hay đã đầy?
- Người dùng có quyền hủy không?
- Thời gian hiện tại còn nằm trong thời hạn cho phép hủy không?
- Dữ liệu có được tạo mới cho lần chạy này hay dùng lại từ test trước?

Nếu những điều kiện này không rõ, cùng một test case có thể chạy trên những trạng thái khác nhau và cho kết quả khác nhau. Khi đó, kết quả PASS/FAIL không còn đáng tin cậy hoặc khó tái hiện.

**Tiền điều kiện (preconditions)** mô tả những điều phải đúng trước khi bắt đầu test case. **Trạng thái ban đầu (initial state)** mô tả trạng thái cụ thể của hệ thống, dữ liệu và các đối tượng liên quan tại thời điểm bắt đầu. Hai khái niệm liên quan chặt chẽ nhưng không hoàn toàn giống nhau: tiền điều kiện nêu điều kiện cần thỏa mãn; trạng thái ban đầu cụ thể hóa điều kiện đó thành trạng thái có thể kiểm tra.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học biết thiết kế test case, chuẩn bị dữ liệu và môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Ca kiểm thử và bộ kiểm**, tập trung vào cách mô tả, thiết lập và xác minh tiền điều kiện/trạng thái ban đầu để test có thể thực thi lặp lại và đưa ra bằng chứng đáng tin cậy.

Sau bài học, bạn có thể:

- Phân biệt tiền điều kiện, trạng thái ban đầu, dữ liệu test, môi trường và bước thực hiện.
- Xác định những điều kiện cần có trước khi chạy một test case.
- Mô tả trạng thái ban đầu bằng dữ liệu, trạng thái nghiệp vụ, vai trò, quyền, thời gian và phụ thuộc cần thiết.
- Thiết lập dữ liệu và trạng thái bằng UI, API, fixture hoặc công cụ phù hợp.
- Xác minh setup thành công trước khi thực hiện hành động cần kiểm thử.
- Làm cho test độc lập, cô lập, lặp lại được và có cleanup an toàn.
- Thiết kế test cho các trạng thái hợp lệ, không hợp lệ, biên và chuyển trạng thái.
- Phân tích failure do sản phẩm, setup, dữ liệu hoặc môi trường.

## 2. Phân biệt các khái niệm

Trong test case, những phần sau thường được viết gần nhau nhưng trả lời các câu hỏi khác nhau:

| Thành phần | Câu hỏi | Ví dụ test hủy lịch |
| --- | --- | --- |
| **Precondition (tiền điều kiện)** | Điều gì phải đúng trước khi test bắt đầu? | Khách đã đăng nhập bằng tài khoản sở hữu lịch; lịch được phép hủy |
| **Initial state (trạng thái ban đầu)** | Đối tượng và hệ thống đang ở trạng thái cụ thể nào? | Lịch BK-101 đang CONFIRMED; slot có một lượt đặt; thời gian còn trước hạn hủy |
| **Test data (dữ liệu kiểm thử)** | Giá trị cụ thể nào được dùng? | Customer C-101, booking BK-101, slot S-09, thời điểm 08:00 UTC |
| **Test environment (môi trường test)** | Test chạy trong điều kiện hạ tầng/cấu hình nào? | Build 2.4, staging, PostgreSQL test, feature flag booking-v2 bật |
| **Test steps (các bước thực hiện)** | Người/test runner làm gì? | Gửi yêu cầu DELETE /bookings/BK-101 |
| **Expected result (kết quả mong đợi)** | Sau hành động, điều gì phải xảy ra? | Lịch chuyển CANCELLED; chỗ được giải phóng đúng một lần |
| **Postcondition (hậu điều kiện)** | Sau test, trạng thái cần được bảo đảm hoặc khôi phục là gì? | Lịch bị hủy; dữ liệu test được dọn hoặc reset theo quy tắc |

### 2.1. Tiền điều kiện không phải là bước thực hiện

Ví dụ:

- Tiền điều kiện: người dùng đã đăng nhập bằng tài khoản C-101.
- Bước thực hiện: nhấn nút “Hủy lịch”.

Nếu đưa hành động đăng nhập vào tiền điều kiện nhưng không nói rõ ai thực hiện và cách chuẩn bị session, người chạy test có thể không biết trạng thái đăng nhập được tạo như thế nào. Có thể mô tả login trong setup procedure hoặc một test case tiền nhiệm, nhưng phải chỉ ra cách bảo đảm session hợp lệ.

### 2.2. Trạng thái ban đầu không phải kết quả mong đợi

Với test chuyển trạng thái:

~~~text
Initial state: booking.status = CONFIRMED
Action: khách gửi yêu cầu hủy
Expected state: booking.status = CANCELLED
~~~

Nếu trạng thái ban đầu đã là CANCELLED, test không chứng minh được hệ thống chuyển từ CONFIRMED sang CANCELLED. Test có thể đang kiểm tra hành vi hủy lặp (idempotency) nhưng đó là một mục tiêu khác và cần được mô tả rõ.

### 2.3. Dữ liệu test không chỉ là input của request

Dữ liệu test bao gồm mọi giá trị ảnh hưởng kết quả, kể cả:

- Bản ghi trong database và trạng thái liên quan.
- Vai trò, quyền, token hoặc session.
- Cấu hình, feature flag và chính sách đang áp dụng.
- Thời gian, timezone, đồng hồ và ngày hiệu lực.
- Trạng thái của dependency, queue, cache hoặc dịch vụ ngoài.
- Dữ liệu đã được tạo bởi test case khác nếu có quan hệ phụ thuộc.

Một request có body đúng nhưng database đã ở trạng thái khác thì test vẫn có thể cho kết quả sai.

## 3. Cấu trúc một tiền điều kiện tốt

Tiền điều kiện cần cụ thể, có thể xác minh và đủ để hiểu vì sao test có thể bắt đầu. Tránh viết những câu chung chung như “dữ liệu hợp lệ”, “đã chuẩn bị hệ thống” hoặc “người dùng tồn tại”.

### 3.1. Các nhóm tiền điều kiện thường gặp

| Nhóm | Điều cần mô tả | Ví dụ |
| --- | --- | --- |
| **Trạng thái tài khoản** | Tài khoản tồn tại, hoạt động, đã xác minh hay bị khóa | Customer C-101 đã kích hoạt và chưa bị khóa |
| **Vai trò và quyền** | Danh tính, vai trò, phạm vi truy cập | Session thuộc khách sở hữu booking BK-101 |
| **Trạng thái nghiệp vụ** | Trạng thái đơn, thanh toán, lịch, hồ sơ | Booking đang CONFIRMED |
| **Dữ liệu liên quan** | Bản ghi, quan hệ, số lượng, tổng tiền | Slot S-09 có một booking CONFIRMED |
| **Điều kiện thời gian** | Thời điểm, timezone, thời hạn và ngày hiệu lực | Còn ít nhất 2 giờ trước giờ hẹn theo UTC |
| **Cấu hình** | Feature flag, policy version, tenant, locale | Booking policy V2 đang bật cho tenant T-01 |
| **Phụ thuộc** | Dịch vụ, queue, provider hoặc mock | Notification provider dùng sandbox và sẵn sàng |
| **Môi trường** | Build, schema, browser, OS, network | Build 2.4 trên staging với schema phiên bản 18 |
| **Điều kiện đồng thời** | Lock, request đang chạy, worker hoặc số lượng tài nguyên | Không có request khác đang giữ slot trước khi test bắt đầu |

Không phải test case nào cũng cần tất cả nhóm. Chỉ ghi những điều có ảnh hưởng đến hành vi đang kiểm tra.

### 3.2. Tiền điều kiện phải có thể kiểm chứng

So sánh:

| Mô tả mơ hồ | Mô tả có thể xác minh |
| --- | --- |
| Người dùng hợp lệ | Customer C-101 có trạng thái ACTIVE, đã xác minh email và có quyền hủy booking BK-101 |
| Lịch còn hiệu lực | Booking BK-101 ở trạng thái CONFIRMED và giờ hẹn chưa bắt đầu |
| Slot có chỗ | Slot S-09 có capacity 2 và hiện có 1 booking CONFIRMED |
| Voucher còn hạn | Voucher V-01 có status ACTIVE, valid_from ≤ thời điểm test < valid_until |
| Dịch vụ hoạt động | Health/readiness endpoint của service trả trạng thái sẵn sàng; dependency cần thiết đáp ứng điều kiện test |
| Đơn đã thanh toán | Payment record P-101 có trạng thái CAPTURED theo contract test |

Các giá trị và trạng thái ví dụ phải phù hợp với domain model thực tế. Nếu tên trạng thái khác, dùng đúng contract đã được phê duyệt.

### 3.3. Chỉ đưa điều kiện thật sự cần thiết vào precondition

Không nên biến mọi thứ thành tiền điều kiện. Ví dụ, nếu test nhằm xác minh hệ thống từ chối một tài khoản bị khóa, thì “tài khoản đang ACTIVE” là tiền điều kiện sai. Trạng thái LOCKED mới là điều kiện đầu vào cần có để thực hiện test.

Một tiền điều kiện quá rộng có thể vô tình loại bỏ chính tình huống cần kiểm thử. Hãy phân biệt:

- Điều kiện cần có để thực hiện test.
- Điều kiện đang được thay đổi hoặc kiểm tra bởi test.
- Điều kiện chỉ là giả định của người viết và chưa được xác minh.

## 4. Xác định trạng thái ban đầu theo mô hình nghiệp vụ

Nhiều lỗi chỉ xuất hiện khi một đối tượng ở trạng thái cụ thể hoặc khi chuyển từ trạng thái này sang trạng thái khác. Vì vậy, cần xác định state model trước khi chuẩn bị dữ liệu.

### 4.1. Ví dụ state model cho booking

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Nhân viên xác nhận
    PENDING --> EXPIRED: Quá thời hạn
    PENDING --> CANCELLED: Khách hủy nếu được phép
    CONFIRMED --> CANCELLED: Hủy hợp lệ
    CONFIRMED --> COMPLETED: Hoàn tất dịch vụ
    CANCELLED --> [*]
    EXPIRED --> [*]
    COMPLETED --> [*]
~~~

Đây là sơ đồ minh họa, không phải state model áp dụng cho mọi ứng dụng đặt lịch. Trạng thái và transition thực tế phải lấy từ yêu cầu đã xác nhận.

### 4.2. Trạng thái ban đầu quyết định ý nghĩa của test

| Mục tiêu test | Trạng thái ban đầu cần có | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| Hủy lịch đang chờ | PENDING | Khách hủy | CANCELLED nếu chính sách cho phép |
| Hủy lịch đã xác nhận | CONFIRMED | Khách hủy | CANCELLED và giải phóng tài nguyên theo policy |
| Hủy lịch đã hết hạn | EXPIRED | Khách yêu cầu hủy | Từ chối hoặc trả kết quả idempotent theo contract |
| Hủy lịch đã hoàn tất | COMPLETED | Khách yêu cầu hủy | Không chuyển trạng thái nếu policy không cho phép |
| Xác nhận lịch | PENDING, slot còn capacity | Nhân viên xác nhận | CONFIRMED và capacity được giữ đúng |
| Xác nhận khi hết chỗ | PENDING, slot đã đủ capacity | Nhân viên xác nhận | Không chuyển CONFIRMED; thông báo hết chỗ |

Nếu test chỉ ghi “booking tồn tại” thì chưa đủ để xác định hành vi. Phải ghi rõ trạng thái ban đầu và các quan hệ dữ liệu có ảnh hưởng.

### 4.3. Test transition cần xác minh cả trước và sau

Với một transition, cần kiểm tra:

1. Trạng thái trước hành động đúng như precondition.
2. Actor có quyền thực hiện hành động.
3. Hành động được gửi với dữ liệu đúng.
4. Trạng thái sau hành động khớp expected.
5. Các invariant liên quan vẫn đúng.
6. Tác dụng phụ như capacity, event, notification hoặc payment không bị lặp/sai.

Ví dụ, hủy booking không chỉ là đổi cột \`status\` sang CANCELLED. Nếu booking đang giữ một slot, hệ thống có thể phải giải phóng slot, phát event và gửi thông báo theo chính sách. Những điều này cần được đưa vào expected result hoặc các test condition liên quan.

## 5. Ví dụ chi tiết: thiết lập trạng thái ban đầu cho test hủy booking

Yêu cầu minh họa: khách có thể hủy booking CONFIRMED trước giờ hẹn ít nhất 2 giờ. Khi hủy thành công, booking chuyển sang CANCELLED và một suất được giải phóng.

### 5.1. Test case

~~~text
Test ID: BK-CANCEL-01
Mục tiêu: Xác minh khách sở hữu có thể hủy booking CONFIRMED
         trước hạn 2 giờ và giải phóng một suất.

Preconditions:
  - Customer C-101 tồn tại, ACTIVE và đã đăng nhập.
  - C-101 là chủ sở hữu booking BK-101.
  - BK-101 có status = CONFIRMED.
  - BK-101 liên kết slot S-09.
  - S-09 có capacity = 2 và 2 booking CONFIRMED trước test.
  - Thời gian hiện tại là 08:00 UTC.
  - Giờ bắt đầu slot là 11:00 UTC.
  - Policy cancellation-v2 đang có hiệu lực.

Initial state:
  - BK-101 = CONFIRMED.
  - S-09.confirmed_count = 2.
  - S-09.available_count = 0.

Steps:
  1. Gửi yêu cầu hủy BK-101 bằng session của C-101.
  2. Đọc trạng thái booking và số chỗ của S-09.

Expected:
  - API trả kết quả theo contract hủy thành công.
  - BK-101 chuyển sang CANCELLED.
  - S-09.confirmed_count giảm còn 1.
  - S-09.available_count tăng lên 1.
  - Không giải phóng nhiều hơn một suất.

Evidence:
  - Request/correlation ID.
  - Response đã khử dữ liệu nhạy cảm.
  - Trạng thái booking và slot trước/sau.
~~~

Các giá trị thời gian trong ví dụ được chọn để cách giờ hẹn 3 giờ, lớn hơn hạn 2 giờ. Nếu mục tiêu là kiểm tra đúng ranh giới 2 giờ, cần tạo test riêng với thời điểm ngay trước, đúng và ngay sau mốc theo quy tắc so sánh đã xác nhận.

### 5.2. Không để dữ liệu của test khác làm thay đổi trạng thái ban đầu

Nếu BK-101 được dùng chung bởi nhiều test:

- Một test có thể hủy lịch trước khi BK-CANCEL-01 bắt đầu.
- Một test khác có thể thay đổi capacity.
- Test chạy song song có thể cùng thao tác lên S-09.
- Cleanup của test trước có thể xóa booking hoặc slot.

Khi đó BK-CANCEL-01 không còn nhận được trạng thái đã mô tả. Cách tốt hơn là mỗi lần chạy tạo booking và slot riêng hoặc reset dữ liệu về fixture đã kiểm soát.

## 6. Thiết lập tiền điều kiện và trạng thái ban đầu

Có nhiều cách chuẩn bị test data. Chọn cách phù hợp với mục tiêu và cấp độ kiểm thử.

### 6.1. Thiết lập qua giao diện người dùng

Tester có thể đăng nhập, tạo booking, xác nhận booking và chuẩn bị dữ liệu qua UI.

**Ưu điểm:**

- Đi qua hành vi thực tế của người dùng.
- Không cần công cụ truy cập trực tiếp database.
- Phù hợp exploratory hoặc acceptance test.

**Hạn chế:**

- Tốn thời gian.
- Có thể phụ thuộc nhiều bước và trạng thái không liên quan.
- Khó tạo một số trạng thái hiếm hoặc dữ liệu biên.
- UI setup có thể fail trước khi đến mục tiêu test.

Nếu test nhằm kiểm tra chức năng hủy, việc phải thực hiện nhiều bước UI để tạo lịch có thể khiến test chậm và khó chẩn đoán. Có thể dùng API/fixture để chuẩn bị, sau đó kiểm tra hành vi hủy qua UI nếu mục tiêu cho phép.

### 6.2. Thiết lập qua API hoặc service test interface

Một test setup API có thể tạo khách hàng, slot và booking ở trạng thái cần thiết. Ví dụ:

~~~http
POST /test-support/bookings
Content-Type: application/json

{
  "customer_ref": "C-101",
  "slot_ref": "S-09",
  "status": "CONFIRMED"
}
~~~

Đây là API minh họa cho môi trường test, không phải endpoint production được khuyến nghị. Test support interface cần được bảo vệ, giới hạn ở môi trường phù hợp và không được mở quyền thay đổi dữ liệu tùy ý cho người dùng thật.

API setup thường nhanh và có thể tái hiện, nhưng cần bảo đảm nó tạo trạng thái hợp lệ theo invariant. Không nên tạo booking CONFIRMED mà không cập nhật capacity nếu hệ thống yêu cầu hai dữ liệu đó nhất quán.

### 6.3. Thiết lập qua fixture hoặc factory

Fixture/factory là cách khai báo dữ liệu nền để test dùng lại:

~~~python
def confirmed_booking_factory(
    customer_id,
    slot_id,
    booking_id="BK-TEST-01",
):
    return {
        "id": booking_id,
        "customer_id": customer_id,
        "slot_id": slot_id,
        "status": "CONFIRMED",
    }
~~~

Factory giúp tạo dữ liệu nhất quán và giảm lặp mã. Tuy nhiên, fixture không nên che giấu các điều kiện quan trọng. Nếu một test phụ thuộc booking CONFIRMED, người đọc cần thấy rõ trạng thái đó trong test case hoặc tên fixture.

### 6.4. Thiết lập trực tiếp qua database

Trong một số integration/component test, có thể seed dữ liệu trực tiếp vào database test. Cách này hữu ích để tạo trạng thái phức tạp, nhưng có rủi ro:

- Bỏ qua validation hoặc business rule vốn được thực hiện qua service.
- Không tạo event/cache/index liên quan.
- Tạo dữ liệu không nhất quán giữa các bảng.
- Phụ thuộc schema nội bộ khiến test dễ vỡ khi migration.
- Dùng nhầm môi trường hoặc dữ liệu thật.

Nếu seed trực tiếp, hãy kiểm tra invariant, dùng DB riêng cho test, ghi rõ schema/version và dọn dữ liệu có kiểm soát. Không dùng lệnh xóa/reset tùy tiện trên production.

### 6.5. Chọn cách setup theo mục tiêu

| Mục tiêu | Cách setup thường phù hợp | Lưu ý |
| --- | --- | --- |
| Kiểm tra logic domain | Tạo object/input trực tiếp | Không cần DB nếu không kiểm tra persistence |
| Kiểm tra component | Factory/fixture và fake/stub dependency | Giữ phần nội bộ của component chạy thật |
| Kiểm tra API + database | Setup qua test API hoặc seed DB test | Xác minh transaction và invariant thật |
| Kiểm tra hành trình người dùng | UI setup hoặc API setup kết hợp UI action | Không để setup bỏ qua chính hành vi đang cần kiểm tra |
| Kiểm tra migration | Tạo schema/dữ liệu phiên bản cũ rồi chạy migration | Kiểm tra dữ liệu trước/sau và khả năng rollback phù hợp |

## 7. Xác minh trạng thái ban đầu trước khi chạy hành động

Một bước setup thành công không có nghĩa trạng thái thực tế đúng như mong đợi. Test nên có bước kiểm tra hoặc assertion cho các điều kiện quan trọng trước khi thực hiện hành động.

### 7.1. Setup verification

Ví dụ:

~~~python
def test_cancel_confirmed_booking(client, booking_factory, db):
    booking = booking_factory(
        status="CONFIRMED",
        customer_id="C-101",
        slot_id="S-09",
    )

    initial = db.get_booking(booking["id"])
    assert initial.status == "CONFIRMED"
    assert initial.customer_id == "C-101"

    response = client.delete(
        f"/bookings/{booking['id']}",
        headers=customer_session("C-101"),
    )

    assert response.status_code == 200
    assert db.get_booking(booking["id"]).status == "CANCELLED"
~~~

Đây là pseudocode. Trong dự án thật, cách đọc DB và xác thực session phải tuân theo kiến trúc và công cụ đang dùng.

### 7.2. Khi setup verification fail

Nếu assertion tiền điều kiện fail, không nên tiếp tục hành động rồi ghi defect cho chức năng đang kiểm tra. Ví dụ, test yêu cầu booking CONFIRMED nhưng DB trả PENDING. Đây có thể là lỗi factory/setup hoặc trạng thái bị test khác thay đổi.

Phân loại:

- **Setup failure:** dữ liệu hoặc điều kiện ban đầu không được tạo đúng.
- **Environment failure:** DB, API, auth service hoặc dependency không sẵn sàng.
- **Product failure:** setup đã được xác minh đúng nhưng hành động tạo ra actual khác expected.
- **Oracle uncertainty:** trạng thái ban đầu hoặc quy tắc không được định nghĩa rõ.

Tách biệt các trường hợp này giúp defect report chính xác và tránh gán lỗi sai cho sản phẩm.

## 8. Thời gian, timezone và điều kiện phụ thuộc đồng hồ

Các test liên quan thời hạn, ngày hiệu lực, lịch, token, voucher hoặc timeout đặc biệt nhạy cảm với thời gian.

### 8.1. Ghi rõ thời điểm và timezone

Không nên viết “test chạy lúc 8 giờ” mà thiếu timezone. Ví dụ:

- Thời gian hiện tại: 2026-12-14 08:00 UTC.
- Giờ hẹn: 2026-12-14 11:00 UTC.
- Hạn hủy: trước giờ hẹn ít nhất 2 giờ.

Nếu hệ thống dùng timezone cửa hàng, cần ghi timezone cửa hàng và cách chuyển đổi. Không nên dựa vào timezone mặc định của máy chạy test.

### 8.2. Kiểm soát clock

Đối với unit/component test, có thể inject clock hoặc dùng fixed clock để đặt thời gian:

~~~python
class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant
~~~

Nhờ đó, test có thể kiểm tra đúng mốc hết hạn mà không cần chờ thời gian thực. Với integration/system test, cần xác minh ứng dụng và dependency dùng nguồn thời gian phù hợp, đồng bộ timezone và xử lý clock skew theo yêu cầu.

### 8.3. Kiểm thử biên thời gian

Giả sử policy quy định được hủy nếu còn **ít nhất 2 giờ**. Những test condition quan trọng:

| Thời gian còn lại | Câu hỏi | Expected theo cách hiểu “ít nhất 2 giờ” |
| ---: | --- | --- |
| 2 giờ + 1 giây | Còn hơn hạn | Cho phép hủy |
| Đúng 2 giờ | Đúng biên | Cho phép hủy |
| 1 giờ 59 phút 59 giây | Dưới hạn | Từ chối |

Nếu yêu cầu chỉ ghi “trước 2 giờ”, cần làm rõ đúng mốc 2 giờ được tính thế nào. Tester không nên tự chọn dấu \`>\` hoặc \`>=\` mà không có oracle.

## 9. Tính độc lập, cô lập và khả năng lặp lại

Một test case tốt nên có thể chạy độc lập và nhận được kết quả nhất quán khi các điều kiện tương đương.

### 9.1. Không phụ thuộc thứ tự test

Không nên giả định test A luôn chạy trước test B để tạo dữ liệu. Nếu B cần trạng thái từ A, hãy:

- Tạo trạng thái trực tiếp trong setup của B nếu phù hợp.
- Dùng fixture có owner và vòng đời rõ.
- Hoặc mô tả một test workflow có phụ thuộc tường minh nếu mục tiêu là kiểm tra chuỗi quy trình.

Không biến một test suite thành chuỗi phụ thuộc ngầm khiến chạy riêng lẻ không được.

### 9.2. Cô lập dữ liệu

Các cách phổ biến:

- Dùng ID duy nhất theo lần chạy.
- Dùng database/schema/container riêng.
- Transaction rollback sau test nếu phù hợp và không che hành vi commit cần kiểm tra.
- Reset fixture theo trạng thái ban đầu.
- Tạo tài khoản test riêng cho từng worker hoặc test suite.

Tránh dùng một customer, booking hoặc payment record chung cho test chạy song song nếu chúng có thể thay đổi lẫn nhau.

### 9.3. Cleanup và hậu điều kiện

Cleanup cần được thiết kế an toàn:

- Xóa hoặc vô hiệu hóa dữ liệu test do chính test tạo.
- Thu hồi token/session và tài nguyên tạm.
- Xóa message trong queue test hoặc dùng namespace riêng.
- Hoàn nguyên feature flag/cấu hình đã thay đổi.
- Đóng browser, connection và file handle.

Không phải lúc nào cũng xóa dữ liệu ngay. Một số test cần giữ evidence để điều tra hoặc kiểm tra audit trail. Khi đó, dùng retention và namespace riêng, không để dữ liệu test gây ảnh hưởng tới lần chạy sau.

### 9.4. Test có side effect không thể rollback đơn giản

Nếu test gửi email, SMS, thu tiền hoặc gọi đối tác thật, cleanup có thể không hoàn tác được. Nên dùng sandbox, fake hoặc tài khoản test được đối tác hỗ trợ. Nếu buộc phải kiểm tra production, phải có guardrail và phê duyệt phù hợp; không tạo giao dịch thật chỉ để đơn giản hóa setup.

## 10. Tiền điều kiện và test suite

Khi một suite có nhiều test case, cần quyết định dữ liệu nào được dùng chung và dữ liệu nào được tạo riêng.

### 10.1. Suite-level setup và test-level setup

| Phạm vi setup | Mục đích | Ví dụ |
| --- | --- | --- |
| **Suite-level** | Khởi tạo tài nguyên dùng chung, ổn định và không bị thay đổi bởi test | Khởi động container DB hoặc tạo namespace riêng |
| **Test-level** | Tạo trạng thái riêng cho từng test | Tạo customer, booking và slot mới |
| **Step-level** | Thiết lập trạng thái phát sinh giữa các bước trong một workflow | Xác nhận booking rồi mới kiểm tra hủy |
| **Teardown** | Thu hồi hoặc reset tài nguyên sau test | Xóa dữ liệu test, dừng container hoặc thu hồi token |

Không nên đưa trạng thái nghiệp vụ có thể thay đổi vào suite-level nếu các test có thể làm nó bị thay đổi và ảnh hưởng lẫn nhau.

### 10.2. Fixture dùng chung phải bất biến hoặc được cô lập

Một fixture danh mục sản phẩm chỉ đọc có thể dùng chung nếu không test nào sửa nó. Một booking CONFIRMED có thể không an toàn để dùng chung nếu test hủy hoặc thay đổi thời gian.

Nguyên tắc:

- Dữ liệu dùng chung nên bất biến trong suốt suite.
- Dữ liệu có thể thay đổi nên được tạo riêng hoặc reset trước từng test.
- Mỗi test nên biết ai sở hữu dữ liệu và ai cleanup.
- Khi chạy song song, namespace và ID phải tránh va chạm.

### 10.3. Không để setup che khuất mục tiêu test

Nếu test nhằm kiểm tra API xác nhận booking, setup có thể tạo booking PENDING trực tiếp. Nhưng nếu mục tiêu là kiểm tra cả quy trình tạo booking rồi xác nhận, không nên seed trạng thái cuối cùng và bỏ qua bước tạo.

Setup được phép rút ngắn những phần **không thuộc mục tiêu** của test. Không được bỏ qua chính hành vi cần kiểm chứng.

## 11. Ví dụ test case với nhiều trạng thái ban đầu

Giả sử chính sách đặt lịch quy định:

- Booking PENDING chưa chiếm capacity.
- Chỉ booking CONFIRMED mới chiếm một suất.
- Slot có capacity tối đa 2.
- Nhân viên chỉ được xác nhận khi còn suất.

### 11.1. Bảng trạng thái ban đầu

| Test ID | Trạng thái ban đầu | Hành động | Expected |
| --- | --- | --- | --- |
| BK-CONF-01 | Slot capacity 2, 0 CONFIRMED, booking PENDING | Nhân viên xác nhận | Booking CONFIRMED, còn 1 suất |
| BK-CONF-02 | Slot capacity 2, 1 CONFIRMED, booking PENDING | Nhân viên xác nhận | Booking CONFIRMED, còn 0 suất |
| BK-CONF-03 | Slot capacity 2, 2 CONFIRMED, booking PENDING | Nhân viên xác nhận | Không xác nhận; trạng thái giữ nguyên |
| BK-CONF-04 | Booking đã CANCELLED | Nhân viên xác nhận lại | Từ chối theo state model |
| BK-CONF-05 | Booking PENDING nhưng slot đã bị đóng | Nhân viên xác nhận | Từ chối theo policy |

### 11.2. Tránh chỉ thay đổi một trường trong DB

Nếu test BK-CONF-03 cần slot đã đầy, không chỉ đặt \`available_count = 0\` mà quên tạo hai booking CONFIRMED liên quan nếu hệ thống yêu cầu các con số nhất quán. Nếu dữ liệu denormalized hoặc cache có thể tồn tại, phải tạo trạng thái qua fixture/service đảm bảo đồng bộ hoặc xác minh tất cả nguồn dữ liệu liên quan.

## 12. Tiền điều kiện trong kiểm thử API và database

### 12.1. API test

Trước khi gọi API, cần làm rõ:

- Endpoint và version.
- Danh tính, vai trò và token.
- Request body/path/query.
- Trạng thái tài nguyên trong backend.
- Feature flag và tenant.
- Dependency đang dùng thật, sandbox hay stub.
- Rate limit hoặc điều kiện concurrency nếu có.

Ví dụ, test API lấy chi tiết đơn của khách A phải có ít nhất hai tài khoản và hai đơn, để chứng minh quyền truy cập chéo. Chỉ tạo một tài khoản rồi kiểm tra 200 không đủ cho mục tiêu phân quyền.

### 12.2. Database test

Tiền điều kiện database có thể gồm:

- Schema/migration version.
- Bản ghi liên quan và quan hệ khóa ngoại.
- Constraint, index và transaction isolation.
- Seed data và quyền truy cập.
- Trạng thái transaction trước test.

Nếu test kiểm tra transaction rollback, phải xác định chính xác dữ liệu nào đã commit và dữ liệu nào chưa commit. Không đọc trạng thái qua cùng transaction đang giữ thay đổi chưa commit rồi kết luận như thể client khác đã nhìn thấy.

### 12.3. Message queue và xử lý bất đồng bộ

Với test event-driven, cần xác định:

- Queue/topic/consumer group riêng hay dùng chung?
- Có message tồn từ test trước không?
- Offset/ack đang ở trạng thái nào?
- Có consumer khác xử lý song song không?
- Event ID và correlation ID có duy nhất không?
- Thời gian chờ và điều kiện hoàn tất được xác định thế nào?

Không nên dùng \`sleep(5)\` làm cách duy nhất để khẳng định event đã được xử lý. Tốt hơn là chờ điều kiện có thể quan sát với timeout hợp lý, ghi correlation ID và kiểm tra trạng thái cuối.

## 13. Phân tích failure liên quan đến tiền điều kiện

Khi test fail, trước khi mở defect cần xác minh test có bắt đầu từ đúng trạng thái hay không.

| Dấu hiệu | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Test mong booking CONFIRMED nhưng DB là PENDING | Fixture/setup sai hoặc test khác thay đổi dữ liệu | Kiểm tra setup log, booking ID và lịch chạy song song |
| Test lúc PASS lúc FAIL | Dữ liệu dùng chung, race condition hoặc clock không kiểm soát | Lưu seed, timestamp, request ID và chạy cô lập |
| API trả 401 thay vì expected 200 | Session/token hết hạn hoặc role setup sai | Xác minh danh tính, claims và thời gian token |
| Test voucher hết hạn ngoài dự kiến | Clock/timezone hoặc fixture date sai | Kiểm tra UTC, valid_from/valid_until và nguồn đồng hồ |
| DB test thấy dữ liệu nhưng API không thấy | Transaction chưa commit, cache hoặc replica lag | Xác minh transaction, consistency và đường đọc |
| Test không nhận event | Queue có message cũ, consumer group sai hoặc dependency chưa sẵn sàng | Kiểm tra topic, offset, consumer health và correlation ID |
| Test bị BLOCKED | Môi trường, tài khoản hoặc dependency không có | Ghi rõ blocker, owner và rủi ro chưa được kiểm chứng |

### 13.1. Thứ tự triage gợi ý

1. Xác nhận đúng build và môi trường.
2. Kiểm tra setup/fixture đã chạy thành công.
3. Đọc trạng thái ban đầu thực tế so với precondition.
4. Kiểm tra danh tính, quyền, thời gian và cấu hình.
5. Xác minh dependency và dữ liệu không bị test khác tác động.
6. Chỉ khi điều kiện ban đầu hợp lệ, phân tích actual so với expected để xác định failure của sản phẩm.

Nếu precondition không được đáp ứng, kết quả test có thể là BLOCKED hoặc setup failure tùy quy ước đội; không nên ghi defect sản phẩm khi chưa có bằng chứng.

## 14. Ghi tiền điều kiện rõ trong test case

Một test case tự chứa nên giúp người khác chuẩn bị được cùng trạng thái ban đầu mà không phải hỏi người viết.

### 14.1. Mẫu test case

~~~text
Test ID:
Tên:
Mục tiêu:
Requirement / Risk:
Test level / Type:

Preconditions:
  - Điều kiện tài khoản/role:
  - Điều kiện nghiệp vụ:
  - Điều kiện dữ liệu:
  - Điều kiện thời gian:
  - Điều kiện cấu hình/dependency:

Initial state:
  - Đối tượng:
  - Trạng thái:
  - Quan hệ dữ liệu/invariant:

Test data:
  - ID/giá trị:
  - Nguồn tạo dữ liệu:

Environment:
  - Build:
  - Môi trường:
  - Cấu hình:

Steps:
  1.
  2.

Expected results:
  - Kết quả trực tiếp:
  - Trạng thái sau:
  - Tác dụng phụ/invariant:

Postconditions / cleanup:
  - Dữ liệu cần giữ/xóa:
  - Tài nguyên cần thu hồi:

Evidence:
  - Request/trace/log/result:
~~~

Không phải test nào cũng cần ghi tất cả trường bằng văn bản dài. Có thể tham chiếu fixture hoặc môi trường chuẩn, nhưng phải đảm bảo người thực thi truy xuất được và biết phiên bản áp dụng.

### 14.2. Mẫu rút gọn cho unit test

~~~text
Test ID: UNIT-PRICE-04
Mục tiêu: Gold được miễn phí tại đúng ngưỡng

Preconditions:
  - Policy V2 đã được xác nhận trong test fixture.

Initial state:
  - Không có trạng thái bên ngoài; hàm nhận input trực tiếp.

Test data:
  - tier = Gold
  - net_amount_vnd = 400000

Action:
  - Gọi shipping_fee(tier, net_amount_vnd)

Expected:
  - fee = 0
~~~

Unit test có thể không cần database hoặc tài khoản. Việc ghi “không có trạng thái bên ngoài” giúp làm rõ phạm vi và tránh tạo precondition không cần thiết.

## 15. Checklist thiết kế và xác minh tiền điều kiện

- [ ] Mỗi tiền điều kiện có liên quan trực tiếp đến mục tiêu test.
- [ ] Trạng thái ban đầu được mô tả bằng giá trị cụ thể, không dùng từ mơ hồ.
- [ ] Actor, role, quyền và chủ sở hữu tài nguyên được xác định.
- [ ] Quan hệ dữ liệu và invariant liên quan được thiết lập nhất quán.
- [ ] Thời gian, timezone, clock và ngày hiệu lực được kiểm soát khi cần.
- [ ] Build, schema, cấu hình và dependency được ghi nhận.
- [ ] Setup không bỏ qua chính hành vi mà test cần kiểm tra.
- [ ] Trạng thái ban đầu được xác minh trước khi thực hiện action.
- [ ] Dữ liệu được cô lập, không phụ thuộc thứ tự hoặc test khác.
- [ ] Test chạy song song không chia sẻ tài nguyên có thể xung đột.
- [ ] Cleanup an toàn, có thể giữ evidence khi cần điều tra.
- [ ] Failure của setup được phân biệt với failure của sản phẩm.
- [ ] Có đủ thông tin để người khác tái tạo test trên build/môi trường phù hợp.

## 16. Bài tập thực hành

### Bài 1 — Viết tiền điều kiện cho test đăng nhập

Mục tiêu: xác minh người dùng bị khóa không thể đăng nhập.

Hãy viết tiền điều kiện và trạng thái ban đầu cần có. Phân biệt rõ dữ liệu tài khoản và hành động đăng nhập.

**Gợi ý:**

- Tài khoản U-101 tồn tại.
- Status = LOCKED theo quy tắc đã xác nhận.
- Mật khẩu test đúng để test không thất bại vì sai credential.
- Không có lockout phụ khác hoặc MFA state chưa được kiểm soát.
- Test environment và auth policy version được ghi.
- Action là gửi yêu cầu đăng nhập; expected là từ chối theo contract và không tạo session hợp lệ.

### Bài 2 — Phân biệt setup với action

Test mục tiêu: “Đơn đã thanh toán không thể bị hủy theo policy.”

Hãy phân loại các mục sau thành precondition, initial state, test data, action hoặc expected result:

1. Order O-101 có trạng thái PAID.
2. Customer C-101 là chủ đơn.
3. Gửi DELETE /orders/O-101.
4. Hệ thống từ chối hủy theo contract.
5. Build 3.2 trên staging.
6. Payment record P-101 có trạng thái CAPTURED.

**Gợi ý:** (1) trạng thái ban đầu; (2) tiền điều kiện/danh tính và quan hệ sở hữu; (3) action; (4) expected; (5) môi trường; (6) trạng thái dữ liệu ban đầu.

### Bài 3 — Phát hiện trạng thái ban đầu không nhất quán

Test tạo booking CONFIRMED nhưng slot vẫn có available_count = 2 trong khi capacity = 2. Chính sách quy định CONFIRMED chiếm một suất.

Điều gì sai? Bạn sẽ sửa setup như thế nào?

**Gợi ý:** Booking và slot không nhất quán. Tạo booking qua service/fixture bảo đảm cập nhật capacity, hoặc seed cả booking và slot theo invariant. Xác minh số booking CONFIRMED và available_count trước action.

### Bài 4 — Thiết kế test thời gian

Policy cho phép hủy nếu còn ít nhất 2 giờ trước giờ hẹn. Hãy tạo ba trạng thái ban đầu để kiểm tra ngay trên, đúng và ngay dưới ngưỡng.

**Gợi ý:** Dùng fixed clock hoặc thời gian được kiểm soát; 2 giờ + 1 giây, đúng 2 giờ, 1 giờ 59 phút 59 giây. Ghi UTC/timezone và oracle so sánh.

### Bài 5 — Điều tra test flaky

Một test hủy booking đôi khi FAIL với lỗi “booking not found”. Test khác chạy song song và có cleanup booking sau khi hoàn tất.

Hãy nêu nguyên nhân và cách khắc phục.

**Gợi ý:** Dữ liệu dùng chung và cleanup xung đột. Dùng booking ID riêng theo execution, namespace riêng, cleanup chỉ dữ liệu do test sở hữu; nếu cần chia sẻ fixture thì không cho phép sửa/xóa trong suite.

### Bài 6 — Viết test case tự chứa

Chọn một chức năng có trạng thái, ví dụ đặt hàng, hoàn tiền, cấp quyền hoặc gửi thông báo. Viết test case đầy đủ theo mẫu ở mục 14, bao gồm:

- Precondition và initial state.
- Test data và môi trường.
- Steps và expected results.
- Postcondition/cleanup.
- Evidence cần lưu.

**Gợi ý:** Một người khác phải có thể tái tạo cùng trạng thái ban đầu mà không cần hỏi bạn. Nếu một điều kiện chưa được xác nhận, ghi rõ giả định và không biến nó thành oracle.

## 17. Ghi nhớ

**Tiền điều kiện nói điều gì phải đúng trước khi bắt đầu; trạng thái ban đầu mô tả hệ thống và dữ liệu thực sự đang ở trạng thái nào.** Chúng quyết định ý nghĩa của hành động trong test case và ảnh hưởng trực tiếp đến khả năng tái hiện kết quả.

Hãy mô tả các điều kiện có thể xác minh, thiết lập dữ liệu nhất quán, kiểm tra trạng thái trước khi thực thi và cô lập test khỏi những lần chạy khác. Chọn UI, API, fixture hoặc database setup theo mục tiêu kiểm thử; không để setup bỏ qua hành vi đang cần xác minh. Khi tiền điều kiện không đúng, phân loại đó là vấn đề setup hoặc môi trường trước khi kết luận sản phẩm có defect. Một test case đáng tin bắt đầu từ **trạng thái ban đầu được hiểu rõ và có thể tái tạo**.
