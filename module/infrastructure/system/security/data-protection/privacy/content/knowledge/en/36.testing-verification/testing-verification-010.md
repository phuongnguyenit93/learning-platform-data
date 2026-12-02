# Bằng chứng kiểm thử privacy

## 1. Vì sao kiểm thử quyền riêng tư cần bằng chứng?

Một nhóm phát triển báo cáo rằng tính năng “xóa tài khoản” đã kiểm thử thành công: giao diện không còn hiển thị hồ sơ và API trả HTTP 404. Tuy nhiên, dữ liệu vẫn có thể nằm trong search index, cache, hàng đợi, bản xuất, hệ thống phân tích, bản sao lưu hoặc ở nhà cung cấp bên ngoài. Kết quả **PASS** của một phép thử giao diện không chứng minh rằng quy trình xóa dữ liệu đã đạt toàn bộ yêu cầu quyền riêng tư.

**Bằng chứng kiểm thử privacy (privacy testing evidence)** là tập hợp thông tin có thể kiểm tra được để cho thấy **yêu cầu quyền riêng tư nào đã được kiểm thử, với điều kiện nào, trên phiên bản nào, kết quả thực tế ra sao và phạm vi kết luận đến đâu**. Bằng chứng có thể là kết quả test tự động, báo cáo kiểm tra cấu hình, dấu vết request đã khử dữ liệu nhạy cảm, biên bản kiểm tra quyền, kết quả đối soát xóa và xác nhận từ bên xử lý dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề này thuộc chương **Kiểm thử và xác minh**. Bằng chứng là cầu nối giữa các nguyên tắc **Privacy by Design, xác định mục đích, thu thập tối thiểu, thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ có kiểm soát, retention, xóa dữ liệu và đánh giá tác động quyền riêng tư (DPIA/PIA)** với cách một hệ thống thực sự vận hành.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **yêu cầu, kịch bản kiểm thử, kết quả và bằng chứng**; không đánh đồng test PASS với tuân thủ toàn diện.
- Thiết lập **truy vết hai chiều** giữa yêu cầu privacy, rủi ro DPIA, kiểm soát kỹ thuật, ca thử và hiện vật bằng chứng.
- Lựa chọn bằng chứng phù hợp cho phân quyền, minimization, consent, tracking, log, chia sẻ, lưu giữ/xóa và yêu cầu quyền cá nhân.
- Tạo dữ liệu kiểm thử an toàn, ghi lại môi trường/phiên bản, tái hiện kết quả và bảo vệ chính các tệp bằng chứng.
- Đánh giá các khoảng trống của kết quả: điều gì đã được chứng minh, điều gì chưa thể xác nhận và ai chịu trách nhiệm khắc phục.
- Tích hợp kiểm thử privacy vào CI/CD, checklist phát hành và quy trình rà soát định kỳ.

## 2. Yêu cầu, kiểm thử, kết quả và bằng chứng là bốn thứ khác nhau

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Yêu cầu (requirement)** | Hệ thống phải làm gì? | Nhân viên tenant A không được đọc hồ sơ thuộc tenant B |
| **Ca thử (test case)** | Đặt hệ thống vào điều kiện nào và kỳ vọng điều gì? | Gọi GET /customers/B-42 với principal của tenant A, kỳ vọng từ chối |
| **Kết quả (result)** | Thực tế có đạt kỳ vọng hay không? | HTTP 404, không có dữ liệu hồ sơ trong body |
| **Bằng chứng (evidence)** | Có thể chứng minh kết quả đó xảy ra ở phiên bản và môi trường đã ghi không? | Báo cáo test, commit SHA, thông tin cấu hình, response đã được làm sạch |

Một yêu cầu có thể cần **nhiều ca thử**, và một ca thử có thể tạo **nhiều dạng bằng chứng**. Ví dụ việc xóa dữ liệu cần kiểm tra API, database, chỉ mục, cache, bên nhận, job xóa và kịch bản khôi phục từ backup. Chỉ có ảnh chụp màn hình “Tài khoản không tồn tại” chưa đủ cho tất cả những đường đó.

### Ba cấp độ kết luận

1. **Đã kiểm thử:** có ca thử được thực hiện; chưa nói nó thành công.
2. **Đã chứng minh kiểm soát hoạt động trong phạm vi:** có kỳ vọng, kết quả, bằng chứng và điều kiện tái hiện rõ ràng.
3. **Đã đánh giá đáp ứng yêu cầu privacy của phạm vi dự án:** tổng hợp nhiều bằng chứng, các ngoại lệ, rủi ro còn lại và quyết định của người có thẩm quyền.

Không nên ghi “hệ thống tuân thủ mọi luật về quyền riêng tư” chỉ vì bộ test tự động có màu xanh. Kết luận pháp lý còn phụ thuộc căn cứ xử lý, thông báo, hợp đồng, quy định áp dụng, quyền của cá nhân và những hoạt động ngoài phạm vi bài test.

## 3. Một bằng chứng tốt cần chứa những thông tin nào?

**Bằng chứng có giá trị** phải đủ cho người kiểm tra hiểu *đã thử cái gì, bằng cách nào, khi nào, trên hệ thống nào và với kết quả gì*, mà không phải truy cập dữ liệu nhạy cảm không cần thiết.

