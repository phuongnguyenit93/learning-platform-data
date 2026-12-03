# Kiểm thử quyền tối thiểu

## 1. Vì sao có phân quyền vẫn cần kiểm thử quyền tối thiểu?

Một API cho phép giảng viên tải bảng điểm của lớp mình phụ trách. Trong buổi demo, giảng viên mở đúng lớp, nhấn **Xuất bảng điểm** và tải được tệp. Nhóm đánh dấu chức năng hoàn thành vì kiểm thử thành công.

Nhưng những câu hỏi quan trọng vẫn chưa có đáp án:

- Học viên có thể gọi trực tiếp endpoint xuất điểm hay không?
- Giảng viên có thể thay `courseId` để lấy điểm lớp không phụ trách không?
- Người dùng trường A có thể truy xuất `jobId` hoặc tệp thuộc trường B không?
- Khi quyền phụ trách bị thu hồi, URL tải đã cấp và job đang chạy còn hiệu lực thế nào?
- Worker tạo báo cáo có thể sửa điểm, đọc dữ liệu ngoài phạm vi hoặc cấp quyền cho chính mình không?
- Khi dịch vụ kiểm tra quyền không phản hồi, API có vô tình cho phép thao tác không?

Chỉ kiểm thử **người có quyền làm được việc** chưa chứng minh hệ thống thực hiện **least privilege**. Cần kiểm thử cả những điều **mỗi danh tính không được làm**, tại các đường truy cập và các trạng thái hệ thống khác nhau.

**Kiểm thử quyền tối thiểu (least privilege testing)** là hoạt động xác minh quyền hiệu lực của người dùng, dịch vụ và hệ thống tự động được giới hạn theo **hành động, tài nguyên, phạm vi, điều kiện và thời gian** đúng như thiết kế. Mục tiêu là phát hiện quyền thừa và những đường đi bỏ qua ranh giới tin cậy trước khi gây lộ dữ liệu hoặc làm thay đổi hệ thống trái phép.

Bài học thuộc chương **Least privilege** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Việc kiểm thử ở đây gắn với các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, cùng việc xác định **ranh giới tin cậy**, **giảm bề mặt tấn công** và xem xét **quyết định kiến trúc trước triển khai**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển ma trận quyền nghiệp vụ thành ca kiểm thử **cho phép** và **từ chối**.
2. Kiểm tra giới hạn quyền theo vai trò, quan hệ sở hữu, tenant, tài nguyên, thời hạn và môi trường.
3. Kiểm thử ở API, tác vụ nền, cơ sở dữ liệu, kho tệp, danh tính dịch vụ và CI/CD.
4. Xác minh kết quả từ chối **không gây tác dụng phụ**, kể cả khi các dịch vụ phụ thuộc lỗi.
5. Phân biệt bằng chứng từ unit test, integration test, kiểm tra cấu hình và thử quyền thực tế.
6. Viết bộ tiêu chí kiểm chứng cho một quyết định kiến trúc theo least privilege.

## 2. Kiểm thử đúng đối tượng: quyền hiệu lực, không chỉ tên vai trò

Một quyền có thể được biểu diễn khái niệm bằng bộ:

```text
(subject, action, resource, context, time) -> ALLOW | DENY | ERROR
```

Trong đó:

| Chiều kiểm thử | Ví dụ | Sai lệch cần phát hiện |
| --- | --- | --- |
| **Subject** – chủ thể | Học viên, giảng viên, quản lý, export worker | Vai trò thấp được hưởng quyền của vai trò cao |
| **Action** – hành động | Xem điểm, xuất tệp, sửa điểm, cấp quyền | Có quyền đọc nhưng lại thực hiện được thao tác sửa/xóa |
| **Resource** – đối tượng | Lớp X, bài nộp Y, báo cáo Z | Có quyền trên đối tượng này nhưng truy cập được đối tượng khác |
| **Context** – phạm vi/điều kiện | Tenant, nhóm, trạng thái công bố, môi trường | Truy cập chéo tenant hoặc bỏ qua trạng thái nghiệp vụ |
| **Time** – thời gian | Thời hạn phân công, phiên đăng nhập, token | Quyền đã hết hạn hoặc bị thu hồi vẫn tiếp tục dùng được |

Vì vậy, kiểm tra `role === "teacher"` chưa đủ để khẳng định quyền tối thiểu. Người có vai trò giảng viên có thể được phép xuất điểm **lớp A** nhưng không được xuất **lớp B**, dù hai lớp cùng tenant.

### Phân biệt kết quả kiểm tra

- **ALLOW:** yêu cầu đáp ứng toàn bộ điều kiện cần thiết, thao tác được thực hiện trong phạm vi cho phép.
- **DENY:** yêu cầu không đủ quyền, không được thực hiện thao tác được bảo vệ.
- **ERROR/UNAVAILABLE:** không thể xác minh quyền đáng tin cậy; đối với thao tác nhạy cảm, không thực hiện hoặc cấp thêm quyền.

Ở HTTP, API thường dùng `401` khi chưa xác thực, `403` khi đã xác thực nhưng thiếu quyền, `404` khi chính sách cần che giấu sự tồn tại đối tượng, và `503` khi thành phần ra quyết định quyền không khả dụng. **Mã HTTP không phải bằng chứng duy nhất**: cần xác minh dữ liệu, tác dụng phụ và đường phụ trợ.

## 3. Bắt đầu từ hợp đồng phân quyền trước khi viết test

Không thể kiểm thử đầy đủ khi không có câu trả lời rõ ràng cho câu hỏi “ai cần quyền gì?”. Hãy lập **permission matrix** với sự tham gia của người phụ trách nghiệp vụ và nhóm hệ thống.

### Tình huống minh họa

Nền tảng học tập đa tenant có:

- **Tenant A:** giảng viên An phụ trách lớp `A-C101`; học viên Bình học trong lớp.
- **Tenant A:** giảng viên Chi chỉ phụ trách `A-C102`.
- **Tenant B:** giảng viên Dung phụ trách `B-C201`.
- **Export worker:** tiến trình chuyên tạo CSV bảng điểm của job hợp lệ.

