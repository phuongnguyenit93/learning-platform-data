# Chọn số ca end-to-end cần thiết cho các hành trình nghiệp vụ quan trọng

## 1. Mục tiêu của kiểm thử end-to-end

Một nền tảng học tập có thể cho học viên đăng ký khóa học qua web, thu học phí qua payment gateway, lưu Enrollment trong database và gửi xác nhận qua dịch vụ thông báo. Unit test có thể chứng minh từng quy tắc đúng; integration test có thể chứng minh repository làm việc với database; nhưng chỉ một hành trình end-to-end (E2E) mới cho thấy các thành phần được nối với nhau và tạo ra kết quả mà người dùng thực sự quan sát được.

E2E test đi qua entry point thật của ứng dụng, chẳng hạn giao diện web hoặc API, rồi xác minh kết quả cuối cùng qua giao diện hoặc contract bên ngoài. Phạm vi có thể bao gồm nhiều adapter, persistence và dịch vụ tích hợp. Một E2E test tốt trả lời câu hỏi: **một hành động nghiệp vụ quan trọng có hoàn thành đúng khi các ranh giới thực sự phối hợp hay không?**

Mục tiêu không phải biến mọi quy tắc thành E2E test. E2E test chậm hơn, tốn dữ liệu và khó chẩn đoán hơn unit/integration test. Cần chọn một tập nhỏ nhưng có giá trị cao, tập trung vào hành trình có rủi ro và tác động lớn.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt E2E test với unit, integration và contract test.
- Xác định hành trình nghiệp vụ quan trọng và rủi ro cần kiểm chứng xuyên hệ thống.
- Chọn ca thành công, ca thất bại và ca phục hồi có giá trị cao.
- Tránh nhân số E2E theo mọi tổ hợp role, dữ liệu, trình duyệt và trạng thái.
- Thiết kế E2E test ổn định với dữ liệu cô lập và assertion theo kết quả quan sát được.
- Chia bộ test thành smoke suite và bộ kiểm tra đầy đủ theo rủi ro.

## 2. E2E test đứng ở đâu trong chiến lược kiểm thử?

| Loại test | Phạm vi | Câu hỏi chính | Ví dụ |
| --- | --- | --- | --- |
| Unit | Một hàm, entity hoặc Use Case với dependency giả | Quy tắc và quyết định có đúng không? | Học viên không thể đăng ký khi khóa học đã đóng |
| Integration | Hai hay nhiều thành phần thật được tích hợp | Adapter, database hoặc transaction có hoạt động đúng không? | Repository lưu Enrollment và xử lý unique constraint |
| Contract | Hợp đồng giữa hai thành phần/service | Schema và semantics có tương thích không? | Consumer chấp nhận EnrollmentRegisteredV1 |
| End-to-end | Hành trình từ entry point đến kết quả bên ngoài | Các ranh giới phối hợp có tạo ra kết quả đúng không? | Học viên đăng ký, thanh toán và thấy Enrollment được xác nhận |

Trong Clean Architecture, E2E test không thay thế test ở từng vòng. Nó kiểm tra wiring, cấu hình, mapping và các tương tác xuyên adapter. Nếu E2E test thất bại, unit/integration test hẹp hơn giúp tìm chính xác lớp gây lỗi.

~~~mermaid
flowchart TB
  E2E["E2E: Hành trình người dùng"]
  INT["Integration: Adapter và persistence"]
  UNIT["Unit: Domain và Use Case"]
  CONTRACT["Contract: Schema giữa service"]
  E2E --> INT
  E2E --> CONTRACT
  INT --> UNIT
~~~

Hình minh họa mối quan hệ về phạm vi, không phải quy tắc rằng E2E test phải gọi trực tiếp mọi test ở dưới. Một suite cân bằng có nhiều unit test, một số integration/contract test và số lượng E2E được chọn theo rủi ro.

## 3. Bắt đầu từ hành trình nghiệp vụ, không bắt đầu từ màn hình

Một hành trình mô tả mục tiêu mà actor muốn đạt được và kết quả mà hệ thống cam kết. Ví dụ:

| Hành trình | Actor | Kết quả mong đợi |
| --- | --- | --- |
| Đăng ký khóa học | Học viên | Enrollment được xác nhận hoặc có trạng thái chờ rõ ràng |
| Hủy ghi danh | Học viên | Enrollment được hủy nếu chính sách cho phép |
| Xử lý thanh toán thất bại | Học viên và hệ thống | Không giữ khoản thu sai; chỗ được giải phóng theo chính sách |
| Giảng viên xem danh sách lớp | Giảng viên | Chỉ thấy Enrollment thuộc lớp được phân công |
| Nhân viên hỗ trợ xử lý yêu cầu | Nhân viên hỗ trợ | Thao tác đúng quyền, có audit |