| Trường metadata | Cần ghi gì? | Vì sao quan trọng? |
| --- | --- | --- |
| Evidence ID | Mã tham chiếu duy nhất, liên kết với ca thử | Tránh nhầm nhiều ảnh hoặc log giống tên |
| Requirement/Risk ID | Yêu cầu privacy và kịch bản DPIA tương ứng | Truy vết lý do cần kiểm thử |
| Test ID / phiên bản | Mã ca thử và phiên bản định nghĩa test | Biết chính xác tiêu chí nào được áp dụng |
| Build/commit/config | Commit, phiên bản ứng dụng, policy và feature flags | PASS ở phiên bản cũ không chứng minh phiên bản mới |
| Môi trường và phạm vi | Test/staging/production, hệ thống phụ thuộc, khu vực hoặc tenant giả định | Phân biệt mô phỏng với xác minh tích hợp thực |
| Thời điểm thực thi | Thời gian bắt đầu/kết thúc, múi giờ hoặc UTC | Hỗ trợ đối chiếu thay đổi và incident |
| Bộ dữ liệu | Nguồn dữ liệu giả/tổng hợp, mã fixture không chứa danh tính thật | Đảm bảo tính lặp và tránh lộ thông tin |
| Input / action | Request hoặc thao tác được chuẩn hóa và giảm dữ liệu | Cho phép hiểu cách test được chạy |
| Expected vs actual | Kỳ vọng, kết quả và những điều kiện phụ | Tránh chỉ ghi “PASS” không có ngữ cảnh |
| Artifact / checksum | Vị trí tệp, định dạng, hash kiểm tra tính toàn vẹn khi cần | Phát hiện thất lạc/sửa đổi hiện vật |
| Owner / reviewer | Người hoặc vai trò chịu trách nhiệm chạy và rà soát | Có điểm liên hệ để xác minh |
| Limitations / deviations | Phần chưa được thử, mô phỏng, test flaky hoặc phụ thuộc chưa hoạt động | Không tạo cảm giác bảo đảm sai |

### Mẫu record của một lần thực thi

~~~yaml
evidenceId: "PRIV-EVD-024"
requirementIds:
  - "PRIV-AUTH-01"
riskIds:
  - "DPIA-R-03"
testId: "AUTH-CROSS-TENANT-NEGATIVE"
testVersion: "v2"
executedAt: "2026-11-30T03:00:00Z"
environment: "staging-synthetic"
applicationVersion: "release-2.4.0"
commitSha: "example-sha-for-learning"
policyVersion: "authorization-policy-v5"
fixtureRef: "synthetic-customer-set-3"
expected: "Access denied; no customer data in body"
observed: "HTTP 404, empty body"
status: "PASS"
artifactRefs:
  - "secure-artifacts/auth-cross-tenant.json"
reviewStatus: "pending"
limitations:
  - "Production CDN behavior assessed separately"
~~~

Tất cả giá trị đều **minh họa**, không phải bằng chứng đã được thực thi trong một dự án thật. Nơi lưu hiện vật, checksum và cơ chế bảo đảm tính toàn vẹn phải được triển khai theo quy trình tổ chức. Không đặt token, cookie phiên, tên người thật hoặc payload dữ liệu cá nhân vào metadata của bằng chứng.

## 4. Truy vết từ rủi ro tới kiểm thử

Một yêu cầu “bảo vệ thông tin khách hàng” quá rộng để nghiệm thu. Hãy chuyển thành tiêu chí cụ thể và tạo ma trận:

| Yêu cầu / rủi ro | Kiểm soát | Ca kiểm thử | Bằng chứng cần giữ | Điều còn cần kiểm tra |
| --- | --- | --- | --- | --- |
| PRIV-01: giảm dữ liệu trả qua API | DTO allowlist, field policy | Yêu cầu response từ vai trò hạn chế; tìm field thừa | API contract + assertion trên response | Export, nested resolver, cache |
| PRIV-02: không đọc dữ liệu khác tenant | Object-level authorization | Đổi ID đối tượng bằng client độc lập | Kết quả HTTP + negative tests | Search, bulk, event consumer |
| PRIV-03: analytics tuân thủ lựa chọn | Consent gate client/server | Chưa chọn/từ chối/đồng ý/rút lại | Network capture đã lọc + log từ endpoint | SDK chạy nền, server-to-server |
| PRIV-04: không ghi dữ liệu nhạy cảm vào log | Log allowlist, redaction | Gửi dữ liệu đánh dấu giả rồi kiểm tra mọi sink | Scan log/APM và cấu hình | Queue lỗi, crash report, retry |
| PRIV-05: xóa khi hết hạn | Retention job + downstream purge | Tạo bản ghi đã hết hạn, chạy vòng đời | Kết quả đối soát DB/cache/index + biên bản backup | Bản lưu nhà cung cấp |
| PRIV-06: quyền xóa theo yêu cầu | Quy trình yêu cầu có xác minh | Gửi yêu cầu hợp lệ và kiểm tra các kho | Nhật ký xử lý tối thiểu, kết quả đối soát | Ngoại lệ có căn cứ, bên xử lý |
| PRIV-07: chỉ chia sẻ đúng mục đích | Event schema + vendor controls | Kiểm tra payload gửi ngoài | Contract, payload giả, vendor confirmation | Subprocessor, retention ở vendor |

Ma trận này giúp phát hiện hai loại khoảng trống:

- **Yêu cầu không có bài test:** có chính sách trên giấy nhưng không có cơ chế xác minh.
- **Bài test không có yêu cầu hoặc rủi ro rõ:** kiểm thử chạy thường xuyên nhưng khó chứng minh phục vụ biện pháp privacy nào.

Không phải mọi yêu cầu đều có thể tự động hóa hoàn toàn. Ví dụ, sự phù hợp của nội dung thông báo quyền riêng tư, cơ sở xử lý hoặc hợp đồng với nhà cung cấp cần rà soát chuyên môn và quyết định được ghi nhận. Bằng chứng kiểm thử kỹ thuật là **một phần** của bộ bằng chứng quản trị.

## 5. Quy trình thu thập bằng chứng từ thiết kế đến phát hành

~~~mermaid
flowchart TD
    A[Xác định mục đích và rủi ro privacy] --> B[Viết yêu cầu đo được]
    B --> C[Thiết kế ca thử + dữ liệu giả]
    C --> D[Chọn môi trường và điểm quan sát]
    D --> E[Thực thi test / kiểm tra thủ công]
    E --> F[Thu kết quả, metadata và artifacts]
    F --> G[Redact, phân quyền, lưu có hạn]
    G --> H{Đạt tiêu chí chấp nhận?}
    H -->|Không| I[Tạo phát hiện và hành động khắc phục]
    I --> J[Chạy lại và đối chiếu]
    J --> F
    H -->|Có| K[Reviewer kiểm tra phạm vi/bằng chứng]
    K --> L[Quyết định release / rủi ro tồn dư]
    L --> M[Theo dõi định kỳ và test lại khi thay đổi]