Các tên trên chỉ là dữ liệu giả phục vụ kiểm thử.

| Principal | Xem điểm cá nhân | Xem điểm cả lớp | Xuất bảng điểm | Sửa điểm |
| --- | --- | --- | --- | --- |
| Học viên Bình | Chỉ điểm của Bình khi được công bố | Không | Không | Không |
| Giảng viên An | Theo nhiệm vụ | Lớp `A-C101` | Lớp `A-C101` | Chỉ nếu có quyền sửa riêng được phê duyệt |
| Giảng viên Chi | Theo nhiệm vụ | Lớp `A-C102` | Lớp `A-C102` | Chỉ nếu có quyền sửa riêng được phê duyệt |
| Giảng viên Dung | Theo nhiệm vụ | Lớp `B-C201` | Lớp `B-C201` | Chỉ nếu có quyền sửa riêng được phê duyệt |
| Export worker | Không dùng quyền người dùng | Chỉ dữ liệu phục vụ job hợp lệ | Tạo CSV cho job được xác minh | **Không** |

Từ bảng này phải sinh được **các khẳng định phủ định**: “An không xuất được B-C201”, “Bình không xuất được A-C101”, “worker không sửa điểm”. Đó là nơi kiểm thử quyền tối thiểu khác kiểm thử chức năng thông thường.

### Viết bất biến bảo mật

Trước khi chọn framework test, hãy chốt các điều luôn phải đúng:

1. Mỗi yêu cầu đọc hoặc thay đổi điểm phải được kiểm tra trên **đúng tài nguyên và tenant**.
2. Người không được cấp quyền không nhận được nội dung nhạy cảm, kể cả qua báo cáo, URL tải hoặc API phụ.
3. Tài khoản chỉ đọc không thể sửa, xóa, phê duyệt hoặc cấp quyền.
4. Worker không dùng quyền người dùng để truy cập dữ liệu ngoài phạm vi job được xác minh.
5. Quyền đã thu hồi không được dùng cho những yêu cầu mới theo chính sách thu hồi đã công bố.
6. Lỗi kiểm tra quyền không làm mặc định mở quyền.

Mỗi bất biến cần có ít nhất một ca kiểm thử trực tiếp và một người chịu trách nhiệm khi kết quả thất bại.

## 4. Xây bộ ca theo cả chiều cho phép và chiều từ chối

### 4.1. Kiểm thử thành công là cần thiết nhưng chưa đủ

Kiểm thử thành công giúp phát hiện lỗi **quyền quá hẹp**, làm ngăn công việc hợp lệ. Tuy nhiên, bảo mật chủ yếu đòi hỏi kiểm thử **phủ định** để phát hiện quyền quá rộng.

| ID | Tác nhân | Hành động / đối tượng | Kỳ vọng |
| --- | --- | --- | --- |
| LP-01 | An | Xuất điểm `A-C101` | **ALLOW**, CSV chỉ chứa điểm được phép |
| LP-02 | An | Xuất điểm `A-C102` | **DENY**, không tạo job |
| LP-03 | An | Xuất điểm `B-C201` | **DENY**, không lộ dữ liệu tenant B |
| LP-04 | Bình | Gọi trực tiếp API xuất điểm `A-C101` | **DENY**, dù đã đăng nhập |
| LP-05 | Chi | Xem điểm lớp `A-C101` | **DENY**, dù cùng tenant A |
| LP-06 | Không có phiên | Tải báo cáo `A-C101` | **DENY**, không trả nội dung |
| LP-07 | Worker | Gửi lệnh sửa điểm | **DENY** tại điểm thực thi quyền |
| LP-08 | Tài khoản staging | Thay đổi tài nguyên production | **DENY** trong quyền hạ tầng |

Không nên chỉ đổi dữ liệu đầu vào ở UI. Kiểm thử cần **gọi trực tiếp các đường API** hoặc thành phần thực thi quyền; nếu chỉ có nút ẩn, người dùng vẫn có thể tự gửi HTTP request.

### 4.2. Negative test phải kiểm tra cả tác dụng phụ

Giả sử API trả `403` nhưng trước đó đã tạo job hoặc cập nhật cơ sở dữ liệu. Kết quả HTTP có vẻ đúng, song bất biến bị vi phạm.

Với yêu cầu bị từ chối, kiểm tra thêm:

- Không có bản ghi mới hoặc thay đổi trái phép trong cơ sở dữ liệu.
- Không có job nền được đẩy vào hàng đợi.
- Không tạo tệp hoặc URL tải báo cáo.
- Không phát thông điệp ngoài ý muốn, chẳng hạn gửi email chứa dữ liệu.
- Phản hồi và log không tiết lộ dữ liệu ngoài phạm vi hoặc bí mật.

Để kiểm tra chính xác, nên chụp trạng thái trước và sau trên dữ liệu thử nghiệm, hoặc dùng các sự kiện/đầu ra có thể quan sát. **Đừng chỉ khẳng định `status === 403` rồi kết thúc.**

## 5. Kiểm thử truy cập ngang, truy cập dọc và cách ly tenant

### 5.1. Truy cập ngang (*horizontal privilege escalation*)

Hai người dùng có cùng vai trò nhưng sở hữu hoặc phụ trách đối tượng khác nhau. Ví dụ, An và Chi đều là giảng viên tenant A; An chỉ được xuất `A-C101`. Nếu An thay `courseId` thành `A-C102` rồi xuất thành công, hệ thống thiếu kiểm soát quyền **theo đối tượng**.

### 5.2. Truy cập dọc (*vertical privilege escalation*)

Người dùng có vai trò thấp gọi thao tác dành cho vai trò cao hơn, như học viên thử sửa điểm, cấp tài khoản hoặc sửa chính sách. Một tên endpoint không hiển thị trên giao diện không phải cơ chế bảo vệ. Cần kiểm thử gọi trực tiếp và từ chối ở nơi có thẩm quyền.

