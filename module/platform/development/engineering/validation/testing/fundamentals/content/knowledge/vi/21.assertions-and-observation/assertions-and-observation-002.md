# Phân biệt chạy qua một đoạn mã với kiểm chứng hành vi của nó

## 1. Test chạy xanh chưa chắc đã kiểm tra đúng hành vi

Một nhóm phát triển Booking API bổ sung quy tắc không cho phép hai booking Confirmed chồng lấn trong cùng một phòng. Test gọi hàm tạo booking, hàm chạy qua nhánh kiểm tra overlap, database nhận một record và test kết thúc không có exception. Báo cáo coverage cho biết dòng kiểm tra overlap đã được thực thi.

Nhưng test không hề kiểm tra booking có bị từ chối khi bị chồng lấn hay không. Nếu hàm luôn trả về thành công, test vẫn có thể xanh vì không có assertion nào xác minh kết quả nghiệp vụ.

Đây là khác biệt quan trọng:

- **Chạy qua mã (code execution):** chương trình đã thực thi một dòng, nhánh hoặc đường đi.
- **Kiểm chứng hành vi (behavior verification):** test đã quan sát kết quả và so sánh nó với điều phải xảy ra theo yêu cầu hoặc quy tắc có thẩm quyền.

Code coverage giúp trả lời “đoạn mã nào đã được chạy?”. Assertion và oracle giúp trả lời “hành vi có đúng không?”. Một test đáng tin cậy cần cả việc kích hoạt hành vi cần kiểm tra lẫn phép xác minh đủ mạnh để phát hiện khi hành vi sai.

Trong chương **Assertion và quan sát** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này giúp bạn thiết kế assertion có ý nghĩa, phân biệt execution coverage với behavioral verification và đánh giá liệu test có thực sự phát hiện được lỗi hay không.

Sau bài học, bạn có thể:

1. Giải thích vì sao một dòng code được thực thi không đồng nghĩa hành vi của nó đã được kiểm chứng.
2. Phân biệt code coverage, observation, expected result, oracle và assertion.
3. Thiết kế assertion dựa trên yêu cầu và kết quả có thể quan sát.
4. Chọn đúng loại assertion cho output, state, interaction, exception, invariant và hành vi bất đồng bộ.
5. Nhận diện assertion yếu, tautology, false positive và kiểm tra quá mức chi tiết triển khai.
6. Sử dụng branch coverage, condition coverage và mutation testing để đánh giá chất lượng test.
7. Viết test có thông báo lỗi hữu ích, dữ liệu cô lập và kết quả ổn định.
8. Đánh giá phạm vi kết luận mà một test Pass thực sự hỗ trợ.

**Tình huống xuyên suốt (giả định học tập):** ứng dụng đặt phòng có BookingService, RoomRepository, NotificationGateway và CalendarProvider. Các quy tắc, ID và code trong bài là ví dụ giảng dạy; dự án thực tế phải dùng test basis và contract đã được phê duyệt.

## 2. Code execution và behavior verification khác nhau thế nào?

### 2.1. Code execution chỉ cho biết chương trình đã đi qua đâu

Khi một test gọi một hàm, runtime thực thi một phần chương trình. Công cụ coverage có thể ghi nhận:

- Dòng nào đã được thực thi (line coverage).
- Nhánh điều kiện nào đã đi qua (branch coverage).
- Biểu thức điều kiện nào đã nhận giá trị true/false (condition coverage).
- Đường đi nào trong một mô hình đường đi được đo (path coverage).
- Hàm hoặc method nào đã được gọi (function coverage).

Đây là thông tin hữu ích để tìm phần code chưa được kích hoạt. Nhưng nó không tự nói kết quả đúng hay sai.

### 2.2. Behavior verification kiểm tra điều người dùng hoặc hệ thống nhận được

Kiểm chứng hành vi cần xác định:

1. Điều kiện ban đầu.
2. Hành động hoặc input.
3. Kết quả kỳ vọng theo test basis.
4. Điểm quan sát đáng tin.
5. Phép so sánh hoặc assertion.
6. Bằng chứng và phạm vi kết luận.

Ví dụ, với hai booking chồng lấn, hành vi mong muốn có thể là request thứ hai bị từ chối theo API contract, không tạo booking mới và không phát event Confirmed. Test cần kiểm tra các kết quả này, không chỉ gọi hàm kiểm tra overlap.

### 2.3. Ví dụ test chạy qua code nhưng không kiểm chứng hành vi

~~~typescript
it("checks overlapping bookings", async () => {
  await bookingService.createBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });
});
~~~

Test này thực thi một lời gọi. Nếu framework không yêu cầu assertion, test có thể Pass miễn không có exception. Nó chưa xác minh:

- Booking có được tạo đúng không.
- Status có đúng không.
- Quy tắc overlap có hoạt động không.
- Dữ liệu có được lưu không.
- Event có được phát không.

Tên test nói về overlap nhưng nội dung chưa kiểm tra overlap. Tên test không thay thế assertion.

### 2.4. Ví dụ có assertion hành vi

~~~typescript
it("rejects a booking that overlaps an existing booking", async () => {
  await bookingService.createBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });

  await expect(
    bookingService.createBooking({
      roomId: "ROOM-A",
      start: "2026-05-10T09:30:00Z",
      end: "2026-05-10T10:30:00Z"
    })
  ).rejects.toMatchObject({
    code: "ROOM_TIME_CONFLICT"
  });

  const bookings = await repository.findConfirmed("ROOM-A");
  expect(bookings).toHaveLength(1);
});
~~~