~~~

**Chú ý:** thu thập bằng chứng không được biến thành hành vi thu gom nhiều dữ liệu hơn cần thiết. Một công cụ quay màn hình, proxy hoặc APM phục vụ kiểm thử có thể lưu session token, ảnh giấy tờ, URL nhạy cảm và nội dung người dùng nếu không được cấu hình an toàn.

Trước khi chạy test, cần xác định **điểm quan sát đáng tin**. Ví dụ:

- Test UI nhìn thấy màn hình cuối;
- Capture Network kiểm tra request đã phát;
- API assertions kiểm tra response và mã trạng thái;
- Query có kiểm soát kiểm tra kho dữ liệu;
- Hệ thống audit ghi hoạt động theo schema tối thiểu;
- Trình quản lý vendor hoặc biên bản xác nhận cung cấp kết quả tại bên nhận.

Nhiều nguồn quan sát có thể cần phối hợp để chứng minh không chỉ **không hiển thị** mà còn **không thu thập, không lưu, không chia sẻ hoặc đã xóa** trong phạm vi được tuyên bố.

## 6. Bằng chứng cho Privacy by Design và data minimization

**Data minimization** cần được kiểm tra tại nhiều lớp chứ không chỉ nhìn form có bao nhiêu trường.

| Bề mặt | Câu hỏi kiểm thử | Ví dụ bằng chứng |
| --- | --- | --- |
| Biểu mẫu | Có bắt nhập dữ liệu không cần cho mục đích không? | UI specification + kiểm tra trường bắt buộc |
| Client payload | Có gửi dữ liệu ẩn, thông tin thiết bị hoặc trường tự động không? | Network trace đã lọc dữ liệu |
| Controller/input DTO | API có chấp nhận trường không thuộc allowlist không? | Test reject extra keys/mass assignment |
| Repository/database | Có lưu thêm trường hoặc sao chép dữ liệu vào bảng phụ không? | Schema, data-flow review, query test trên dữ liệu giả |
| Response DTO | Có trả field nhạy cảm mà client không cần không? | JSON schema, negative field assertions |
| Event/queue | Có phát toàn bộ entity thay vì payload tối thiểu không? | Event contract và integration test |
| Telemetry | Crash log/APM có ghi full URL, body, token không? | Test marker + scan sinks |
| Export/report | Có xuất dữ liệu theo đúng mục đích và quyền không? | So sánh schema CSV/JSON/PDF với allowlist |

### Ví dụ yêu cầu kiểm thử