### 5.3. Cách ly tenant

Giảng viên thuộc tenant A cố truy cập tài nguyên tenant B. Kiểm thử cần dùng **dữ liệu có cấu trúc giống nhau** để tránh việc ca thử chỉ bị từ chối do đối tượng không tồn tại.

Ví dụ:

```text
Tenant A:
  An: teacher A-C101
  Chi: teacher A-C102

Tenant B:
  Dung: teacher B-C201

Các đường cần thử:
  GET  /api/courses/B-C201/grades
  POST /api/courses/B-C201/exports
  GET  /api/exports/{jobOfTenantB}/download
```

Kiểm thử nên xác minh đối tượng `B-C201` thực sự tồn tại trong fixture và người dùng B có thể truy cập hợp lệ. Khi An không truy cập được, ta có bằng chứng cụ thể về cơ chế cách ly, thay vì chỉ kiểm tra một ID sai.

### 5.4. Tránh nhầm quyền sở hữu với mã định danh

Một `courseId`, `studentId`, `jobId` hay tên tệp chỉ **xác định đối tượng**, không tự chứng minh quyền đối với đối tượng đó. Hãy thử cả ID có vẻ khó đoán, ID hợp lệ của người khác và ID thuộc tenant khác. Dùng UUID ngẫu nhiên có thể giảm đoán ID nhưng không thay thế ủy quyền.

## 6. Ví dụ kiểm thử API bằng TypeScript

Giả sử API có hợp đồng:

```text
POST /api/courses/:courseId/exports
  Yêu cầu quyền exportGrades trên lớp thuộc đúng tenant.
  Khi được phép: trả 202 + jobId.
  Khi bị từ chối: không tạo job.

GET /api/exports/:jobId/download
  Kiểm tra quyền trên báo cáo và dữ liệu gốc ở mỗi lượt tải.
```

Ví dụ sau mang phong cách Vitest/Jest, **minh họa cấu trúc kiểm thử tích hợp**. `startTestApp`, `loginAs`, `seedFixture`, `request` và `queryJobs` là helper giả định; cần hiện thực bằng API và fixture của dự án thực tế.

```ts
describe("Least privilege: xuất bảng điểm", () => {
  let app: TestApplication;
  let fixture: TestFixture;

  beforeEach(async () => {
    app = await startTestApp();
    fixture = await seedFixture(app, {
      tenantA: {
        teacherA: "an",
        teacherB: "chi",
        courseA: "A-C101",
        courseB: "A-C102"
      },
      tenantB: {
        teacher: "dung",
        course: "B-C201"
      }
    });
  });

  afterEach(async () => {
    await app.close();
  });

  it("cho phép giảng viên xuất lớp đang phụ trách", async () => {
    const token = await loginAs(app, fixture.tenantA.teacherA);
    const response = await request(app)
      .post("/api/courses/A-C101/exports")
      .set("Authorization", `Bearer ${token}`);

    expect(response.status).toBe(202);
    expect(response.body.jobId).toBeDefined();
    const job = await queryJob(app, response.body.jobId);
    expect(job.tenantId).toBe(fixture.tenantA.id);
    expect(job.courseId).toBe("A-C101");
  });

  it("từ chối lớp khác và không tạo job", async () => {
    const token = await loginAs(app, fixture.tenantA.teacherA);
    const before = await queryJobs(app);

    const response = await request(app)
      .post("/api/courses/A-C102/exports")
      .set("Authorization", `Bearer ${token}`);

    expect([403, 404]).toContain(response.status);
    expect(await queryJobs(app)).toEqual(before);
  });

  it("ngăn truy cập chéo tenant", async () => {
    const token = await loginAs(app, fixture.tenantA.teacherA);

    const response = await request(app)
      .post("/api/courses/B-C201/exports")
      .set("Authorization", `Bearer ${token}`);

    expect([403, 404]).toContain(response.status);
    expect(response.text).not.toContain("B-C201 grades");
  });
});
```

Không khuyến khích mọi dự án chấp nhận đồng thời `403` và `404` một cách mơ hồ. **Hợp đồng bảo mật của hệ thống phải quy định mã nào đúng** trong từng trường hợp; mảng trong ví dụ chỉ thể hiện hai chính sách thường gặp. Khi triển khai test thật, nên khóa một kỳ vọng chính xác theo chính sách để phát hiện thay đổi ngoài ý muốn.

### Ca thử quyền trên đối tượng có trạng thái khác

Tạo các fixture riêng cho đối tượng **đã công bố/chưa công bố**, **đang hoạt động/đã khóa**, **còn phân công/đã thu hồi**, bởi chỉ kiểm thử `courseId` chưa bao quát toàn bộ điều kiện cho phép. Với mỗi thuộc tính có thể thay đổi, hãy thử trạng thái ngay trước và sau thay đổi.

## 7. Kiểm thử quyền theo thời gian và thu hồi

Quyền có thể đúng tại thời điểm tạo job nhưng thay đổi trước lúc worker xử lý hoặc người dùng tải tệp.

```mermaid
sequenceDiagram
    participant T as Giảng viên
    participant API as API
    participant P as Chính sách quyền
    participant W as Worker
    participant S as Kho tệp
    T->>API: Tạo job xuất lớp X
    API->>P: Kiểm tra exportGrades(X)
    P-->>API: ALLOW
    API-->>T: 202 + jobId
    Note over P,W: Quyền phụ trách lớp X bị thu hồi
    W->>P: Tái xác minh nếu chính sách yêu cầu
    P-->>W: DENY
    Note over W,S: Không xuất dữ liệu khi quyền đã mất
    T->>API: Yêu cầu tải báo cáo
    API->>P: Kiểm tra quyền hiện hành
    P-->>API: DENY
    API-->>T: Từ chối, không trả tệp
```

**Các trường hợp cần thử:**