Ví dụ này kiểm tra cả phản hồi lỗi theo contract và trạng thái dữ liệu cuối. Trong dự án thực tế cần bảo đảm repository là nguồn quan sát phù hợp, dữ liệu ban đầu được cô lập và error code thuộc test basis.

### 2.5. Hai câu hỏi phải được trả lời riêng

| Câu hỏi | Bằng chứng phù hợp | Điều không thể tự kết luận |
| --- | --- | --- |
| Code có được chạy? | Coverage report, trace, instrumentation | Hành vi đúng |
| Hành vi có đúng? | Assertion so với oracle, state/evidence | Mọi nhánh code đã chạy |
| Test có nhạy với lỗi? | Mutation testing, negative control | Không còn defect |
| Phạm vi đã được kiểm tra? | Traceability, condition/risk coverage | Chất lượng tuyệt đối |

Coverage cao nhưng assertion yếu tạo ra cảm giác an toàn giả. Assertion tốt trên một nhánh cũng không chứng minh các nhánh khác đã được kiểm tra.

## 3. Assertion, observation, expected result và oracle

### 3.1. Observation — điều được quan sát

Observation là giá trị hoặc sự kiện được ghi nhận sau khi thực thi:

- API trả status 201.
- Booking có trạng thái Confirmed.
- Database chứa booking ID BK-1001.
- NotificationGateway nhận một lệnh gửi.
- Hàm tính thời lượng trả về 90.
- Worker xử lý một event.

Observation phải có nguồn và ngữ cảnh: build, test data, thời điểm, môi trường và cách thu thập.

### 3.2. Expected result — kết quả kỳ vọng

Expected result mô tả điều phải xảy ra theo yêu cầu, acceptance criteria, business rule hoặc contract.

Ví dụ: nếu hai khoảng thời gian cùng phòng chồng lấn, request mới phải bị từ chối và không tạo booking Confirmed.

Expected không nên được suy ra từ actual sau khi test chạy. Nếu lấy chính kết quả thực tế làm expected, phép so sánh không còn độc lập.

### 3.3. Test oracle — căn cứ xác định đúng/sai

Oracle là nguồn hoặc cơ chế dùng để đánh giá actual. Nó có thể là:

- Một giá trị cụ thể trong đặc tả.
- Một công thức nghiệp vụ.
- Một state model.
- Một invariant.
- API contract.
- Approved example.
- Một reference implementation độc lập.
- Metamorphic relation đã được phê duyệt.

Ví dụ: quy tắc khoảng nửa mở [start, end) cho biết hai booking chạm biên không overlap. Oracle có thể tính điều kiện overlap từ hai khoảng thời gian và đối chiếu trạng thái cuối.

### 3.4. Assertion — phép khẳng định có thể kiểm tra

Assertion là phép kiểm tra trong test để xác nhận observation đáp ứng expected hoặc một thuộc tính cần giữ.

Ví dụ:

~~~typescript
expect(response.status).toBe(201);
expect(response.body.status).toBe("Confirmed");
expect(savedBooking.id).toBe(response.body.bookingId);
~~~

Mỗi assertion cần có ý nghĩa đối với claim của test. Không phải càng nhiều assertion càng tốt; quan trọng là chúng kiểm tra đúng điều kiện và đủ nhạy với lỗi cần phát hiện.

### 3.5. Quan hệ giữa các khái niệm

~~~mermaid
flowchart LR
    A["Test basis / requirement"] --> B["Expected result / oracle"]
    C["Action / code execution"] --> D["Observation"]
    B --> E["Assertion: compare"]
    D --> E
    E --> F["Pass / Fail / Inconclusive"]
~~~

Nếu thiếu test basis, expected có thể chỉ là giả định. Nếu thiếu observation, assertion không có dữ liệu để kiểm tra. Nếu thiếu assertion, test có thể chạy nhưng không đưa ra kết luận về hành vi.

## 4. Cấu trúc một test có assertion rõ ràng

### 4.1. Arrange — chuẩn bị

Thiết lập trạng thái ban đầu, dữ liệu, dependency và môi trường:

- Tạo phòng ROOM-A.
- Tạo booking Confirmed 09:00–10:00.
- Dùng tài khoản Employee có quyền.
- Xác định build và timezone.
- Chuẩn bị repository hoặc service thật/test double phù hợp.

Arrange cần tạo đúng điều kiện của test, không vô tình kiểm tra một trạng thái khác.

### 4.2. Act — thực hiện hành động

Thực hiện một hành động chính mà test muốn kiểm tra:

- Tạo booking chồng lấn.
- Hủy booking.
- Thay đổi occurrence.
- Gọi API.
- Chạy hàm tính toán.

Một test có thể có nhiều hành động nếu chúng tạo thành một scenario có chủ đích, nhưng nên tránh gộp nhiều hành vi không liên quan khiến failure khó định vị.

### 4.3. Assert — kiểm chứng

So sánh actual với expected:

- Response code và body.
- Trạng thái cuối.
- Dữ liệu được tạo hoặc không được tạo.
- Sự kiện hoặc tương tác.
- Exception và error code.
- Invariant cần giữ.

### 4.4. Teardown — dọn dẹp

Dọn dữ liệu và tài nguyên theo quy tắc:

- Xóa record test nếu được phép.
- Đóng connection.
- Dừng worker giả lập.
- Thu hồi token test.
- Xóa file tạm.

Không dọn trước khi assertion hoàn tất hoặc trước khi lưu evidence cần điều tra.

### 4.5. Ví dụ cấu trúc