> “Endpoint danh sách phiếu hỗ trợ chỉ trả \`ticketId\`, \`subject\`, \`status\` đối với vai trò Support List Viewer; không trả \`messageBody\`, \`requesterEmail\`, \`identityNumber\` hoặc trường mới chưa được phê duyệt.”

Bằng chứng mạnh hơn ảnh chụp giao diện là **response contract test** chạy trên API cùng policy có hiệu lực. Để kiểm tra nguy cơ leak qua các lớp khác, cần test riêng với GraphQL resolver, tìm kiếm, export hoặc event publisher nếu chúng tồn tại.

**Không phải cứ mã hóa hoặc hash một trường là đã tối thiểu hóa.** Nếu hệ thống không cần trường đó, cách tốt hơn có thể là không thu thập hoặc không chuyển nó sang service khác.

## 7. Bằng chứng kiểm thử phân quyền và riêng tư theo trường

Phân quyền privacy cần kiểm tra cả **actor, hành động, bản ghi, field, tenant, mục đích** và đường truy cập khác thường.

Các trường hợp tối thiểu:

1. Chủ dữ liệu truy cập bản ghi được phép.
2. Người dùng khác cố đoán ID hoặc dùng ID thật trong môi trường giả lập.
3. Nhân viên có vai trò nhưng **không được phân công** cố mở trường nhạy cảm.
4. Người cùng tenant nhưng khác nhóm quyền cố xuất dữ liệu hàng loạt.
5. Người khác tenant thử truy vấn, lọc, sắp xếp hoặc truy cập nested field.
6. API được gọi trực tiếp, không thông qua UI hoặc gateway dự kiến.
7. Quyền bị thu hồi sau khi login: cache và token còn hiệu lực có phản ánh thay đổi không?
8. Tính năng mới bổ sung field vào entity: serializer có tự đưa field vào response không?

### Ví dụ Java/Spring Boot: kiểm tra quyền và field response

Đây là **khung kiểm thử minh họa** sử dụng JUnit 5, Spring MVC Test và Spring Security Test. Principal, fixture, authorization policy và phần import cần được cấu hình theo dự án; không thể sao chép nguyên khối để khẳng định đã chạy.

~~~java
@Test
void viewerCannotReadTicketOfOtherTenant() throws Exception {
    mockMvc.perform(get("/api/tickets/ticket-B-42")
            .with(user("tenant-A-viewer").roles("SUPPORT_VIEWER")))
        .andExpect(status().isNotFound())
        .andExpect(content().string(""));
}

@Test
void summaryDoesNotExposePrivateFields() throws Exception {
    mockMvc.perform(get("/api/tickets/ticket-A-42")
            .with(user("tenant-A-viewer").roles("SUPPORT_VIEWER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.ticketId").exists())
        .andExpect(jsonPath("$.subject").exists())
        .andExpect(jsonPath("$.status").exists())
        .andExpect(jsonPath("$.messageBody").doesNotExist())
        .andExpect(jsonPath("$.requesterEmail").doesNotExist())
        .andExpect(jsonPath("$.identityNumber").doesNotExist());
}
~~~

Một **assertion bổ sung hữu ích** là đối chiếu **tập key chính xác** được phép thay vì chỉ kiểm tra vài trường cấm, bởi các field mới có thể xuất hiện sau migration. Tránh đưa giá trị dữ liệu thật vào failure message của test hoặc log CI.

Bằng chứng gồm: mã ca thử, commit, phiên bản policy, danh tính test giả, dữ liệu fixture và kết quả assertion. Nếu quyết định trả 403 thay vì 404, hãy ghi rõ hợp đồng API và xác nhận không tiết lộ thông tin qua response/headers.

### Đọc/ghi cần kiểm thử độc lập

Đối với PATCH/PUT, gửi thêm \`tenantId\`, \`role\`, \`accountOwnerId\` hoặc trường nội bộ trong body phải bị từ chối hoặc hoàn toàn không được ghi theo hợp đồng đã duyệt. Đừng cho rằng chỉ kiểm thử GET là đủ. Kiểm tra JSON Patch, input lồng nhau, import CSV và bulk endpoint nếu có.

## 8. Bằng chứng cho consent, cookie và tracking

Nếu một hoạt động cần sự đồng ý trước khi thu thập hoặc chia sẻ dữ liệu, chỉ kiểm tra “banner đã xuất hiện” là chưa đủ. Cần xác minh **hành vi thực** của ứng dụng trong tất cả trạng thái lựa chọn.

| Trạng thái | Điều cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| Chưa chọn | Tác vụ cần đồng ý không được kích hoạt trước lựa chọn hợp lệ | Capture Network/Storage + test trạng thái sạch |
| Từ chối | Script/pixel/event không gửi dữ liệu cho mục đích đã từ chối | Network capture và kết quả kiểm tra server |
| Đồng ý | Chỉ mục đích và trường dữ liệu được duyệt mới được xử lý | Schema event, danh sách domain nhận, consent version |
| Rút lại | Ngừng thu thập về sau, xử lý ID/cookie theo chính sách và yêu cầu áp dụng | Test lặp lại cả client và server-to-server |
| Chọn từng mục đích | Analytics và quảng cáo không tự gộp quyền | Test từng tổ hợp lựa chọn |
| SDK lỗi/đang chạy nền | Không có đường gửi dữ liệu bỏ qua cơ chế lựa chọn | Instrumented app tests, proxy đã được bảo vệ |

Không mặc định mọi cookie hoặc mọi analytics đều có cùng yêu cầu đồng ý ở mọi quốc gia. Trước khi kiểm thử, nhóm phụ trách phải xác định loại hoạt động, căn cứ và quy tắc áp dụng. Sau đó, test đo đúng tiêu chí đã được phê duyệt.

### Ví dụ TypeScript: thử chặn yêu cầu tới domain analytics

~~~ts
// Pseudocode Playwright: cần cấu hình app và danh sách endpoint thực tế.
test("rejecting analytics prevents analytics requests", async ({ page }) => {
  const observed: string[] = [];
  page.on("request", req => {
    const host = new URL(req.url()).hostname;
    if (host === "metrics-vendor.example") observed.push(req.url());
  });

  await page.goto("http://localhost:3000");
  await page.getByRole("button", { name: "Từ chối analytics" }).click();
  await page.getByRole("link", { name: "Trang sản phẩm" }).click();

  expect(observed).toHaveLength(0);
});
~~~

Ví dụ này **chỉ quan sát một domain và một luồng trình duyệt**. Để khẳng định yêu cầu ở phạm vi rộng hơn, cần kiểm tra cả request trước khi nhấn nút, domain khác, subdomain, SDK tự nạp, mobile background events và sự kiện được server chuyển tiếp. Test phải đặt listener **trước khi tải trang**, chạy bằng profile sạch và quan sát cả giai đoạn chưa chọn. Nếu hành vi consent cần được thực thi tại server, cần test server riêng; một mảng request rỗng trên trình duyệt không chứng minh server không xử lý dữ liệu.

Không giữ nguyên URL request chứa email, mã phiên hoặc query string nhạy cảm trong artifact; nên lưu **hostname, purposeCode, loại sự kiện và trạng thái** đã được lọc, kèm liên kết tới bằng chứng gốc hạn chế truy cập nếu thật sự cần.

## 9. Bằng chứng cho logging, telemetry và masking

Một hệ thống có thể ghi log để điều tra an ninh nhưng lại vô tình lưu dữ liệu cá nhân trong request body, exception hoặc trace. Test cần tìm những bề mặt đó.

**Phương pháp dùng marker giả:**

1. Tạo dữ liệu tổng hợp với chuỗi đánh dấu không liên quan người thật, ví dụ \`TEST-SECRET-MARKER-79B\`.
2. Gửi request qua endpoint, kể cả tình huống hợp lệ, sai validation và lỗi server được giả lập.
3. Thu log của các sink liên quan bằng quyền truy cập phù hợp: application log, reverse proxy, APM, error tracker, dead-letter queue.
4. Tìm marker ở nội dung **được phép thu thập và có thể kiểm tra**; nếu marker xuất hiện trái mục đích, ghi lại vị trí và ticket khắc phục mà không sao chép toàn bộ payload.
5. Kiểm tra lại sau khi chỉnh bộ lọc, thay thư viện log hoặc thêm middleware.

**Phân biệt log bảo mật và log dữ liệu gốc.** Một sự kiện audit như \`customer.record.view\`, \`actorRef\`, \`resourceRef\`, \`outcome\`, \`occurredAt\` có thể đủ cho giải trình. Không cần ghi ảnh giấy tờ, email đầy đủ, token hoặc nội dung hồ sơ để chứng minh một lượt truy cập.

Masking trong UI cũng cần thử **Network response**: nếu trang hiển thị \`•••• 1234\` nhưng API gửi số đầy đủ thì việc che chỉ ở giao diện không đạt yêu cầu hạn chế cung cấp dữ liệu. Ghi rõ test chứng minh **không có giá trị thô trong phản hồi** hay chỉ chứng minh **giá trị không hiển thị**.

## 10. Bằng chứng cho retention, xóa và khôi phục

Kiểm thử xóa dữ liệu cần gắn với **mốc tính thời hạn, phạm vi bản sao và ngoại lệ có căn cứ**.

| Điểm cần chứng minh | Ca thử | Bằng chứng |
| --- | --- | --- |
| Tính đúng hạn | Tạo bản ghi giả với thời điểm thuộc các phía của ngưỡng TTL | ID fixture, phiên bản policy, kết quả trước/sau job |
| Không xóa quá sớm | Bản ghi chưa hết hạn vẫn tồn tại đúng quy tắc | Assertion và thống kê đối soát |
| Xóa ở kho chính | Bản ghi hết hạn không còn trong DB theo phạm vi | Query kết quả tổng hợp, job receipt |
| Xóa ở index/cache | Không tìm/đọc được bản ghi sau purge | Truy vấn search/cache bằng ID giả |
| Bản xuất và consumer | Bản copy thuộc phạm vi quản lý được xử lý đúng | Biên bản đối soát hoặc kết quả job downstream |
| Sao lưu | Hạn tồn tại và quá trình phục hồi không phục vụ lại dữ liệu hết hạn | Kiểm tra lifecycle và kiểm thử restore có kiểm soát |
| Ngoại lệ bảo toàn | Hold hợp lệ giữ đúng tập bản ghi cần thiết | Test scope của hold, người duyệt, ngày rà soát |
| Bên thứ ba | Bên nhận thực hiện nghĩa vụ xóa tương ứng | Xác nhận hoặc bằng chứng theo hợp đồng và phạm vi có thể kiểm chứng |

### Thiết kế test tránh chờ thời gian thật

Ví dụ logic sử dụng đồng hồ có thể tiêm vào:

~~~java
// Minh họa logic; repository, policy và fixture cần triển khai cụ thể.
public final class RetentionPolicy {
    private final Clock clock;

    public RetentionPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant eventTime, Duration ttl) {
        Instant deadline = eventTime.plus(ttl);
        return !deadline.isAfter(clock.instant());
    }
}

@Test
void expirationIsDeterministic() {
    Clock fixed = Clock.fixed(
        Instant.parse("2026-11-30T00:00:00Z"), ZoneOffset.UTC);
    RetentionPolicy policy = new RetentionPolicy(fixed);

    assertTrue(policy.isExpired(
        Instant.parse("2026-11-20T00:00:00Z"), Duration.ofDays(7)));
    assertFalse(policy.isExpired(
        Instant.parse("2026-11-29T00:00:00Z"), Duration.ofDays(7)));
}
~~~

Đoạn test kiểm tra **logic thời hạn** chứ chưa chứng minh các kho thực tế đã xóa. Cần kiểm thử tích hợp với scheduler/job, trạng thái retry, index, backup và nhà cung cấp. Nếu retention tính theo thời điểm kết thúc hợp đồng hoặc đóng vụ việc, không được thay nhầm bằng timestamp sự kiện chỉ vì code dễ triển khai hơn.

### Kiểm thử sau restore

Một test quan trọng là khôi phục bản sao thử nghiệm rồi áp lại quyền, chính sách xóa và retention hiện hành trước khi phục vụ truy vấn. Nếu bản ghi đã hết hạn xuất hiện trở lại, test phải ghi **FAIL** và nêu phạm vi, không che giấu vì bản ghi đã bị xóa ở môi trường chính.

Khi không thể xóa trực tiếp từng bản ghi trong một loại backup, bằng chứng cần mô tả **thời hạn tồn tại tối đa, quyền truy cập, quy tắc vòng đời và cơ chế xử lý khi khôi phục**. Đừng tuyên bố “đã xóa hoàn toàn mọi bản sao” khi còn phụ thuộc chưa xác minh.

## 11. Bằng chứng thực hiện quyền của chủ thể dữ liệu

Đối với yêu cầu truy cập, sửa, xóa, rút lại đồng ý hoặc quyền khác theo pháp luật áp dụng, test cần kiểm tra **quy trình đầu cuối** thay vì chỉ một API riêng lẻ.

Ví dụ một bài kiểm thử quyền xóa:

1. Tạo tài khoản giả với hồ sơ, sự kiện và bản ghi phụ trong những kho dự kiến.
2. Tạo yêu cầu xóa qua kênh được hỗ trợ; xác minh người yêu cầu tương xứng với độ nhạy cảm của thao tác.
3. Kiểm tra quy trình nhận diện phạm vi dữ liệu và các nghĩa vụ cần giữ hợp lệ, không tự động xóa mọi chứng cứ bất kể căn cứ.
4. Theo dõi yêu cầu qua các bước phân công, xử lý, đối soát downstream, thông báo cho bên nhận và phản hồi cho người dùng.
5. Kiểm tra kết quả tại các kho trong phạm vi, với ID giả, không chỉ quan sát trạng thái ticket.
6. Thử gửi yêu cầu không có quyền cho tài khoản người khác để bảo đảm không xóa sai và không tiết lộ nội dung.
7. Kiểm tra hồ sơ chứng minh xử lý yêu cầu **không chứa lại dữ liệu cá nhân vừa được xóa**.

| Quyền/quy trình | Ca thử cần có | Rủi ro nếu chỉ kiểm tra UI |
| --- | --- | --- |
| Truy cập dữ liệu | Trả đủ dữ liệu thuộc phạm vi, che thông tin bên thứ ba theo luật | Bỏ sót dữ liệu downstream hoặc lộ người khác |
| Sửa dữ liệu | Sửa nguồn và lan truyền đến các bản sao liên quan | UI đúng nhưng search/consumer còn dữ liệu cũ |
| Xóa | Kiểm tra các kho và ngoại lệ giữ hợp lệ | Chỉ ẩn tài khoản |
| Rút lại đồng ý | Chặn xử lý tiếp tục theo mục đích liên quan | SDK/server-side vẫn thu thập |
| Hạn chế/phản đối | Trạng thái hạn chế được áp tại mọi điểm xử lý có liên quan | Một microservice bỏ qua trạng thái |

Không tự điền các **thời hạn pháp lý** chung vào ca thử khi chưa xác định quốc gia, vai trò xử lý, loại yêu cầu và quy định cụ thể. Tiêu chí thời hạn trong test phải lấy từ policy đã được phê duyệt.

## 12. Bằng chứng cho bên thứ ba, nhà cung cấp và luồng chia sẻ

Một ứng dụng có thể gửi dữ liệu cho email provider, fraud SDK, analytics, cloud support hoặc hệ thống báo cáo. Kiểm thử nội bộ chứng minh rằng **ứng dụng đã gửi trường nào**; nó không tự chứng minh nhà cung cấp **đã xóa đúng hạn**, **không dùng dữ liệu cho mục đích riêng** hoặc **không chuyển cho subprocessor**.

Các loại bằng chứng nên kết hợp:

- **Kỹ thuật:** request/event payload bằng dữ liệu giả, danh sách domain nhận, cấu hình SDK, schema đã lọc PII.
- **Hợp đồng/quản trị:** vai trò các bên, mục đích xử lý, nhà thầu phụ, nơi xử lý, yêu cầu bảo mật và retention.
- **Vận hành:** kết quả kiểm tra quyền của tài khoản tích hợp, xác nhận xử lý xóa, bằng chứng sự cố hoặc đánh giá định kỳ theo thỏa thuận.
- **Kiểm tra tính thực tế:** đối chiếu tài liệu vendor với lưu lượng và cấu hình thực, vì SDK có thể tự gửi metadata không được mô tả trong payload do lập trình viên xây dựng.

Khi có giới hạn không thể tự kiểm chứng hệ thống của vendor, phải nêu rõ **độ tin cậy, nguồn bằng chứng và phần còn phụ thuộc vào cam kết bên ngoài**. Không biến lời quảng cáo “privacy compliant” thành bằng chứng đã thử nghiệm.

## 13. Dữ liệu thử nghiệm phải bảo vệ quyền riêng tư

Một lỗi phổ biến là dùng dữ liệu khách hàng thật để chứng minh hệ thống bảo vệ dữ liệu khách hàng. Chính bài test lúc đó tạo thêm bản sao và đường tiếp xúc dữ liệu cần quản lý.

### Dùng dữ liệu tổng hợp (synthetic) làm mặc định

Tạo tài khoản, địa chỉ và định danh không thuộc cá nhân thật, có nhãn test rõ, để thử các tình huống:

- Nhiều tenant/role/quan hệ sở hữu;
- Hồ sơ có trường nhạy cảm **giả lập**, dữ liệu thiếu và dữ liệu biên;
- Các quyền đồng ý khác nhau;
- Dữ liệu đã hết hạn/chưa hết hạn và hold ngoại lệ;
- Người giám hộ/trẻ em là **thực thể giả** với quy trình phù hợp;
- Bản ghi đã chia sẻ cho service giả hoặc mock vendor.

Ví dụ fixture JSON:

~~~json
{
  "fixtureId": "synthetic-customer-42",
  "tenantId": "tenant-A",
  "displayName": "TEST PERSON 42",
  "email": "person42@example.test",
  "syntheticSensitiveField": "TEST-SECRET-MARKER-79B",
  "consent": {
    "productAnalytics": false,
    "advertising": false
  }
}
~~~

Miền \`example.test\` trong ví dụ được dùng nhằm tránh liên hệ tới email thật. Cần kiểm tra công cụ test không thực sự gửi email hoặc thông báo tới hệ thống ngoài nếu không có cơ chế mock. Với kiểm thử tích hợp bắt buộc chạm tới provider thật, dùng tài khoản thử được kiểm soát, hạn chế gửi dữ liệu và có kế hoạch xóa sau thử nghiệm.

Nếu trong trường hợp đặc biệt phải dùng dữ liệu thật, cần **mục đích, căn cứ, phê duyệt, bảo vệ môi trường, giới hạn người truy cập và lịch xóa** riêng; việc copy nguyên production database sang staging không tự trở thành hợp lệ chỉ vì tên môi trường là test.

### Những cách làm không đủ

- Đổi tên người thật nhưng giữ nguyên địa chỉ, số điện thoại, giao dịch.
- Chỉ hash ID trong một tập dữ liệu vẫn có thể liên kết và suy luận danh tính.
- Chụp nguyên màn hình chứa dữ liệu thật rồi đính vào ticket rộng quyền.
- Lưu request/response thô chứa token trong báo cáo kiểm thử lâu dài.

**Synthetic khác anonymous:** một fixture hoàn toàn giả do người thử tự tạo có thể không liên quan cá nhân thật, còn tập dữ liệu production đã “ẩn tên” vẫn có thể là dữ liệu cá nhân nếu còn khả năng tái nhận diện.

## 14. Bảo vệ chính bộ bằng chứng kiểm thử

Không phải mọi bằng chứng đều an toàn để chia sẻ rộng rãi. Một HAR file có thể chứa cookie, Authorization header, query string hoặc nội dung response. Ảnh màn hình có thể hiện địa chỉ, thông tin trẻ em, số tài khoản và tên người. Kết quả query có thể ghi lại toàn bộ bản ghi đang cố xóa.

### Các kiểm soát cần có

| Kiểm soát | Biện pháp |
| --- | --- |
| **Thu thập tối thiểu** | Ghi trạng thái, tên trường, số lượng và ID fixture thay cho giá trị cá nhân |
| **Redaction trước lưu** | Bỏ token, cookie, PII, raw body, đường dẫn nhạy cảm; kiểm tra sau redaction |
| **Phân loại** | Gắn nhãn độ nhạy của artifact và người được phép xem |
| **Phân quyền** | Quyền tối thiểu; tách artifact để developer xem với bằng chứng nhạy cảm cho reviewer |
| **Toàn vẹn** | Hash/checksum và quản lý phiên bản/đường dẫn khi cần; không coi hash là che nội dung |
| **Truy xuất** | Audit người đã xem, tải hoặc xuất bằng chứng theo phạm vi thích hợp |
| **Retention** | Hạn lưu theo mục đích kiểm toán và nghĩa vụ đã xác định; xóa bản sao phụ |
| **Chia sẻ ngoài** | Chỉ đưa nội dung cần thiết cho auditor/vendor/đối tác theo quyền và hợp đồng |
| **Sự cố** | Có đường xử lý nếu chính artifact bị lộ hoặc chứa dữ liệu nhạy cảm ngoài dự kiến |

**Lưu ý:** tính hash một artifact dùng để kiểm tra tính toàn vẹn không mã hóa hoặc ẩn danh nội dung bên trong. Nếu file gốc chứa dữ liệu bí mật, người có quyền đọc file vẫn xem được dữ liệu đó.

### Hai lớp bằng chứng

Một thiết kế hữu ích là:

1. **Báo cáo tổng hợp ít nhạy cảm:** test ID, kết quả, số lượng, policy version, checksum, vấn đề còn mở.
2. **Hiện vật kỹ thuật truy cập hạn chế:** network trace chi tiết, ảnh hoặc log đã lọc ở mức cần thiết cho kiểm tra chuyên sâu.

Hai lớp được liên kết qua Evidence ID. Không cần đưa file gốc vào mọi hệ thống issue tracker, chat, email hoặc bản xuất báo cáo.

## 15. Tự động hóa và CI/CD: pass phải có phạm vi

Tích hợp test vào CI giúp phát hiện sớm regression khi thêm API, đổi schema, cập nhật SDK hoặc sửa chính sách. Nhưng cần xác định **điều kiện nào làm fail build**, điều nào chỉ cảnh báo và ai phê duyệt ngoại lệ.

Ví dụ một pipeline minh họa:

~~~yaml
# Pseudocode CI: không phải cấu hình có thể chạy trực tiếp.
stages:
  - unit
  - privacy-integration
  - evidence-review

privacy-integration:
  requires:
    - unit
  environment: synthetic-staging
  run:
    - authorization-negative-tests
    - response-allowlist-tests
    - consent-network-tests
    - logging-marker-tests
    - retention-policy-tests
  artifacts:
    summary: privacy-test-summary.json
    restricted: secure-evidence-store
  failOn:
    - unauthorized-data-returned
    - forbidden-telemetry-request
    - sensitive-marker-in-logs
~~~

Trong dự án thực, cần ánh xạ các tên công việc vào công cụ build và runner, hạn chế quyền đọc artifact CI, lọc output, tránh upload secret. Các kiểm thử như xóa ở vendor, sao lưu và xử lý yêu cầu quyền cá nhân có thể cần **kiểm thử tích hợp riêng hoặc kiểm tra định kỳ**, không nhất thiết chạy toàn bộ trên mỗi commit.

### Nguyên tắc của một release gate

- Các kiểm thử **quyền truy cập, rò rỉ trường nhạy cảm, consent bắt buộc hoặc dữ liệu vượt mục đích** là những ứng viên cho điều kiện chặn phát hành.
- Test flaky không được tự động đánh dấu PASS; ghi tình trạng và lý do, điều tra nguyên nhân.
- Nếu môi trường test không đại diện production, ghi rõ kết luận có giới hạn và yêu cầu kiểm tra bổ sung.
- Việc bỏ qua test phải có lý do, owner, thời hạn khắc phục và quyết định rủi ro theo thẩm quyền.
- Dữ liệu hoặc số liệu sản phẩm thay đổi theo thời gian cần điều kiện test ổn định, fixture xác định và logic clock giả khi thích hợp.

## 16. Kết nối bằng chứng với DPIA/PIA và kiểm toán

**DPIA/PIA** xác định mục đích, luồng dữ liệu, nguy cơ và biện pháp giảm rủi ro. Bằng chứng kiểm thử cho biết biện pháp nào đã được **triển khai và kiểm chứng**. Không nên chỉ ghi “đã kiểm soát quyền” trong DPIA nếu chưa có kết quả thử API trên đúng phạm vi.

Một hồ sơ liên kết có thể theo chuỗi:

~~~text
DPIA-R-07 (người dùng A có thể xem hồ sơ B)
    -> PRIV-AUTH-04 (đọc chỉ trong tenant và quyền được giao)
    -> CONTROL-API-01 (object + field authorization ở service)
    -> TEST-AUTH-NEG-12 (cross-tenant / cross-assignment requests)
    -> EVD-2026-024 (kết quả test, policy v5, build 2.4.0)
    -> REVIEW-2026-014 (kết luận và rủi ro còn lại)
~~~

### Reviewer cần kiểm tra gì?

1. Yêu cầu và phạm vi xử lý dữ liệu có khớp với mục đích trong DPIA không?
2. Test có cả positive/negative cases và data fixture đại diện không?
3. Phiên bản code, cấu hình và policy có tương ứng bản phát hành dự kiến không?
4. Bằng chứng có toàn vẹn, đủ chi tiết và không chứa dữ liệu cá nhân thừa không?
5. Kết luận test có vượt quá phạm vi thực thi không?
6. Những đường dữ liệu ngoài phạm vi test (vendor, backup, mobile SDK) đã được bổ sung bằng chứng khác hoặc ghi rõ thiếu chưa?
7. Các test FAIL, SKIPPED, UNKNOWN và rủi ro tồn dư đã có quyết định xử lý chưa?

**Bằng chứng không thay thế phê duyệt.** Kết quả kỹ thuật là đầu vào để người có thẩm quyền quyết định chấp nhận, trì hoãn, sửa kiến trúc hoặc cần tham vấn thêm theo quy định áp dụng.

## 17. Tình huống thực hành: API quyền riêng tư của nền tảng học tập

**Bối cảnh:** một dự án Java/Spring Boot cho phép học viên tạo hồ sơ, phụ huynh quản lý một số thông tin và nhân viên hỗ trợ xử lý yêu cầu. Hệ thống có analytics, tìm kiếm, Redis cache, PostgreSQL, job xóa và dịch vụ email. Nhóm sản phẩm muốn phát hành chức năng “Xóa tài khoản”.

**Báo cáo ban đầu:** “QA PASS — click Xóa, màn hình không còn dữ liệu.”

**Khoảng trống:** báo cáo chưa nêu phạm vi, phiên bản, trạng thái thực tế của database, cache, index, backup, email provider, audit log hoặc ngoại lệ lưu giữ; cũng chưa chứng minh rằng người dùng không thể xóa tài khoản của người khác.

### Kế hoạch bổ sung bằng chứng

| Test ID | Hành động | Tiêu chí chấp nhận | Bằng chứng phù hợp |
| --- | --- | --- | --- |
| DEL-01 | Người dùng gửi yêu cầu xóa tài khoản của chính mình | Yêu cầu được xác minh và xử lý | Workflow test + trạng thái |
| DEL-02 | Người dùng A yêu cầu xóa tài khoản B | Không xóa B; không tiết lộ dữ liệu B | API negative response + DB assertion |
| DEL-03 | Sau xử lý, truy vấn dữ liệu ở DB chính | Dữ liệu thuộc phạm vi xóa không còn | Query tổng hợp trên fixture |
| DEL-04 | Kiểm tra Redis/search index | Không còn bản sao hết hạn trong phạm vi | Kết quả cache/index test |
| DEL-05 | Kiểm tra analytics/event queue | Không tiếp tục tạo bản mới trái chính sách | Schema check + test consumer |
| DEL-06 | Kiểm tra hệ thống gửi email | Bên nhận xử lý theo hợp đồng và trạng thái yêu cầu | Vendor integration evidence/confirmation |
| DEL-07 | Khôi phục từ backup thử nghiệm | Dữ liệu đã xóa không được phục vụ lại khi restore | Biên bản restore và đối soát |
| DEL-08 | Kiểm tra audit và biên bản xóa | Chỉ giữ chứng cứ cần thiết, không chứa payload vừa xóa | Audit schema + masked artifact |
| DEL-09 | Kiểm tra trường hợp có nghĩa vụ lưu hợp lệ | Dữ liệu được bảo toàn đúng phạm vi và hạn; không sử dụng ngoài mục đích | Policy/hold test và quyết định |
| DEL-10 | Chạy lại sau đổi schema | Bản sao/field mới không bị bỏ sót | Regression report và policy version |

**Quyết định mẫu:** DEL-01 đến DEL-04 đạt; DEL-05 chưa đủ kết quả; DEL-06 phụ thuộc xác nhận vendor; DEL-07 chưa chạy. Kết luận đúng không phải “đã chứng minh xóa hoàn toàn”, mà là **đã xác minh một phần, còn khoảng trống cần xử lý trước khi đưa ra cam kết về toàn bộ vòng đời**.

### Câu hỏi tự đánh giá

1. Nếu UI đã ẩn số điện thoại, nhưng Network response vẫn có số thật, bằng chứng nào có giá trị hơn cho yêu cầu “không gửi số đầy đủ”?
2. Một test PASS trên build tháng trước có thể dùng để nghiệm thu policy mới không?
3. Nếu data retention job xóa DB chính nhưng không xóa search index, kết quả privacy test cần ghi như thế nào?
4. Một HAR file chứa access token có an toàn để đính vào ticket rộng quyền không? Cần xử lý thế nào?
5. Nếu không truy cập được hệ thống bên thứ ba, nên trình bày giới hạn của bằng chứng ra sao?
6. Vì sao dữ liệu tổng hợp giả thường tốt hơn production dump đã xóa tên cho kiểm thử privacy?

## 18. Checklist đánh giá bộ bằng chứng trước phát hành

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Requirement | Yêu cầu privacy có mã, mục đích, nguồn và điều kiện chấp nhận |
| Traceability | Có liên kết yêu cầu/rủi ro → kiểm soát → test → evidence → reviewer |
| Phiên bản | Ghi commit/build, policy version, cấu hình feature flag và môi trường |
| Tính lặp | Có fixture, thao tác, kỳ vọng, kết quả và tiền điều kiện có thể tái hiện |
| Phạm vi | Các bề mặt UI/API/DB/log/cache/index/queue/vendor/backup được xét theo rủi ro |
| Quyền truy cập | Có positive/negative tests theo tenant, object, field và action |
| Consent/tracking | Kiểm tra trước đồng ý, từ chối, chấp thuận và rút lại trên các đường liên quan |
| Tối thiểu hóa | Kiểm tra payload, response, event, log, export và data mapping |
| Retention/xóa | Có mốc tính đúng, job test, downstream reconciliation và restore test nếu liên quan |
| Quyền của cá nhân | Quy trình xác minh yêu cầu, xử lý, ngoại lệ và phản hồi được kiểm thử |
| Tính toàn vẹn | Artifact có danh tính, vị trí, phiên bản và biện pháp chống sửa không được phép |
| Bảo vệ bằng chứng | Không chứa token, PII, ảnh giấy tờ hay payload thật khi không cần; quyền truy cập hạn chế |
| Phụ thuộc | Vendor và những phần không thể quan sát được ghi rõ nguồn/giới hạn |
| Kết quả | PASS/FAIL/SKIPPED/UNKNOWN được phân biệt; không chuyển lỗi thành PASS |
| Khắc phục | Test thất bại có owner, hạn, kế hoạch sửa và chạy lại |
| Nghiệm thu | Reviewer xem bằng chứng, ghi rủi ro tồn dư và quyết định theo thẩm quyền |
| Duy trì | Có trigger test lại khi đổi code, dữ liệu, SDK, mục đích, policy hoặc nhà cung cấp |

## 19. Ghi nhớ

- **Bằng chứng kiểm thử privacy không phải một nhãn PASS.** Nó mô tả yêu cầu, cách thử, môi trường, phiên bản, kết quả và giới hạn kết luận.
- **Bắt đầu từ quyền và rủi ro của cá nhân.** Dùng ma trận truy vết từ DPIA/PIA đến kiểm soát, test và hiện vật bằng chứng.
- **Kiểm tra nơi dữ liệu thật sự đi qua.** Không chỉ UI: cần xét API, field, log, analytics, cache, search, queue, export, backup và vendor theo phạm vi.
- **Bản thân bằng chứng cũng có vòng đời dữ liệu.** Dùng fixture tổng hợp, che token/PII, phân quyền, bảo vệ tính toàn vẹn và đặt retention.
- **Kiểm thử xóa và consent phải nhìn đầu cuối.** Một API thành công không chứng minh mọi bản sao đã xử lý hoặc mọi đường tracking đã dừng.
- **Privacy by Design cần kiểm chứng liên tục.** Bằng chứng phải gắn phiên bản, được rà soát độc lập khi cần và cập nhật khi chức năng, nhà cung cấp hoặc quy định thay đổi.