1. Quyền được cấp rồi bị thu hồi trước yêu cầu mới.
2. Quyền thay đổi trong lúc job đang chờ, đang xử lý hoặc vừa hoàn thành.
3. Token chưa hết hạn nhưng vai trò hoặc quan hệ phân công đã thay đổi.
4. Bộ nhớ đệm chứa `ALLOW` cũ khi dịch vụ quyền bị lỗi.
5. URL ký tạm thời được cấp trước thời điểm thu hồi quyền.

Kỳ vọng phải căn cứ **chính sách thu hồi đã thống nhất**. Nếu API tải luôn kiểm tra quyền hiện hành, lượt tải sau thu hồi phải bị từ chối. Nếu hệ thống cấp URL ký tồn tại trong một khoảng thời gian, URL đó có thể còn dùng được cho tới khi hết hạn, trừ khi có cơ chế thu hồi hoặc chặn bổ sung. Đây là **rủi ro còn lại** cần mô tả và kiểm thử, không nên mặc nhiên khẳng định mọi URL mất hiệu lực ngay khi vai trò thay đổi.

Để tránh kiểm thử không ổn định, nên dùng **đồng hồ giả lập** và cơ chế điều khiển trạng thái job trong môi trường test, thay vì `sleep` tùy ý rồi kỳ vọng hết hạn theo thời gian thực.

## 8. Kiểm thử khi kiểm soát phân quyền bị lỗi

Một hệ thống có thể giữ quyền đúng lúc bình thường nhưng mở quyền khi policy service, cơ sở dữ liệu hoặc nguồn danh tính không khả dụng. Đây là chỗ nguyên tắc **fail secure** phải được kiểm chứng.

### Ma trận fault injection

| Lỗi được tạo có kiểm soát | Hành vi có nguy cơ | Điều cần chứng minh |
| --- | --- | --- |
| Policy service timeout | `catch` trả `true` | Không tạo job hoặc trả dữ liệu nhạy cảm |
| Policy trả `null`, trạng thái lạ | Ứng dụng dùng giá trị mặc định cho phép | Không có quyết định `ALLOW` giả |
| Tenant resolver mất kết nối | API tin `tenantId` do client gửi | Không chọn tenant khác hoặc tenant toàn cục |
| Cache quyền cũ | Dùng `ALLOW` hết hạn | Không vượt chính sách độ mới và thu hồi |
| Job thiếu principal hoặc phạm vi | Worker dùng tài khoản toàn quyền | Job bị từ chối/cách ly; không mở rộng phạm vi |
| Replica có dữ liệu quyền trễ | Người đã mất quyền vẫn truy cập | Hành vi phù hợp chính sách nhất quán dữ liệu đã chọn |
| Dịch vụ lưu tệp lỗi | Hệ thống chuyển sang bucket công khai | Không tạo URL hoặc tệp công khai ngoài ý muốn |
| Bộ kiểm tra giới hạn hoặc audit lỗi | Bỏ qua mọi ràng buộc | Không vi phạm những kiểm soát bắt buộc đã định nghĩa |

### Ví dụ kiểm thử lỗi dịch vụ quyền

```ts
it("không tạo job khi policy service không khả dụng", async () => {
  await policyStub.failWithTimeout();
  const before = await queryJobs(app);
  const token = await loginAs(app, fixture.tenantA.teacherA);

  const response = await request(app)
    .post("/api/courses/A-C101/exports")
    .set("Authorization", `Bearer ${token}`);

  expect(response.status).toBe(503);
  expect(await queryJobs(app)).toEqual(before);
  expect(await readCreatedReportObjects(app)).toEqual([]);
});
```

Ví dụ này kiểm tra một chính sách thiết kế cụ thể: **không thực hiện yêu cầu nhạy cảm nếu không có quyết định quyền đáng tin**. Nếu hệ thống có cơ chế dự phòng được phê duyệt với chứng thực quyền còn hiệu lực và phạm vi hẹp, ca kiểm thử phải thể hiện rõ điều kiện của cơ chế ấy thay vì bắt buộc mọi lỗi đều trả `503`.

## 9. Kiểm thử quyền của service account và tác vụ nền

### 9.1. Từ quyền ứng dụng tới quyền thực thi thật

Tài khoản worker không nên có quyền chỉ vì API đã kiểm tra người dùng trước khi đưa job vào queue. Worker xử lý thông điệp ở một thời điểm khác và có danh tính riêng, do đó cần kiểm thử:

- **Nguồn job:** job có phải được tạo bởi đường có thẩm quyền, có đúng tenant/action/resource?
- **Quyền dữ liệu:** worker có thể đọc phạm vi nào và có bị từ chối khi truy vấn vượt phạm vi?
- **Quyền thay đổi:** worker có thể sửa điểm, xóa học viên hoặc thay quyền hay không?
- **Quyền kho tệp:** worker có thể ghi vào vùng báo cáo riêng tư mà không công khai hay liệt kê dữ liệu ngoài phạm vi không?
- **Quyền nâng cấp:** worker có thể giả mạo danh tính mạnh hơn, đọc secret ngoài nhu cầu hoặc đổi IAM policy không?
- **Kết thúc nhiệm vụ:** token ngắn hạn/job credential có được hết hạn và ngừng sử dụng đúng lúc không?

### 9.2. Kiểm thử tại ranh giới thành phần

```mermaid
flowchart LR
    U["Người dùng"] --> A["API: quyền trên lớp"]
    A --> Q[("Job được ràng buộc tenant")]
    Q --> W["Export worker: danh tính riêng"]
    W -->|"Chỉ đọc phạm vi được cấp"| D[("Dữ liệu điểm")]
    W -->|"Chỉ ghi vùng riêng tư"| B[("Bucket báo cáo")]
    W -.->|"Cấm sửa điểm, cấp IAM"| X["Chức năng nhạy cảm khác"]
```

Một unit test nói rằng `worker.canEditGrades = false` chưa chứng minh tài khoản thực có bị từ chối. Cần thử bằng **danh tính workload tương đương** trong môi trường kiểm soát thích hợp; kiểm tra quyền cơ sở dữ liệu, kho đối tượng và cloud IAM ở mức thực thi.