~~~typescript
it("creates a confirmed booking for an available room", async () => {
  // Arrange
  const room = await fixtures.createAvailableRoom("ROOM-A");
  const request = {
    roomId: room.id,
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  };

  // Act
  const response = await api.createBooking(request);

  // Assert
  expect(response.status).toBe(201);
  expect(response.body.status).toBe("Confirmed");

  const saved = await repository.findById(response.body.bookingId);
  expect(saved).toMatchObject({
    roomId: room.id,
    status: "Confirmed"
  });
});
~~~

Đây là ví dụ minh họa. Assertion về persistence chỉ phù hợp nếu database read là điểm quan sát được phép và test objective bao gồm việc lưu booking.

## 5. Các loại assertion thường dùng

### 5.1. Assertion về giá trị đầu ra

Kiểm tra output của function hoặc response:

~~~typescript
expect(calculateDuration(540, 630)).toBe(90);
expect(response.status).toBe(201);
expect(response.body.bookingId).toEqual(expect.any(String));
~~~

Cần kiểm tra giá trị có ý nghĩa. Chỉ xác minh kiểu dữ liệu có thể chưa đủ nếu yêu cầu quy định nội dung cụ thể.

### 5.2. Assertion về trạng thái (state assertion)

Kiểm tra trạng thái cuối của đối tượng:

~~~typescript
expect(booking.status).toBe("Cancelled");
expect(booking.cancelledAt).not.toBeNull();
~~~

Nếu state có nhiều trường liên quan, kiểm tra invariant giữa chúng. Ví dụ booking Cancelled không còn được tính là slot đang chiếm phòng theo business rule.

### 5.3. Assertion về tương tác (interaction assertion)

Kiểm tra collaborator được gọi hoặc không được gọi, với số lần và đối số phù hợp.

~~~typescript
expect(notificationGateway.send).toHaveBeenCalledTimes(1);
expect(notificationGateway.send).toHaveBeenCalledWith(
  expect.objectContaining({ bookingId: "BK-TEST-01" })
);
~~~

Interaction assertion phù hợp khi lời gọi là một phần của contract hoặc side effect cần bảo đảm. Không nên kiểm tra mọi lời gọi nội bộ nếu chúng chỉ là chi tiết triển khai có thể thay đổi mà không ảnh hưởng hành vi bên ngoài.

### 5.4. Assertion về exception

Kiểm tra thao tác sai bị từ chối đúng loại và đúng thông tin:

~~~typescript
await expect(
  bookingService.createBooking(overlappingRequest)
).rejects.toMatchObject({
  code: "ROOM_TIME_CONFLICT"
});
~~~

Chỉ kiểm tra “có exception” thường yếu. Một lỗi database hoặc null reference cũng có thể làm test Pass dù expected là business validation error.

### 5.5. Assertion về bất biến (invariant assertion)

Invariant là thuộc tính phải luôn đúng trong phạm vi được xác định.

Ví dụ:

- Không có hai booking Confirmed chồng lấn cho cùng phòng.
- Mỗi occurrence thuộc đúng một series.
- Booking Cancelled không chiếm slot.
- Tổng số occurrence không vượt giới hạn.
- Tenant của booking phải khớp tenant của phòng.

~~~typescript
const confirmed = await repository.findConfirmedByRoom(roomId);

for (let i = 0; i < confirmed.length; i++) {
  for (let j = i + 1; j < confirmed.length; j++) {
    expect(overlaps(confirmed[i], confirmed[j])).toBe(false);
  }
}
~~~

Invariant cần được định nghĩa từ test basis. Không tự đặt một quy tắc có vẻ hợp lý rồi dùng nó làm expected.

### 5.6. Assertion về contract/schema

Kiểm tra response hoặc message tuân thủ schema:

- Field bắt buộc tồn tại.
- Kiểu dữ liệu đúng.
- Enum thuộc tập cho phép.
- Không lộ field bị cấm.
- Version/contract phù hợp.
- Error response có cấu trúc nhất quán.

Schema validation không thay thế assertion nghiệp vụ. Một response đúng schema vẫn có thể chứa status hoặc amount sai.

### 5.7. Assertion về thời gian và thứ tự

Kiểm tra:

- Event được phát sau commit.
- Timestamp nằm trong miền được phép.
- Retry không tạo duplicate.
- Một thao tác không hoàn tất trước điều kiện tiên quyết.
- Thứ tự event phù hợp contract nếu thứ tự là một phần yêu cầu.

Chỉ kiểm tra thứ tự khi hệ thống cam kết thứ tự đó. Nếu event processing là eventual consistency không bảo đảm thứ tự, expected phải phản ánh contract thực tế.

### 5.8. Assertion về log/audit

Khi audit là yêu cầu:

- Actor đúng.
- Resource ID đúng.
- Action đúng.
- Timestamp có thể truy vết.
- Không ghi secret hoặc dữ liệu bị cấm.
- Hành động bị từ chối được ghi theo policy.

Không nên kiểm tra nội dung log nội bộ tùy tiện nếu format không phải contract ổn định.

## 6. Assertion mạnh và assertion yếu

### 6.1. Assertion mạnh gắn với expected cụ thể

Ví dụ yếu:

~~~typescript
expect(response).toBeTruthy();
~~~

Response tồn tại nhưng có thể là 400, 500 hoặc body sai.

Ví dụ mạnh hơn:

~~~typescript
expect(response.status).toBe(201);
expect(response.body.status).toBe("Confirmed");
expect(response.body.roomId).toBe("ROOM-A");
~~~

Các assertion cụ thể này kiểm tra contract và dữ liệu liên quan. Vẫn cần xem liệu test có phải kiểm tra persistence hoặc side effect hay không.

### 6.2. Các dạng assertion yếu thường gặp