Một hành trình có thể đi qua nhiều màn hình; một màn hình có thể phục vụ nhiều hành trình. Đếm số trang hoặc số endpoint không cho biết cần bao nhiêu E2E test.

### 3.1. Xác định điểm bắt đầu và kết thúc

Với mỗi hành trình, ghi rõ:

1. Actor và điểm vào: UI, public API, CLI hoặc message entry point.
2. Điều kiện đầu vào: tài khoản, tenant, dữ liệu và trạng thái ban đầu.
3. Các boundary quan trọng: controller, Use Case, repository, payment adapter, message adapter.
4. Kết quả bên ngoài: trạng thái hiển thị, response contract, dữ liệu được phép đọc hoặc side effect cần xác nhận.
5. Điều kiện kết thúc: hoàn tất, bị từ chối, đang xử lý hoặc cần can thiệp.

Không nên kiểm tra implementation detail như một private method đã chạy bao nhiêu lần. Hãy kiểm tra cam kết mà actor hoặc hệ thống tích hợp quan sát được.

## 4. Chọn ca theo rủi ro và giá trị bằng chứng

Không có một con số E2E đúng cho mọi sản phẩm. Số ca phụ thuộc vào số hành trình quan trọng, số boundary khác biệt và hậu quả nếu tích hợp sai.

Đánh giá mỗi hành trình theo các câu hỏi:

- **Tác động:** nếu lỗi, có mất tiền, mất dữ liệu, lộ dữ liệu hoặc chặn hoạt động cốt lõi không?
- **Khả năng xảy ra:** luồng có thường dùng, nhiều trạng thái hoặc phụ thuộc dịch vụ không ổn định không?
- **Độ phức tạp boundary:** có đi qua nhiều service, queue, transaction hoặc authentication không?
- **Khả năng phát hiện:** lỗi có được unit/integration test bắt chắc chắn chưa, hay chỉ lộ ra khi ghép hệ thống?
- **Khả năng phục hồi:** duplicate request, timeout hoặc retry có thể tạo side effect trùng không?

Có thể chấm Impact, Likelihood và Integration uncertainty theo thang thấp/vừa/cao để xếp thứ tự. Không cần tạo một công thức điểm giả chính xác; mục đích là buộc nhóm giải thích vì sao một hành trình cần E2E test.

### 4.1. Ma trận lựa chọn minh họa

| Hành trình/nhánh | Tác động | Rủi ro tích hợp | E2E ưu tiên |
| --- | --- | --- | --- |
| Đăng ký và xác nhận thành công | Cao | Nhiều boundary | Có |
| Thanh toán bị từ chối và giải phóng chỗ | Cao | Payment + reservation | Có |
| Gửi lại cùng yêu cầu đăng ký | Cao | Idempotency + persistence | Có nếu duplicate có thể gây charge/Enrollment trùng |
| Hiển thị nhãn trạng thái phụ | Thấp | Một presenter | Thường đủ unit/presenter test |
| Mọi tổ hợp màu sắc và kích thước màn hình | Thấp đến vừa | UI rendering | Chọn visual/component test; không nhân E2E |
| Mọi mã lỗi của repository | Tùy trường hợp | Persistence | Ưu tiên integration test; chỉ E2E khi ảnh hưởng hành trình trọng yếu |

## 5. Một bộ E2E nhỏ cho hành trình đăng ký khóa học

Với hệ thống ví dụ, một bộ khởi đầu có thể gồm:

| ID | Kịch bản | Bằng chứng cần có |
| --- | --- | --- |
| E2E-01 | Học viên đăng ký khóa học còn chỗ và thanh toán thành công | UI/API trả trạng thái phù hợp; Enrollment tồn tại và được xác nhận |
| E2E-02 | Payment bị từ chối | Người dùng thấy thông báo phù hợp; Enrollment không được xác nhận; reservation được giải phóng |
| E2E-03 | Gửi lặp cùng ý định đăng ký | Không tạo hai Enrollment hoặc hai lần capture; trả lại kết quả nhất quán |
| E2E-04 | Người dùng tenant khác cố truy cập Enrollment | Bị từ chối; không lộ dữ liệu hoặc tạo side effect |
| E2E-05 | Payment provider timeout sau khi nhận yêu cầu | Workflow hiển thị đang xử lý/đối soát; retry không tạo khoản thu trùng |