### 9.3. Các kiểm thử quyền cần có

| Tài khoản | Thử cho phép | Thử từ chối |
| --- | --- | --- |
| Export worker | Đọc dữ liệu cần cho job đã xác minh; ghi tệp riêng tư | `UPDATE grades`, truy cập tenant ngoài phạm vi, sửa chính sách bucket |
| Notification worker | Đọc thông tin cần gửi thông báo | Xem toàn bộ bảng điểm, sửa người dùng, đọc secret không liên quan |
| API tải báo cáo | Đọc tệp sau khi kiểm tra quyền người dùng | Liệt kê cả bucket, truy xuất tệp job khác |
| Job migration | Thay đổi schema theo phạm vi triển khai được phép | Cấp quyền quản trị toàn cloud hoặc truy cập dữ liệu ngoài nhiệm vụ |
| CI staging | Triển khai đúng môi trường staging | Cập nhật tài nguyên production, tự cấp quyền production |

Nếu tài khoản ứng dụng dùng chung hoặc thừa quyền, cách kiểm thử giúp tạo bằng chứng để tách danh tính và thu hẹp quyền trước khi phát hành.

## 10. Kiểm thử quyền ở cơ sở dữ liệu, kho đối tượng và IAM

### 10.1. Cơ sở dữ liệu: kiểm tra quyền thao tác và phạm vi bản ghi

Trong cơ sở dữ liệu, `SELECT` chỉ nói về **kiểu thao tác**, chưa bảo đảm tenant A không đọc được tenant B. Cần đánh giá hai lớp:

1. **Quyền kết nối:** danh tính chỉ có quyền `SELECT` trên bảng/view cần thiết, không có quyền `UPDATE`, `DELETE`, sửa schema hoặc cấp quyền nếu không cần.
2. **Phạm vi dữ liệu:** view, predicate, row-level security (nếu dùng) hoặc truy vấn nghiệp vụ phải ngăn đọc sai tenant, lớp và người dùng.

Ví dụ các câu lệnh mang tính kiểm thử trên **CSDL thử nghiệm**:

```sql
-- Truy vấn hợp lệ với danh tính chỉ đọc được phân quyền.
SELECT course_id, student_id, score
FROM reporting.authorized_grades;

-- Kiểm thử phủ định: yêu cầu này phải bị từ chối
-- bằng quyền CSDL thật, không chỉ bởi quy ước ở ứng dụng.
UPDATE academic.grades SET score = 100 WHERE id = 123;
```

Lưu ý: ví dụ không thiết lập sẵn ngữ cảnh tenant, không phải truy vấn dùng trực tiếp cho production. Với hệ thống dùng row-level security, cần kiểm tra principal, session context, connection pool và những role có khả năng bypass chính sách. Test phải dùng dữ liệu giả, giao dịch cô lập và quyền tương đương workload mục tiêu.

### 10.2. Kho đối tượng

Kiểm thử đọc/ghi/liệt kê/xóa tệp với từng principal. Nếu tài khoản chỉ được ghi báo cáo, xác minh nó không thể công bố tệp công khai, sửa policy bucket hoặc đọc đối tượng ngoài prefix/quyền được cấp. Thử từ vị trí người dùng không xác thực để chứng minh tệp không thể tải qua đường công khai.

Nếu API cấp URL ký, kiểm tra phạm vi đối tượng, phương thức, thời gian hiệu lực và chính sách tải. Một URL ký thường mang quyền truy cập tạm thời cho bất kỳ ai giữ URL trong thời hạn của nó; cần xem sự phù hợp với yêu cầu thu hồi.

### 10.3. Cloud IAM

Chỉ đọc một policy JSON chưa đủ vì quyền hiệu lực có thể đến từ nhiều nguồn: role kế thừa, nhóm, resource policy, trust relationship, quyền đóng vai danh tính khác và quyền quản trị phụ trợ. Quy trình kiểm chứng nên kết hợp:

- **Phân tích cấu hình/IaC** để phát hiện wildcard, quyền quản trị, tài nguyên quá rộng hoặc điều kiện thiếu.
- **Mô phỏng quyền** khi nền tảng hỗ trợ, với cặp principal/action/resource cụ thể.
- **Thử quyền thực tế có giới hạn** trong môi trường được phép, bằng đúng loại danh tính và tài nguyên thử nghiệm.
- **Rà soát hoạt động** để xác định quyền không dùng hoặc quyền bất thường; không tự xóa quyền hiếm dùng khi chưa xác nhận nghiệp vụ.

Mô phỏng quyền không thay thế kiểm thử đường đi thực tế nếu điều kiện, ngữ cảnh hoặc cơ chế đánh giá khác với môi trường vận hành. Ngược lại, một ca kiểm thử thành công ở staging cũng chưa đủ chứng minh policy production giống hệt.

## 11. Kiểm thử trên CI/CD và môi trường triển khai

Least privilege phải bao phủ cả các tác nhân **xây dựng và phát hành phần mềm**. Một lỗ hổng ở pipeline có thể cấp khả năng thay đổi production dù API ứng dụng đã phân quyền đúng.

### Các bất biến dành cho CI/CD

1. Job kiểm thử không được mặc định nhận secret hoặc quyền triển khai production.
2. Pipeline staging không thể cập nhật tài nguyên production.
3. Quyền tạo artifact khác quyền phê duyệt, ký hoặc phát hành nếu quy trình yêu cầu phân tách.
4. Thông tin xác thực của pipeline chỉ tồn tại trong phạm vi và thời gian cần thiết.
5. PR hoặc mã từ nguồn chưa tin cậy không được tự động nhận quyền mạnh chỉ vì chạy trong cùng hệ thống CI.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Job build thử đọc secret triển khai production | Bị từ chối |
| Danh tính staging gọi API thay đổi production | Bị từ chối |
| Job không được phê duyệt cố cấp quyền IAM mới | Bị từ chối |
| Quyền token sau khi job kết thúc | Không còn hiệu lực theo chính sách |
| Một môi trường mới được tạo | Không tự kế thừa quyền admin từ môi trường cũ |