- Chỉ kiểm tra object không null.
- Chỉ kiểm tra array có phần tử.
- Chỉ kiểm tra status thuộc nhóm 2xx.
- Chỉ kiểm tra exception bất kỳ.
- Chỉ kiểm tra số lần gọi lớn hơn zero khi cần chính xác một lần.
- Chỉ kiểm tra snapshot tổng thể mà không biết field nào quan trọng.
- Assertion không có liên hệ với requirement.
- Expected được lấy từ chính actual.

### 6.3. Ví dụ so sánh

| Assertion yếu | Vấn đề | Assertion có mục tiêu hơn |
| --- | --- | --- |
| Response truthy | Không kiểm tra status/body | Status và field theo contract |
| Array không rỗng | Có thể trả nhầm record | Kiểm tra ID, room, time và status |
| Có exception | Sai loại lỗi vẫn Pass | Error code/type và không có side effect |
| Mock được gọi | Gọi nhiều lần vẫn Pass | Đúng số lần và đối số |
| Duration lớn hơn 0 | Sai thời lượng vẫn Pass | Bằng expected theo quy tắc |
| Snapshot toàn bộ | Dễ bỏ qua thay đổi quan trọng | Assertion trên field nghiệp vụ trọng yếu |

### 6.4. Assertion quá rộng và assertion quá chặt

- **Quá rộng:** không phát hiện sai lệch quan trọng.
- **Quá chặt:** kiểm tra chi tiết không thuộc contract, khiến test vỡ khi refactor vô hại.

Ví dụ: kiểm tra một service phải gọi đúng ba private helper theo thứ tự có thể khóa chặt implementation. Nếu contract chỉ yêu cầu gửi một notification sau commit, nên kiểm tra hành vi đó thay vì cấu trúc helper nội bộ.

## 7. False positive, false negative và assertion không hiệu lực

### 7.1. False positive trong test

Trong ngữ cảnh test, false positive thường là test báo Pass dù hành vi sai hoặc test không thực sự kiểm tra claim.

Nguyên nhân:

- Assertion quá yếu.
- Test không đi qua điều kiện quan trọng.
- Expected được tạo từ actual.
- Mock/stub trả kết quả khiến test không chạm logic cần kiểm tra.
- Test chỉ xác minh status code nhưng bỏ qua state.
- Test bị skip nhưng pipeline báo xanh không rõ.

### 7.2. False negative trong test

False negative là test báo Fail dù hành vi theo contract thực tế đúng, thường do:

- Assertion phụ thuộc thứ tự không được cam kết.
- So sánh timestamp có sai số không phù hợp.
- Test data/environment không ổn định.
- Snapshot thay đổi vì metadata không liên quan.
- Mock expectation khóa chi tiết triển khai.
- Async assertion chạy trước khi hệ thống đạt trạng thái cuối.

### 7.3. Tautological assertion

Một assertion là tautological hoặc không độc lập khi expected được tính từ chính kết quả đang kiểm tra.

~~~typescript
const actual = calculateDiscount(order);
expect(actual).toBe(calculateDiscount(order));
~~~

Cùng một implementation được dùng ở cả hai phía so sánh. Nếu implementation sai, hai giá trị vẫn giống nhau.

Hãy xây expected từ test basis độc lập:

~~~typescript
const actual = calculateDiscount(order);
expect(actual).toBe(15000);
~~~

Con số 15000 chỉ đúng nếu được tính theo quy tắc đã phê duyệt và input của test được ghi rõ.

### 7.4. Vacuous assertion

Một test có thể Pass vì điều kiện kiểm tra không bao giờ được áp dụng hoặc tập dữ liệu rỗng:

~~~typescript
const failures = results.filter(x => x.status === "Failed");
expect(failures.every(x => x.hasEvidence)).toBe(true);
~~~

Nếu failures rỗng, every trả true. Nếu mục tiêu là xác minh có failure được ghi evidence, cần assertion về số lượng hoặc test data tạo ra trường hợp tương ứng.

### 7.5. Assertion bị bỏ qua hoặc không được await

Một số framework xử lý assertion bất đồng bộ. Nếu không return/await promise, test có thể kết thúc trước khi assertion chạy và lỗi bị bỏ sót.

~~~typescript
it("checks async result", async () => {
  await expect(loadBooking()).resolves.toMatchObject({
    status: "Confirmed"
  });
});
~~~

Đọc tài liệu framework để dùng đúng API async assertion. Không để promise reject sau khi test đã kết thúc.

## 8. Code coverage và giới hạn của nó

### 8.1. Line coverage

Line coverage cho biết tỷ lệ dòng được thực thi ít nhất một lần trong tập test.

Một dòng có thể được thực thi nhưng assertion không kiểm tra kết quả. Vì vậy line coverage là chỉ báo về execution, không phải bằng chứng trực tiếp về correctness.

### 8.2. Branch coverage

Branch coverage kiểm tra các nhánh điều khiển như true/false của if hoặc các case trong switch.

Ví dụ:

~~~typescript
if (roomAvailable) {
  confirmBooking();
} else {
  rejectBooking();
}
~~~

Chạy cả nhánh true và false tăng branch coverage. Nhưng test vẫn cần assertion rằng nhánh true tạo booking đúng và nhánh false không tạo booking, không phát event sai.

### 8.3. Condition coverage

Condition coverage kiểm tra từng điều kiện thành phần nhận true và false trong biểu thức logic.

~~~typescript
if (isOwner && isConfirmed && isBeforeDeadline) {
  cancelBooking();
}
~~~

Cần thiết kế input để các điều kiện có thể được đánh giá ở cả hai giá trị, đồng thời kiểm tra kết quả nghiệp vụ. Condition coverage không tự bảo đảm mọi tổ hợp điều kiện đã được thử.