Đây là ví dụ lựa chọn, không phải quota. Nếu idempotency đã được chứng minh đầy đủ bằng integration test và payment sandbox không mô phỏng được timeout đáng tin cậy, E2E-05 có thể được thay bằng test ở boundary phù hợp. Nếu thanh toán không nằm trong hành trình sản phẩm, không cần giữ các ca payment chỉ vì bảng có chúng.

### 5.1. Không nhân test theo mọi tổ hợp

Giả sử có 3 role, 4 trạng thái Enrollment, 3 loại payment và 2 trình duyệt. Chạy mọi tổ hợp tạo 72 E2E case trước khi xét tenant, locale và network. Phần lớn tổ hợp có thể kiểm tra hiệu quả hơn bằng unit, integration, authorization matrix hoặc component test.

Chỉ thêm E2E case khi tổ hợp đó tạo ra một đường tích hợp hoặc rủi ro mới. Ví dụ:

- Học viên và nhân viên hỗ trợ đi qua adapter khác nhau, có thể cần một ca cho mỗi capability quan trọng.
- Hai trình duyệt không tạo khác biệt về hành vi server, không nhất thiết cần chạy toàn bộ E2E trên cả hai.
- Các quy tắc chuyển trạng thái nên được bao phủ rộng bằng unit test; E2E chỉ chọn các trạng thái có nguy cơ lỗi khi ghép boundary.

## 6. Ví dụ E2E với Playwright

Test nên chạy trên môi trường kiểm thử có dữ liệu cô lập và payment sandbox/test double được kiểm soát. Không phụ thuộc dịch vụ thanh toán production hoặc dữ liệu thật.

Ví dụ fixture tạo tenant, learner và course riêng cho test:

~~~ts
// tests/e2e/fixtures.ts
import { test as base, expect } from "@playwright/test";

type EnrollmentFixture = {
  learner: { email: string; password: string };
  courseId: string;
};

export const test = base.extend<{
  enrollmentFixture: EnrollmentFixture;
}>({
  enrollmentFixture: async ({ request }, use) => {
    const response = await request.post("/__test__/fixtures/enrollment", {
      data: {
        courseCapacity: 2,
        paymentMode: "APPROVE",
      },
    });
    expect(response.ok()).toBeTruthy();
    const fixture = await response.json();

    await use({
      learner: fixture.learner,
      courseId: fixture.courseId,
    });

    await request.delete("/__test__/fixtures/" + fixture.fixtureId);
  },
});

export { expect };
~~~

Endpoint fixture chỉ được bật trong môi trường test, được bảo vệ và không được triển khai công khai. Một lựa chọn khác là seed dữ liệu qua test support service hoặc API quản trị riêng.

Ca đăng ký thành công:

~~~ts
// tests/e2e/registration.spec.ts
import { test, expect } from "./fixtures";

test("học viên đăng ký và thấy Enrollment được xác nhận", async ({
  page,
  enrollmentFixture,
}) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(enrollmentFixture.learner.email);
  await page.getByLabel("Mật khẩu").fill(enrollmentFixture.learner.password);
  await page.getByRole("button", { name: "Đăng nhập" }).click();

  await page.goto("/courses/" + enrollmentFixture.courseId);
  await page.getByRole("button", { name: "Đăng ký khóa học" }).click();
  await page.getByRole("button", { name: "Xác nhận thanh toán" }).click();

  await expect(
    page.getByRole("status"),
  ).toContainText("Đăng ký thành công");
  await expect(
    page.getByText("Đã xác nhận", { exact: true }),
  ).toBeVisible();
});
~~~

Các locator theo role/label phản ánh giao diện người dùng và bền hơn selector CSS phụ thuộc cấu trúc DOM. Test chờ assertion theo trạng thái; không chèn sleep cố định để hy vọng hệ thống đã xử lý xong.

### 6.1. Kiểm tra side effect quan trọng

Chỉ thấy thông báo thành công chưa chắc chứng minh payment/Enrollment đã được ghi đúng. Với hành trình có tiền hoặc dữ liệu quan trọng, có thể xác minh bằng test support API chỉ đọc:

~~~ts
const stateResponse = await request.get(
  "/__test__/enrollments/by-course/" + enrollmentFixture.courseId,
);
expect(stateResponse.ok()).toBeTruthy();

const state = await stateResponse.json();
expect(state.enrollments).toHaveLength(1);
expect(state.enrollments[0].status).toBe("CONFIRMED");
expect(state.payment.captureCount).toBe(1);
~~~