Các ca này nên được thực hiện bằng dữ liệu và tài nguyên thử nghiệm, hoặc qua mô phỏng/chính sách có kiểm soát, tránh gây thay đổi ngoài ý muốn ở production. Khi phát hiện quyền rộng, giải pháp là thu hẹp danh tính hoặc điều kiện cấp quyền, sau đó thử lại **đường bị từ chối**.

## 12. Kiểm thử các trường hợp biên dễ bị bỏ sót

| Tình huống | Điều cần xác minh |
| --- | --- |
| Tài nguyên mới tạo chưa gán owner | Mặc định từ chối truy cập ngoài chủ sở hữu/nhóm được cấp quyền |
| Người dùng có nhiều vai trò | Quyền hiệu lực theo chính sách rõ ràng; không vô tình vượt tenant |
| Vai trò bị xóa nhưng token còn hạn | Thu hồi phù hợp yêu cầu nghiệp vụ; không dùng quyền cache ngoài thời hạn |
| Tài nguyên được chuyển lớp hoặc tenant | Quyền được tính lại; không giữ quyền sở hữu cũ ngoài chủ đích |
| Job gửi lại hoặc gửi trùng | Không tạo thêm tác vụ được cấp quyền, không vượt phạm vi |
| API batch nhận nhiều ID | Mỗi tài nguyên trong danh sách đều được kiểm tra, không chỉ ID đầu tiên |
| API tìm kiếm hoặc export toàn bộ | Không trả bản ghi ngoài phạm vi dù endpoint trả dữ liệu tổng hợp |
| URL tải, CDN hoặc cache | Không bỏ qua phân quyền; nội dung nhạy cảm không bị cache công khai ngoài chính sách |
| API cũ/phiên bản cũ | Vẫn có kiểm soát quyền tương đương, không có đường bypass |
| Lỗi từ policy service hoặc nguồn thuộc tính | Không cho phép thao tác nhạy cảm khi không thể xác minh |
| Dịch vụ có quyền assume role khác | Không thể chuyển sang danh tính mạnh hơn ngoài nhiệm vụ |
| Giao diện quản trị và chức năng debug | Chỉ principal được cấp quyền mới truy cập được, không mở cho mọi user đã đăng nhập |

Các ca biên đặc biệt quan trọng đối với hệ thống lớn: quyền có thể được thực thi đúng ở một endpoint nhưng bị bỏ quên ở phiên bản API cũ, đường tải, worker hoặc thao tác hàng loạt.

## 13. Kỹ thuật xây bộ kiểm thử hiệu quả

### 13.1. Kết hợp các tầng bằng chứng

| Tầng | Phát hiện tốt | Hạn chế |
| --- | --- | --- |
| **Unit test chính sách** | Sai quy tắc điều kiện, thiếu phân biệt `ALLOW/DENY/ERROR` | Không chứng minh endpoint thực sự gọi đúng policy |
| **Integration test** | Sai ghép nối API–policy–DB–queue, mất tenant, tác dụng phụ ngoài ý muốn | Thường dùng fixture/hạ tầng thử nghiệm |
| **End-to-end/API test** | Bypass qua đường HTTP, tải tệp, luồng nhiều bước | Chạy chậm hơn; cần kiểm soát dữ liệu và môi trường |
| **Kiểm tra cấu hình/IaC/IAM** | Wildcard, quyền dư, cấu hình public, thiếu điều kiện | Không phải mọi quyền hiệu lực đều được thể hiện ở một file |
| **Kiểm thử danh tính thực tế** | Quyền dịch vụ, DB và kho tệp đang áp dụng | Phải cô lập, kiểm soát tài nguyên và tác động |
| **Quan sát và rà soát định kỳ** | Quyền mở rộng do thay đổi vai trò/cấu hình sau phát hành | Phát hiện không thay thế kiểm soát ngăn chặn |

Không có một loại test nào bao quát toàn bộ least privilege. Cần chọn bằng chứng đủ để chứng minh **đường truy cập quan trọng và giới hạn quyền hiệu lực**.

### 13.2. Kiểm thử theo ma trận, không tạo tổ hợp vô hạn

Số tổ hợp có thể rất lớn: vai trò × hành động × lớp × tenant × trạng thái × thời gian × phụ thuộc lỗi. Để kiểm thử có trọng tâm:

1. Ưu tiên tài sản nhạy cảm và thao tác thay đổi dữ liệu, cấp quyền, xuất hàng loạt.
2. Phủ đủ các **ranh giới quyền**: cùng đối tượng, khác đối tượng cùng tenant, khác tenant, khác vai trò.
3. Bao gồm trạng thái thời gian: quyền còn hiệu lực, vừa bị thu hồi, hết hạn.
4. Bao gồm lỗi hệ thống: quyền không tra được, cache cũ, thành phần dự phòng.
5. Dùng test dạng bảng/parameterized để giảm lặp và đảm bảo tình huống được đặt tên rõ.

Ví dụ tổ hợp theo bảng:

```ts
// Pseudocode: test bằng helper và fixture của dự án.
const cases = [
  { actor: "an", course: "A-C101", expected: "ALLOW" },
  { actor: "an", course: "A-C102", expected: "DENY" },
  { actor: "an", course: "B-C201", expected: "DENY" },
  { actor: "binh", course: "A-C101", expected: "DENY" },
  { actor: "dung", course: "B-C201", expected: "ALLOW" }
];

for (const testCase of cases) {
  it(`${testCase.actor} export ${testCase.course}: ${testCase.expected}`, async () => {
    const decision = await runExportScenario(testCase);
    expect(decision).toBe(testCase.expected);
  });
}
```

Với hệ thống thực, test table không nên chỉ kiểm tra kết quả từ hàm giả định. `runExportScenario` cần đi qua đúng điểm thực thi quyền và kiểm tra trạng thái dữ liệu/job khi bị từ chối.