### 8.4. Path coverage

Path coverage xem xét các đường đi qua chương trình. Số đường đi có thể tăng rất nhanh, đặc biệt khi có vòng lặp, recursion và tổ hợp điều kiện. Full path coverage thường không thực tế cho chương trình lớn.

Chọn path quan trọng theo rủi ro, yêu cầu và khả năng kiểm soát test data.

### 8.5. Bảng so sánh

| Metric | Câu hỏi chính | Giới hạn |
| --- | --- | --- |
| Line coverage | Dòng nào đã chạy? | Không chứng minh assertion đúng |
| Branch coverage | Nhánh nào đã chạy? | Không kiểm tra mọi tổ hợp input |
| Condition coverage | Điều kiện con đã nhận true/false? | Không chứng minh kết quả nghiệp vụ |
| Path coverage | Đường đi nào đã được thực hiện? | Số đường đi có thể bùng nổ |
| Requirement coverage | Yêu cầu nào có test liên kết? | Có test liên kết chưa chắc đã chạy |
| Risk coverage | Rủi ro nào có bằng chứng? | Phụ thuộc chất lượng risk model và oracle |

### 8.6. Đừng đặt mục tiêu coverage mà không xét chất lượng

Mục tiêu như 80% line coverage có thể hữu ích để phát hiện vùng code chưa được test, nhưng không nên là tiêu chí duy nhất để quyết định chất lượng. Một module có 95% coverage nhưng assertion yếu vẫn có thể bỏ sót lỗi nghiêm trọng.

Nên kết hợp:

- Code coverage.
- Requirement/test basis traceability.
- Risk coverage.
- Assertion review.
- Mutation testing.
- Defect history và exploratory findings.

## 9. Mutation testing: kiểm tra test có phát hiện thay đổi sai không

### 9.1. Mutation testing là gì?

**Mutation testing** tạo các biến thể nhỏ có chủ đích trong code, gọi là mutants, để đánh giá liệu test suite có phát hiện thay đổi sai đó hay không.

Ví dụ thay điều kiện:

~~~typescript
// Original
if (duration >= minimumDuration) {
  allowCancellation();
}

// Mutant
if (duration > minimumDuration) {
  allowCancellation();
}
~~~

Nếu test tại đúng boundary 120 phút vẫn Pass với mutant, test suite có thể thiếu assertion hoặc thiếu test boundary.

### 9.2. Killed và survived mutant

- **Killed mutant:** ít nhất một test thất bại vì thay đổi sai bị phát hiện.
- **Survived mutant:** test suite vẫn Pass; có thể test thiếu điều kiện hoặc assertion không đủ mạnh.
- **Equivalent mutant:** thay đổi code nhưng không làm thay đổi hành vi quan sát được trong miền được xét; không phải mọi mutant sống sót đều là test gap.
- **Invalid/uncompilable mutant:** biến thể không tạo được chương trình chạy hợp lệ; cần phân loại riêng theo công cụ.

Mutation score thường được tính từ số mutant bị kill trên tập mutant được xem là hợp lệ và không tương đương. Cách tính cụ thể phụ thuộc công cụ và quy ước dự án.

### 9.3. Mutation testing không phải bằng chứng tuyệt đối

Mutation testing có thể phát hiện assertion yếu nhưng:

- Mutant chỉ mô phỏng một số loại lỗi.
- Equivalent mutant khó phân loại.
- Bộ mutation operator có giới hạn.
- Một test có thể kill mutant vì lý do không liên quan.
- Mutation score cao không chứng minh yêu cầu đã đầy đủ hoặc oracle đúng.

Dùng kết quả để tìm test gap, không xem nó là chứng nhận chất lượng tuyệt đối.

### 9.4. Ví dụ mutation và assertion

Quy tắc giả định: owner được hủy khi còn ít nhất 120 phút.

Test cần bao phủ:

- 121 phút: cho phép.
- 120 phút: cho phép.
- 119 phút: từ chối.

Nếu chỉ test 180 phút và 60 phút, mutant đổi >= thành > có thể không bị phát hiện. Test boundary cùng assertion rõ mới phân biệt được hai implementation.

## 10. Assertion cho API, dữ liệu và side effect

### 10.1. API response assertion

Kiểm tra các field quan trọng theo contract:

- Status code.
- Content type.
- Schema/version.
- ID và resource reference.
- Status nghiệp vụ.
- Error code và message key.
- Field không được phép xuất hiện.
- Header cần thiết như correlation ID hoặc cache policy nếu thuộc contract.

Không kiểm tra mọi header hoặc field nội bộ nếu chúng không phải một phần contract ổn định.

### 10.2. Database state assertion

Nếu claim bao gồm persistence, kiểm tra trạng thái dữ liệu sau hành động:

- Record tồn tại hoặc không tồn tại.
- Field có giá trị đúng.
- Quan hệ khóa ngoại hợp lệ.
- Status cuối đúng.
- Không tạo duplicate.
- Transaction/side effect phù hợp.

Tránh chỉ kiểm tra mock repository đã nhận lệnh save nếu mục tiêu là xác minh dữ liệu thực sự được lưu trong integration test.

### 10.3. Side effect assertion

Một hành động có thể gây nhiều tác động:

- Booking được tạo.
- Event được publish.
- Notification được lên lịch.
- Audit record được ghi.
- Calendar event được đồng bộ.

Chỉ assertion những side effect nằm trong claim hoặc risk của test. Nếu không kiểm tra side effect quan trọng, cần ghi giới hạn.

### 10.4. Negative assertion

Negative assertion xác minh điều không được xảy ra:

- Không tạo booking khi request bị từ chối.
- Không gửi notification khi transaction rollback.
- Không trả dữ liệu tenant khác.
- Không tạo event duplicate sau retry.
- Không thay đổi các occurrence ngoài phạm vi.

Negative assertion cần xác định nguồn quan sát và thời điểm. “Không thấy event ngay lập tức” chưa đủ nếu hệ thống xử lý bất đồng bộ và event có thể đến sau.

### 10.5. Kiểm tra side effect cùng trạng thái cuối

~~~typescript
await expect(
  bookingService.createBooking(overlappingRequest)
).rejects.toMatchObject({ code: "ROOM_TIME_CONFLICT" });

expect(await repository.countConfirmed("ROOM-A")).toBe(1);
expect(notificationGateway.send).not.toHaveBeenCalled();
~~~

Ví dụ này dùng repository và gateway test double. Trong test tích hợp, chọn điểm quan sát thực phù hợp. Nếu notification được xử lý bất đồng bộ, cần kiểm tra queue hoặc worker theo contract thay vì chỉ kiểm tra lời gọi đồng bộ.

## 11. Assertion cho hành vi bất đồng bộ và eventual consistency

### 11.1. Vì sao assertion async dễ sai?

Sau khi API trả response, hệ thống có thể còn xử lý:

- Queue message.
- Worker.
- External provider.
- Cache invalidation.
- Search indexing.
- Notification.

Nếu test kiểm tra ngay lập tức, nó có thể Fail dù hệ thống hoạt động đúng theo eventual consistency. Ngược lại, chờ quá lâu hoặc retry đến khi thấy giá trị mong muốn có thể che một lỗi timeout hoặc SLA.

### 11.2. Dùng bounded polling

Một cách kiểm tra là polling có giới hạn thời gian và điều kiện rõ:

~~~typescript
await waitUntil(
  async () => {
    const event = await calendarProvider.findByExternalReference(bookingId);
    return event?.status === "Confirmed";
  },
  { timeoutMs: 5000, intervalMs: 100 }
);

const event = await calendarProvider.findByExternalReference(bookingId);
expect(event).toMatchObject({
  externalReference: bookingId,
  status: "Confirmed"
});
~~~

Ví dụ là pseudocode. Hàm waitUntil cần dừng đúng timeout, báo actual cuối và không nuốt lỗi không liên quan. Thời hạn 5 giây phải đến từ contract hoặc test environment, không chọn tùy tiện.

### 11.3. Tránh sleep cố định

Sleep một khoảng thời gian cố định có thể:

- Quá ngắn trên môi trường chậm.
- Lãng phí thời gian trên môi trường nhanh.
- Làm test flaky.
- Không cho biết hệ thống đang chờ bước nào.

Ưu tiên chờ điều kiện quan sát được với timeout có giới hạn, đồng thời lưu thời gian thực tế.

### 11.4. Phân biệt eventual consistency và failure

Nếu event chưa xuất hiện ngay:

1. Kiểm tra event đã publish chưa.
2. Kiểm tra consumer đã nhận chưa.
3. Kiểm tra retry/DLQ.
4. Kiểm tra provider response.
5. So sánh thời gian thực tế với SLA.
6. Kết luận theo contract và timeout đã định.

Không tự kéo dài timeout để biến một failure theo SLA thành Pass.

## 12. Property-based và metamorphic assertions

### 12.1. Property-based assertion

Thay vì chỉ kiểm tra một output cụ thể, test có thể kiểm tra thuộc tính phải đúng với nhiều input.

Ví dụ:

- Duration không âm khi end sau start.
- Booking ID duy nhất trong phạm vi được quy định.
- Tổng số occurrence không vượt giới hạn.
- Việc tạo booking ở phòng khác không làm thay đổi trạng thái phòng hiện tại.

Property cần xuất phát từ requirement hoặc invariant đã xác nhận.

### 12.2. Metamorphic assertion

Khi khó tính expected cho mọi input, kiểm tra quan hệ giữa các lần chạy.

Ví dụ:

- Nếu đổi định dạng timezone nhưng giữ cùng instant, thời điểm booking không đổi.
- Nếu thêm một booking ở ROOM-B, kết quả truy vấn ROOM-A không đổi.
- Gửi lại request cùng idempotency key không làm tăng số booking.
- Sắp xếp input không làm thay đổi tổng kết quả nếu phép toán có tính giao hoán.

Metamorphic relation phải đúng theo semantics của sản phẩm. Không tự giả định mọi phép toán đều giao hoán hoặc mọi thứ tự đều tương đương.

### 12.3. Kiểm tra với nhiều input

~~~typescript
for (const [start, end, expected] of [
  [540, 630, 90],
  [540, 600, 60],
  [600, 660, 60]
]) {
  expect(calculateDuration(start, end)).toBe(expected);
}
~~~

Với test data lớn hoặc sinh ngẫu nhiên, lưu seed để tái hiện failure. Khi một input làm assertion Fail, thu nhỏ input (shrinking) nếu framework hỗ trợ để tìm trường hợp tối thiểu.

## 13. Assertion có ý nghĩa phải dựa trên oracle độc lập

### 13.1. Không dùng implementation làm expected của chính nó

Ví dụ sai:

~~~typescript
const actual = calculateFee(order);
const expected = calculateFee(order);
expect(actual).toBe(expected);
~~~

Nếu hàm tính phí sai, cả hai phía vẫn giống nhau.

### 13.2. Dùng test basis độc lập

Expected có thể được xác định từ:

- Công thức được phê duyệt.
- Bảng quyết định.
- Example đã duyệt.
- State model.
- Giá trị tính độc lập.
- Reference data.
- Invariant nghiệp vụ.