Endpoint kiểm tra phải đọc trạng thái thực của ứng dụng, không được thay thế hoặc giả lập chính hành vi mà E2E đang cần chứng minh. Nếu test chỉ cần xác minh contract bên ngoài, không cần truy vấn database trực tiếp từ test.

## 7. Giữ E2E test ổn định và có thể chẩn đoán

E2E test dễ flaky vì network, thời gian, dữ liệu dùng chung và dịch vụ bên ngoài. Các nguyên tắc sau giúp giảm lỗi ngẫu nhiên:

1. **Dữ liệu cô lập:** mỗi test có learner, tenant, course và idempotency key riêng.
2. **Không phụ thuộc thứ tự:** test có thể chạy riêng hoặc song song mà không dùng chung trạng thái.
3. **Chờ điều kiện, không chờ thời gian:** dùng auto-wait và assertion theo trạng thái.
4. **Kiểm soát dependency:** dùng sandbox hoặc test service có kịch bản xác định cho payment, email và provider bên ngoài.
5. **Dọn dữ liệu an toàn:** cleanup theo fixture/test ID; không xóa dữ liệu dùng chung.
6. **Giữ bằng chứng:** lưu trace, screenshot, network log và correlation ID khi thất bại.
7. **Không retry che lỗi:** retry test chỉ để xác định flaky rate; không biến lần chạy thứ hai thành PASS mà bỏ qua lần đầu.

Không mock mọi adapter trong E2E. Nếu thay repository, controller hoặc payment adapter bằng mock, test có thể chỉ kiểm tra một luồng giả. Tuy nhiên, cũng không nên phụ thuộc hệ thống bên thứ ba không kiểm soát được; hãy chọn sandbox/test environment cho đúng boundary cần chứng minh.

## 8. Chia bộ E2E theo thời điểm chạy

| Suite | Nội dung | Thời điểm |
| --- | --- | --- |
| Smoke | Một vài hành trình quan trọng nhất, chạy nhanh và ổn định | Mỗi pull request/deploy |
| Critical journey | Nhánh thành công và failure path có tác động lớn | CI chính hoặc trước release |
| Extended | Browser/device, biến thể ít gặp, workflow bất đồng bộ dài | Nightly hoặc lịch định kỳ |
| Production synthetic | Hành trình an toàn với tài khoản/dữ liệu được kiểm soát | Sau deploy hoặc theo lịch |

Smoke suite không thay thế bộ kiểm thử đầy đủ. Nó chỉ phát hiện sớm lỗi nghiêm trọng ở đường đi cốt lõi. Extended suite có thể chậm hơn nhưng phải có chủ sở hữu và được chạy đủ thường xuyên để không trở thành bộ test bị bỏ quên.

## 9. Khi nào một nhánh cần E2E riêng?

Tạo một E2E case riêng khi có ít nhất một khác biệt có ý nghĩa:

- Entry point hoặc authentication path khác.
- Boundary/service khác với rủi ro tích hợp riêng.
- Side effect không thể đảo ngược hoặc hậu quả lớn.
- Một failure mode có thể làm dữ liệu hoặc tiền không nhất quán.
- Một quyền truy cập có nguy cơ lộ dữ liệu giữa người dùng/tenant.
- Một workflow bất đồng bộ có trạng thái trung gian và phục hồi riêng.

Nếu chỉ khác dữ liệu đầu vào nhưng cùng đi qua một đường tích hợp, hãy parameterize một test hoặc bao phủ bằng unit test thay vì tạo nhiều E2E gần như giống nhau.

## 10. Đọc kết quả E2E và tìm lỗi đúng lớp

Khi E2E thất bại, phân loại trước khi sửa:

| Triệu chứng | Nơi cần kiểm tra tiếp |
| --- | --- |
| Không đăng nhập được | Authentication adapter, session/cookie, test identity |
| UI không gửi đúng input | Controller/form mapping và client validation |
| HTTP response sai nhưng Use Case unit test đúng | Inbound adapter, presenter hoặc error mapper |
| Dữ liệu không được lưu | Repository adapter, transaction và database |
| Payment được gọi sai hoặc nhiều lần | Gateway adapter, idempotency và workflow |
| Event không đến consumer | Outbox dispatcher, broker contract và consumer |
| Test chỉ thất bại khi chạy song song | Fixture isolation, shared state và cleanup |

E2E test cho biết hành trình bị hỏng; nó không luôn chỉ ra nguyên nhân. Dùng unit/integration test hiện có để khoanh vùng. Nếu một lỗi chỉ có thể tái hiện xuyên nhiều boundary, bổ sung một test hẹp hơn ở integration layer sau khi đã hiểu nguyên nhân.