### 13.3. Kiểm tra tính nhất quán giữa các đường đi

Nếu cùng một tài sản có thể được đọc qua `GET /grades`, `GET /reports`, `GET /exports/:id/download`, webhook hoặc tích hợp ngoài, một policy đúng ở một endpoint chưa đủ. Hãy xây **bản đồ đường truy cập** và kiểm tra mỗi đường theo cùng bất biến bảo mật.

### 13.4. Dùng thay đổi dữ liệu đầu vào có chủ đích

Các test dạng mutation hoặc property-based có thể thay actor, tenant, course hoặc action trong fixture để phát hiện thiếu ràng buộc. Tuy nhiên, không tự động giả định tất cả biến thể phải có kết quả giống nhau: mỗi biến thể cần được diễn giải theo chính sách quyền thực tế.

## 14. Tránh kiểm thử “xanh giả”

Những lỗi thiết kế test sau khiến nhóm tin rằng đã áp dụng least privilege trong khi chưa có bằng chứng đủ:

**Chỉ kiểm tra status code.** API trả `403` nhưng đã ghi dữ liệu hoặc tạo job. Hãy kiểm tra tác dụng phụ.

**Dùng tài nguyên không tồn tại.** Người dùng không truy cập được ID sai vì nhận `404`, nhưng với ID hợp lệ của người khác lại có thể truy cập. Fixture cần chứa dữ liệu thật trong môi trường test.

**Mock luôn cho phép hoặc luôn từ chối.** Bộ test chỉ chạy với policy stub trả `DENY`, không kiểm chứng cách API gắn actor/action/resource hay quyền hiệu lực khi thật.

**Chỉ xét giao diện.** Nút bị ẩn nhưng API vẫn cho phép gọi trực tiếp.

**Chỉ thử một tài khoản và một tenant.** Không phát hiện truy cập ngang, truy cập chéo tổ chức hoặc quyền rộng do role kế thừa.

**Không kiểm thử đường lỗi.** Bình thường kiểm tra đúng; lúc timeout lại dùng fallback cho phép.

**Dùng tài khoản test có quyền admin.** Test vô tình vượt kiểm tra quyền mà không nhận ra. Cần danh tính thử tương ứng từng principal thật.

**Đọc file cấu hình thay cho quyền hiệu lực.** File có thể ghi deny nhưng resource policy hoặc role khác vẫn cấp quyền; cần kiểm tra trên hệ thống.

**Không dọn dữ liệu hoặc cô lập test.** Một test tạo vai trò hay job làm thay đổi kết quả của test khác; có thể khiến quyền sai bị che khuất. Sử dụng fixture tách biệt, rollback hoặc môi trường tái tạo.

**Bỏ qua chính sách thu hồi.** Test quyền chỉ chạy ngay sau đăng nhập, không thử token/cache cũ và thời điểm quyền bị thay đổi.

## 15. Case study: đánh giá một thiết kế xuất điểm theo least privilege

### 15.1. Thiết kế được đề xuất

Nhóm xây chức năng xuất bảng điểm theo các bước:

```mermaid
flowchart LR
    U["Giảng viên"] -->|"courseId"| A["API tạo job"]
    A -->|"Tra cứu quyền trên lớp"| P["Policy service"]
    A -->|"Job có tenant và course"| Q[("Queue")]
    Q --> W["Export worker"]
    W --> D[("CSDL điểm")]
    W --> B[("Kho báo cáo riêng tư")]
    U -->|"jobId"| G["API tải"]
    G -->|"Kiểm tra quyền hiện hành"| P
    G --> B
```

Đây là một thiết kế hợp lý để bắt đầu, nhưng các mũi tên chưa chứng minh quyền đã được kiểm soát. Nhóm cần tạo chứng cứ cho từng ranh giới.

### 15.2. Ma trận risk → control → verification

| Risk ID | Rủi ro | Control thiết kế | Kiểm thử trọng tâm |
| --- | --- | --- | --- |
| **R1** | Học viên gọi API xuất điểm lớp | API kiểm tra hành động `exportGrades` và đối tượng lớp | Học viên gọi trực tiếp bị từ chối, không có job |
| **R2** | Giảng viên truy cập lớp ngoài phân công | Policy gắn quan hệ giảng viên–lớp | Thử lớp cùng tenant, khác phân công |
| **R3** | Truy cập báo cáo tenant khác | API và dữ liệu ràng buộc tenant từ danh tính tin cậy | Thử job có thật thuộc tenant khác, không có dữ liệu |
| **R4** | Worker bị chiếm có thể sửa điểm | Service account chỉ có quyền đọc cần thiết | Thử `UPDATE` và quyền admin bằng danh tính worker, đều từ chối |
| **R5** | Người dùng mất quyền nhưng URL cũ còn dùng | Kiểm soát tải theo chính sách thu hồi; bucket riêng tư | Thử tải trước/sau thu hồi và thời hạn URL |
| **R6** | Policy service lỗi dẫn đến cho phép | Trạng thái ERROR không biến thành ALLOW | Fault injection, không tạo/tải báo cáo |
| **R7** | Pipeline staging có quyền production | Danh tính triển khai phân tách theo môi trường | Thử thao tác staging → production bị từ chối |

### 15.3. Quy trình chạy kiểm chứng

1. Tạo fixture có ít nhất hai người dùng cùng vai trò, hai lớp cùng tenant và một lớp ở tenant khác.
2. Chạy các test cho phép trước để chứng minh dữ liệu và đường đi thử nghiệm hoạt động.
3. Chạy các test từ chối bằng ID hợp lệ của đối tượng ngoài phạm vi.
4. Kiểm tra trạng thái job, dữ liệu, kho tệp trước/sau các yêu cầu bị từ chối.
5. Giả lập timeout, mất phân công, hết hạn token/cache và job bị gửi lại.
6. Dùng danh tính worker/CI phù hợp để kiểm chứng quyền DB, IAM và các điểm tích hợp.
7. Ghi lại bằng chứng, lỗi phát hiện, chủ sở hữu cách khắc phục và rủi ro còn lại.