Ví dụ:

~~~typescript
const actual = calculateFee({
  durationMinutes: 90,
  ratePerMinute: 200
});

expect(actual).toBe(18000);
~~~

Giá trị expected phải được xác nhận theo quy tắc giá đã duyệt. Không sao chép kết quả của implementation sang expected sau khi test chạy.

### 13.3. Tránh oracle phụ thuộc cùng lỗi

Nếu test dùng cùng helper production để tạo expected và actual, cả hai có thể cùng sai. Khi có thể, dùng cách tính độc lập, bảng ví dụ chuẩn hoặc invariant.

Không nhất thiết phải nhân đôi toàn bộ implementation trong test. Mục tiêu là tránh phụ thuộc vào cùng logic đang được kiểm tra.

## 14. Thiết kế assertion ổn định, dễ đọc và dễ chẩn đoán

### 14.1. Một test nên có mục tiêu rõ

Một test có thể có nhiều assertion nếu chúng cùng hỗ trợ một hành vi. Ví dụ tạo booking cần kiểm tra response và record cuối. Nhưng tránh trộn thêm kiểm tra email, analytics và giao diện không liên quan nếu làm failure khó định vị.

### 14.2. Assertion message hữu ích

Khi framework hỗ trợ, thêm message hoặc mô tả rõ:

~~~typescript
expect(
  savedBooking.status,
  "booking should be Confirmed after a successful create request"
).toBe("Confirmed");
~~~

Thông báo nên cho biết expected, actual, ID và điều kiện liên quan mà không in dữ liệu nhạy cảm.

### 14.3. So sánh object có chọn lọc

Snapshot hoặc deep equality toàn object có thể làm test vỡ vì timestamp, generated ID hoặc field kỹ thuật không thuộc contract.

Có thể kiểm tra subset các field nghiệp vụ:

~~~typescript
expect(savedBooking).toMatchObject({
  roomId: "ROOM-A",
  status: "Confirmed",
  organizerId: "EMP-TEST-01"
});
~~~

Nếu field bị bỏ qua cũng quan trọng, phải có assertion riêng. Không dùng partial match để che mất một điều kiện bắt buộc.

### 14.4. Kiểm tra thứ tự chỉ khi contract yêu cầu

Không assertion thứ tự array hoặc event nếu contract không cam kết. Nếu thứ tự quan trọng, ghi căn cứ và kiểm tra cụ thể.

### 14.5. Test isolation

Assertion ổn định cần:

- Dữ liệu riêng cho từng test.
- Không chia sẻ mutable global state.
- Reset hoặc cleanup đúng.
- Không phụ thuộc test chạy trước.
- Kiểm soát clock/randomness nếu ảnh hưởng kết quả.
- Đồng bộ async rõ ràng.

Một assertion đúng nhưng dữ liệu bị test khác thay đổi vẫn có thể tạo kết quả không đáng tin.

## 15. Đọc và điều tra assertion failure

### 15.1. Failure report cần giúp tìm nguyên nhân

Một assertion failure tốt nên cho biết:

- Test ID và tên scenario.
- Expected và actual.
- Build/environment.
- Input và initial state.
- Entity/correlation ID.
- Assertion hoặc invariant bị vi phạm.
- Evidence và log liên quan.

Tránh message chung chung như “expected true to be false” nếu có thể cung cấp ngữ cảnh cụ thể.

### 15.2. Phân biệt test failure với test infrastructure failure

Assertion fail có thể do:

- Product defect.
- Test data sai.
- Environment unavailable.
- Oracle lỗi thời.
- Test double không đúng vai trò.
- Race condition của test harness.
- Async timeout.
- Dependency ngoài không ổn định.

Không tự động mở defect sản phẩm trước khi kiểm tra precondition, build, data và oracle.

### 15.3. Khi assertion fail

1. Giữ nguyên evidence và run metadata.
2. Đọc expected và actual.
3. Kiểm tra test basis/version.
4. Xác minh dữ liệu ban đầu.
5. Tái hiện trong điều kiện tương đương nếu an toàn.
6. Phân biệt product, test, environment và oracle issue.
7. Ghi finding hoặc defect theo quy trình.
8. Sửa assertion chỉ khi test basis thay đổi hoặc assertion sai, không chỉ để pipeline xanh.

### 15.4. Không retry để che lỗi

Retry có thể giúp phân tích flaky behavior, nhưng phải lưu lần fail ban đầu. Một test chỉ Pass ở lần thứ ba vẫn cần được đánh giá về tính ổn định và claim mà nó hỗ trợ.

## 16. Kết hợp assertion với coverage và risk

### 16.1. Coverage cho biết phạm vi thực thi

Dùng coverage để tìm:

- Module chưa được test.
- Nhánh lỗi chưa chạy.
- Condition chưa được kiểm tra.
- Code mới chưa có test.
- Test suite có vùng tập trung hoặc vùng bỏ trống.

### 16.2. Assertion review cho biết test có kiểm tra hành vi không

Review từng test:

- Claim là gì?
- Expected lấy từ đâu?
- Assertion kiểm tra field hoặc state nào?
- Nếu implementation sai theo một cách hợp lý, test có Fail không?
- Assertion có độc lập với implementation không?
- Có bỏ sót side effect hoặc negative behavior quan trọng không?

### 16.3. Mutation testing kiểm tra độ nhạy

Nếu mutation tool thay đổi điều kiện, toán tử hoặc giá trị và test vẫn Pass, hãy xem test có thiếu boundary, assertion hoặc input không.

### 16.4. Risk-based prioritization

Ưu tiên assertion và test cho:

- Quy tắc tài chính hoặc tính toán quan trọng.
- Authorization và tenant isolation.
- Dữ liệu không thể phục hồi.
- Concurrency và duplicate.
- State transition quan trọng.
- Side effect tới hệ thống ngoài.
- Hành vi có lịch sử defect.

Không cần cùng một độ sâu assertion cho mọi field hiển thị. Mức kiểm tra phải tương xứng với hậu quả nếu sai.

## 17. Bài thực hành: test đã chạy nhưng chưa chứng minh hành vi

### 17.1. Tình huống

Một test cho chức năng tạo booking:

~~~typescript
it("creates a booking", async () => {
  const response = await api.createBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });

  expect(response).toBeTruthy();
});
~~~

Coverage report cho biết hàm createBooking và nhánh roomAvailable đã được thực thi. Nhưng test chưa kiểm tra response status, booking record, event hoặc side effect.

**Nhiệm vụ:**

1. Liệt kê claim mà test hiện tại có thể và không thể hỗ trợ.
2. Viết expected result từ API contract và business rule.
3. Bổ sung assertion cho response và state cuối.
4. Thiết kế test riêng cho request chồng lấn.
5. Thêm negative assertion để bảo đảm request bị từ chối không tạo record hoặc notification.
6. Xác định assertion nào cần Mock/Spy và assertion nào cần database observation.
7. Đề xuất branch/boundary test cho điều kiện roomAvailable.
8. Nêu mutation có thể kiểm tra độ nhạy của test.
9. Ghi các giới hạn còn lại nếu Calendar Provider chưa được kiểm tra.

### 17.2. Gợi ý test sau khi cải thiện

~~~typescript
it("creates one confirmed booking for an available room", async () => {
  const response = await api.createBooking(validRequest);

  expect(response.status).toBe(201);
  expect(response.body.status).toBe("Confirmed");

  const saved = await repository.findById(response.body.bookingId);
  expect(saved).toMatchObject({
    roomId: "ROOM-A",
    status: "Confirmed"
  });
});

it("rejects an overlapping booking without side effects", async () => {
  await fixtures.createConfirmedBooking({
    roomId: "ROOM-A",
    start: "2026-05-10T09:00:00Z",
    end: "2026-05-10T10:00:00Z"
  });

  await expect(api.createBooking(overlappingRequest))
    .rejects.toMatchObject({ code: "ROOM_TIME_CONFLICT" });

  expect(await repository.countConfirmed("ROOM-A")).toBe(1);
  expect(notificationGateway.send).not.toHaveBeenCalled();
});
~~~

Đây là ví dụ khung. Trong dự án thật, API client, repository, test double và async behavior cần được cấu hình theo kiến trúc và test level. Nếu test là integration, dùng điểm quan sát thực thay vì mock phần đang muốn xác minh.

### 17.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Phân biệt execution với verification.
- Expected có nguồn độc lập.
- Assertion kiểm tra hành vi, không chỉ object tồn tại.
- Negative behavior và side effect quan trọng được kiểm tra.
- Không assertion chi tiết triển khai không thuộc contract.
- Coverage và mutation được dùng như tín hiệu bổ sung.
- Kết luận nêu đúng phạm vi test.

## 18. Mẫu hồ sơ assertion review

### 18.1. Assertion design record

~~~text
Test ID:
Claim / behavior:
Test basis / requirement:
Precondition / test data:
Action:
Expected result:
Observation source:
Assertion(s):
Negative behavior / side effects:
Known limitations:
Build / environment:
~~~

### 18.2. Assertion quality review

~~~text
Review ID:
Is the expected result independent from implementation?
Does each assertion support the test objective?
Are important state changes checked?
Are negative outcomes checked?
Are interactions asserted only when part of the contract?
Can the test pass when behavior is wrong?
Can the test fail when behavior is correct?
Are async assertions awaited and bounded?
Are test data and environment isolated?
Are failure messages actionable?
~~~

### 18.3. Coverage and mutation review

~~~text
Module / component:
Build / commit:
Line coverage:
Branch coverage:
Condition coverage:
Requirement / risk coverage:
Important uncovered branches:
Mutants killed:
Mutants survived:
Equivalent / invalid mutants excluded:
Tests to add or strengthen:
Residual risks:
Reviewer / date:
~~~

## 19. Tổng kết: thực thi tạo cơ hội kiểm tra, assertion tạo bằng chứng

Code coverage cho biết test đã đi qua dòng hoặc nhánh nào. Nó giúp tìm vùng chưa được kích hoạt, nhưng không chứng minh hành vi đúng. Assertion so sánh observation với expected dựa trên oracle; chất lượng của assertion quyết định test có thể phát hiện sai lệch mà nó được thiết kế để tìm hay không.

Hãy giữ sáu nguyên tắc:

1. **Xác định claim:** biết chính xác hành vi cần kiểm chứng.
2. **Dùng oracle độc lập:** expected đến từ requirement, contract, rule hoặc invariant có thẩm quyền.
3. **Quan sát đúng nơi:** response, state, persistence, interaction và side effect theo phạm vi.
4. **Viết assertion đủ mạnh:** kiểm tra giá trị, trạng thái, lỗi và điều không được xảy ra.
5. **Đánh giá độ nhạy:** dùng review và mutation testing để tìm test có thể xanh khi code sai.
6. **Giới hạn kết luận:** một test Pass chỉ hỗ trợ claim trong điều kiện và điểm quan sát đã xác định.

Một đoạn mã được thực thi chỉ cho biết chương trình đã đi qua một đường chạy. Một hành vi chỉ được kiểm chứng khi test có expected đáng tin, quan sát phù hợp và assertion đủ sức phân biệt kết quả đúng với kết quả sai.