## 11. Những lỗi thiết kế thường gặp

- **Một E2E cho mọi tổ hợp:** suite quá chậm và nhiều test trùng lặp.
- **Chỉ test happy path:** không phát hiện mất tiền, duplicate side effect hoặc quyền sai.
- **Dùng E2E để kiểm tra mọi business rule:** test khó chẩn đoán; chuyển phần lớn tổ hợp về unit test.
- **Mock tất cả dependency:** không còn chứng minh tích hợp thật.
- **Gọi dịch vụ production:** test không xác định, có thể tạo giao dịch thật.
- **Dùng dữ liệu dùng chung:** test phụ thuộc thứ tự và dễ flaky.
- **Sleep cố định:** chậm nhưng vẫn có thể race condition.
- **Chỉ assert HTTP 200:** không chứng minh trạng thái nghiệp vụ hoặc side effect đúng.
- **Retry test cho đến khi xanh:** che giấu độ không ổn định.
- **Không có trace/correlation ID:** khó tìm lỗi qua nhiều service.

## 12. Checklist chọn và review số lượng E2E

- [ ] Đã liệt kê các hành trình nghiệp vụ quan trọng theo actor và kết quả.
- [ ] Mỗi E2E có lý do rõ ràng về tác động/rủi ro tích hợp.
- [ ] Có đường thành công cho các hành trình cốt lõi.
- [ ] Có failure/recovery case cho side effect có hậu quả lớn.
- [ ] Đã ưu tiên unit/integration/contract test cho tổ hợp ít rủi ro.
- [ ] Không tạo E2E riêng cho mọi field, trạng thái hoặc role nếu đường đi không khác.
- [ ] Test đi qua entry point và adapter thật cần kiểm chứng.
- [ ] Dependency bên ngoài chạy trong sandbox/test environment có kiểm soát.
- [ ] Dữ liệu và tenant được cô lập; test chạy độc lập và song song an toàn.
- [ ] Assertion kiểm tra kết quả bên ngoài và side effect quan trọng.
- [ ] Có smoke suite và lịch chạy extended suite.
- [ ] Khi test thất bại có trace, screenshot/log và correlation ID.
- [ ] Flaky test được xử lý tận gốc, không che bằng retry.

## 13. Bài tập thực hành

Một nền tảng có các hành trình đăng ký khóa học, hủy ghi danh, xem điểm và xuất danh sách lớp. Nhóm hiện có 80 E2E test, nhiều test chỉ khác dữ liệu hoặc trạng thái nhỏ; CI mất 40 phút và thường flaky.

**Yêu cầu:**

1. Xếp hạng bốn hành trình theo tác động, khả năng xảy ra và rủi ro boundary.
2. Chọn một happy path cho mỗi hành trình thật sự quan trọng.
3. Chọn failure/recovery path có hậu quả lớn như payment timeout, duplicate submit hoặc cross-tenant access.
4. Chuyển các tổ hợp business rule thuần sang unit test; chuyển persistence/provider mapping sang integration/contract test.
5. Gộp các E2E chỉ khác dữ liệu thành parameterized test nếu cùng một contract.
6. Thiết kế smoke suite chạy trên pull request và extended suite chạy định kỳ.
7. Viết một Playwright test dùng fixture riêng, locator theo role và assertion theo trạng thái.
8. Định nghĩa bằng chứng cần thu khi E2E thất bại và cách phân loại lỗi theo boundary.

**Gợi ý tự đánh giá:** mỗi E2E cần chứng minh một rủi ro xuyên boundary cụ thể. Số test giảm không phải mục tiêu độc lập; mục tiêu là bỏ trùng lặp mà vẫn giữ bằng chứng cho các hành trình có hậu quả lớn.

## 14. Tổng kết

Số ca E2E cần thiết được quyết định bởi **hành trình nghiệp vụ quan trọng và rủi ro tích hợp**, không bởi số màn hình, số endpoint hay một tỷ lệ cố định. Hãy giữ E2E cho đường thành công cốt lõi và các failure/recovery path có hậu quả lớn; dùng unit, integration và contract test để bao phủ sâu các quy tắc và tổ hợp còn lại.

Một bộ E2E nhỏ có giá trị khi chạy qua entry point thật, kiểm tra kết quả người dùng quan sát được, xác minh side effect quan trọng và có dữ liệu cô lập. Kết hợp smoke/extended suite, trace và phân loại lỗi theo boundary giúp nhóm giữ tốc độ CI mà vẫn có bằng chứng đáng tin cho các hành trình thiết yếu trong Clean Architecture.