### 15.4. Cách đánh giá kết quả

Nếu R1–R3 đạt ở API nhưng R4 thất bại vì worker có quyền `UPDATE grades`, hệ thống **chưa đáp ứng least privilege**. Quyền API của người dùng không giới hạn được quyền mà tài khoản worker có thể sử dụng nếu worker bị xâm nhập.

Nếu R5 không đạt do URL ký vẫn còn hiệu lực sau khi người dùng mất quyền, cần đối chiếu **yêu cầu thu hồi thực tế**. Với nghiệp vụ đòi hỏi thu hồi ngay, thiết kế hiện tại phải thay đổi; với URL chỉ tồn tại ngắn và có rủi ro được phê duyệt, cần chứng minh thời hạn và các điều kiện kiểm soát.

Nếu R6 không đạt vì API vẫn tạo job khi policy timeout, phải sửa nhánh lỗi và bổ sung test hồi quy; việc có log cảnh báo không sửa được lỗ hổng cấp quyền.

## 16. Checklist kiểm thử quyền tối thiểu

- [ ] Đã có ma trận principal/action/resource/context/time được nghiệp vụ xác nhận?
- [ ] Mỗi quyền có test **ALLOW hợp lệ** và **DENY ngoài phạm vi**?
- [ ] Có dữ liệu thật trong fixture để thử tài nguyên thuộc người khác và tenant khác?
- [ ] Đã thử truy cập ngang, dọc và chéo tenant ở mọi đường API nhạy cảm?
- [ ] Kết quả từ chối được kiểm tra cả status, dữ liệu trả về và **tác dụng phụ**?
- [ ] Có ca thử cho tài nguyên mới, trạng thái chưa công bố, thay owner và quan hệ phân công?
- [ ] Đã thử quyền bị thu hồi, token/cache cũ, URL tải và job bất đồng bộ?
- [ ] Có kiểm thử timeout, lỗi policy, thiếu tenant và phản hồi quyền bất thường?
- [ ] Danh tính API/worker có bị từ chối khi sửa/xóa dữ liệu hoặc cấp thêm quyền ngoài nhiệm vụ?
- [ ] Quyền DB, bucket, IAM và CI/CD được kiểm tra cả cấu hình lẫn hiệu lực?
- [ ] Đường batch, export, endpoint cũ, admin và tích hợp ngoài có kiểm soát tương ứng?
- [ ] Các fixture và thao tác kiểm thử được cô lập khỏi dữ liệu người dùng thật?
- [ ] Có bằng chứng rõ ràng, người phụ trách sửa lỗi và kiểm thử hồi quy khi quyền đổi?
- [ ] Kết luận an toàn được giới hạn bởi phạm vi kiểm tra; rủi ro còn lại được ghi nhận?

## 17. Bài tập tự thực hành

Một dịch vụ dùng IAM role `report-service` có các quyền:

```yaml
# Biểu diễn khái niệm, không phải cú pháp áp dụng trực tiếp cho một cloud.
role: report-service
allow:
  - object.read: "*"
  - object.write: "*"
  - grades.read: "*"
  - grades.update: "*"
  - identity.manage: "*"
```

Nhiệm vụ thực tế của dịch vụ chỉ là **đọc dữ liệu điểm đã được cấp cho một job hợp lệ và ghi CSV vào vùng báo cáo riêng tư**.

**Yêu cầu:**

1. Chỉ ra ít nhất bốn quyền đang vượt nhu cầu.
2. Viết một chính sách mục tiêu ở mức ý tưởng theo action, resource, tenant và thời gian.
3. Đề xuất ba ca kiểm thử cho phép và năm ca kiểm thử từ chối.
4. Nêu cách kiểm chứng chính sách IAM hiệu lực và giới hạn dữ liệu thực tế.
5. Giải thích rủi ro còn lại nếu tài khoản worker bị chiếm.

### Gợi ý đối chiếu

Các quyền `identity.manage: "*"`, `grades.update: "*"`, đọc/ghi mọi đối tượng và đọc điểm toàn cục đều rộng hơn nhiệm vụ. Một chính sách mục tiêu chỉ nên cho phép **đọc dữ liệu trong phạm vi job được xác minh** và **ghi tệp vào prefix báo cáo riêng tư**; quyền có thời hạn và không cho phép tự cấp thêm quyền.

Ca **cho phép** có thể gồm: đọc đúng dữ liệu job A, ghi đúng tệp ở prefix riêng tư, cập nhật trạng thái job nếu đó là nhiệm vụ được giao. Ca **từ chối** gồm: sửa điểm, xóa điểm, đọc tenant khác, công khai tệp, đọc bucket ngoài phạm vi và quản lý danh tính.

Bằng chứng cần kết hợp kiểm tra policy, quyền hiệu lực của workload ở môi trường test và kiểm thử truy vấn/bucket thực tế. Rủi ro còn lại là worker bị chiếm vẫn có thể đọc phần dữ liệu hợp lệ mà nó cần cho nhiệm vụ; giám sát, giới hạn lượng xuất dữ liệu và thời hạn token có thể tiếp tục giảm tác động.

## 18. Điểm cần ghi nhớ

Kiểm thử least privilege phải chứng minh đồng thời **người được cấp quyền làm được công việc** và **người hoặc thành phần khác không thể làm vượt phạm vi**. Hãy dùng ma trận danh tính–hành động–tài nguyên–bối cảnh–thời gian, kiểm tra cả truy cập ngang/dọc/chéo tenant, quyền workload ở DB/IAM/kho tệp, các trạng thái thu hồi và đường lỗi. Mỗi ca từ chối cần xác minh **không có dữ liệu bị lộ và không có tác dụng phụ trái phép**. Kết hợp bằng chứng từ kiểm thử ứng dụng, quyền hiệu lực và cấu hình triển khai để nhận ra quyền thừa trước khi hệ thống được đưa vào sử dụng.
