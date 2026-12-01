# Xác định nhóm người dùng và đối tác cần được thông báo

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **người thực sự bị ảnh hưởng**, **người có khả năng bị ảnh hưởng**, **người cần hành động** và **người có nghĩa vụ phải được thông báo** trong một sự cố dịch vụ.
2. Phân đoạn người nhận theo **hành trình người dùng, sản phẩm, chức năng, khu vực, tenant, phiên bản, kênh tích hợp và mối quan hệ hợp đồng**; không dùng một tỷ lệ lỗi kỹ thuật để suy trực tiếp số khách hàng.
3. Kết hợp dấu hiệu từ metrics, tracing, synthetic, dữ liệu nghiệp vụ, hỗ trợ khách hàng và đối tác để lập **bản đồ ảnh hưởng có bằng chứng, thời điểm và độ chắc chắn**.
4. Chọn nhóm nhận thông báo **trực tiếp, qua status page, qua đầu mối doanh nghiệp/đối tác hoặc qua quy trình chuyên biệt**, đồng thời xác định chủ trì, người phê duyệt, kênh, lịch và khả năng gửi được.
5. Xử lý các trường hợp **chưa biết chính xác nhóm bị ảnh hưởng**, dữ liệu liên hệ không đầy đủ, sự cố lan rộng, nhiều sản phẩm/đối tác phụ thuộc nhau, dữ liệu nhạy cảm và yêu cầu thông báo theo hợp đồng hoặc pháp luật.
6. Ghi **audience decision log** để giải thích ai được chọn, ai chưa được chọn, bằng chứng nào, ai có quyền quyết định và khi nào cần đánh giá lại.
7. Thực hành xây dựng **ma trận đối tượng – tác động – nghĩa vụ – hành động – kênh – owner – mốc cập nhật**, đo mức bao phủ và dùng kết quả để cải tiến runbook truyền thông bên ngoài.

Bài thuộc chương **Truyền thông bên ngoài** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**. Năng lực này bao gồm phát hiện và phân cấp sự cố, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung **xác định đúng người dùng và đối tác cần nhận thông tin**; việc viết nội dung, phê duyệt và phát hành được kết nối với quyết định chọn nhóm nhận chứ không thay thế quy trình công bố của tổ chức.

> **Nguyên tắc:** Gửi thông báo đúng nghĩa là **đúng đối tượng, đúng mức chắc chắn, đúng kênh và đúng quyền**. Không im lặng với nhóm chịu ảnh hưởng chỉ vì chưa biết root cause; cũng không lấy danh sách “tất cả khách hàng” làm mặc định khi tác động mới chỉ giới hạn ở một vùng hoặc một luồng. Nghĩa vụ hợp đồng, bảo mật và pháp lý luôn cần được kiểm tra theo quy trình thực tế.

Các tên hệ thống, mốc thời gian, số liệu, ID và điều khoản trong tình huống bên dưới là **mô phỏng đào tạo**, không phải dữ kiện khách hàng thật hay ngưỡng thông báo bắt buộc áp dụng cho mọi doanh nghiệp.

---

## 1. Vì sao chọn người nhận là một quyết định Incident Command?

Trong sự cố, đội kỹ thuật thường có đủ công cụ để biết một API đang lỗi nhưng **chưa chắc biết ai cần được thông báo**. Ví dụ Checkout APAC tăng timeout; API được sử dụng bởi ứng dụng web, ứng dụng di động, đối tác tích hợp và một số doanh nghiệp lớn. Một lỗi tại endpoint có thể có nhiều hậu quả:

- Người mua trực tiếp thấy thanh toán không hoàn tất, không biết có nên thử lại.
- Merchant hoặc tenant doanh nghiệp thấy đơn hàng bị kẹt và cần cập nhật đội vận hành của họ.
- Đối tác API có cơ chế retry và có thể tạo giao dịch lặp nếu nhận hướng dẫn sai.
- Đối tác thanh toán là **bên tham gia khắc phục**, không nhất thiết là khách hàng bị ảnh hưởng.
- Account manager hoặc bộ phận hỗ trợ có nghĩa vụ cung cấp thông tin cho một nhóm khách hàng đã được xác định.
- Nhóm Legal/Privacy có thể cần xem xét một **đường thông báo chuyên biệt** nếu phát sinh dữ liệu cá nhân hoặc nghĩa vụ hợp đồng.

Một lời nhắn chung “Hệ thống gặp sự cố” có thể quá mơ hồ cho khách hàng cần quyết định, nhưng quá rộng với nhóm không bị ảnh hưởng. Việc xác định nhóm nhận vì vậy là **một workstream điều phối có owner và bằng chứng**, không chỉ bước cuối “điền To/CC” khi thông cáo đã viết xong.

### 1.1. Ba sai lầm đối nghịch

| Sai lầm | Hậu quả | Phản ứng đúng hơn |
| --- | --- | --- |
| **Chỉ thông báo sau khi biết root cause hoàn chỉnh** | Người chịu ảnh hưởng không biết tình hình, tiếp tục hành động có thể rủi ro hoặc liên tục hỏi hỗ trợ | Xác minh impact đủ tin cậy, phát thông tin về tác động và mốc tiếp theo theo quyền; root cause có thể để sau. |
| **Gửi hàng loạt cho mọi khách hàng vì đang SEV cao** | Gây nhiễu, làm mất niềm tin, lộ phạm vi chưa được xác minh, tăng tải hỗ trợ | Phân đoạn theo tác động/quan hệ/nghĩa vụ; chỉ dùng kênh rộng khi chính sách và mức ảnh hưởng phù hợp. |
| **Chỉ gửi cho người mà công cụ monitoring gắn nhãn impacted** | Bỏ sót nhóm gián tiếp, đối tác API, khách hàng thiếu telemetry hoặc nghĩa vụ hợp đồng | Đối chiếu nhiều nguồn, đánh dấu khả năng bị ảnh hưởng và kiểm tra ma trận nghĩa vụ riêng. |

Mức severity có thể kích hoạt **quy trình truyền thông** nhưng không tự động trả lời **danh sách người nhận**. Một tình huống tác động giới hạn vẫn có thể cần thông báo đối tác theo hợp đồng; một tình huống nghiêm trọng rộng có thể cần status page và thông báo trực tiếp cho nhóm phải hành động.

### 1.2. Phân biệt “bị ảnh hưởng” và “cần được thông báo”

Hai tập này có liên quan nhưng không đồng nhất:

- **Bị ảnh hưởng trực tiếp:** hành trình của họ đang thất bại hoặc kết quả giao dịch không chắc chắn.
- **Có khả năng bị ảnh hưởng:** giao dịch/tenant/region thuộc phạm vi nghi vấn nhưng chưa đủ dữ kiện kết luận.
- **Cần hành động:** bên nhận phải tạm dừng retry, kiểm tra trạng thái, dùng workaround đã duyệt hoặc thông báo cho người dùng cuối của họ.
- **Có quyền hoặc nghĩa vụ nhận tin:** bên có điều khoản liên lạc, SLA, quy trình thông báo hoặc vai trò điều phối dù tác động trực tiếp chưa được xác minh.
- **Cần biết nội bộ:** IC, CS, Security, Legal, Sales/Account; đây không tự động là người nhận **bên ngoài**.
- **Không thuộc phạm vi:** chưa có bằng chứng bị ảnh hưởng, nhưng cần phân biệt với **thiếu quan sát**.

Một đối tác cung cấp hạ tầng có thể nằm ở tập “cần phối hợp khắc phục”, còn một merchant tích hợp API nằm ở tập “cần biết để điều chỉnh nghiệp vụ”; hai loại thông điệp và kênh liên lạc khác nhau.

## 2. Lập bản đồ các nhóm người nhận bên ngoài

Không có một danh sách nhóm khách hàng chung cho mọi sản phẩm. Bắt đầu từ **luồng nghiệp vụ và sơ đồ mối quan hệ dịch vụ**, sau đó gắn đúng đối tượng hợp lệ.

### 2.1. Taxonomy tham khảo

| Nhóm | Họ có thể trải nghiệm điều gì? | Đầu mối/kênh thường được xem xét |
| --- | --- | --- |
| **Người dùng cuối trực tiếp** | Không đăng nhập, không đặt hàng, thấy timeout hoặc trạng thái không chắc chắn | In-app banner, trang trạng thái, email/push có quyền, CS theo quy trình. |
| **Quản trị viên tenant/doanh nghiệp** | Nhiều người dùng trong tổ chức bị gián đoạn, cần điều phối vận hành | Admin portal, liên hệ sự cố đã đăng ký, Customer Success/Account owner. |
| **Merchant/đơn vị bán hàng** | Đơn hàng/chuyển tiền không hoàn tất, cần xử lý giao dịch tồn | Kênh B2B có phê duyệt, cổng merchant, contact theo hợp đồng. |
| **Đối tác tích hợp API/SDK/webhook** | Nhận lỗi API, callback trễ, retry có thể gây side effect | Developer status, webhook thông báo sự cố, partner operations contact. |
| **Đối tác xử lý thanh toán/vận chuyển/danh tính** | Có phụ thuộc hai chiều, cần phối hợp kiểm chứng và thay đổi an toàn | Bridge/ticket đối tác, kênh vận hành có ủy quyền. |
| **Đại lý/reseller/distributor** | Cần chuyển tiếp thông tin cho khách hàng cuối theo ranh giới trách nhiệm | Đầu mối partner manager, portal, mẫu dành cho chuyển tiếp đã duyệt. |
| **Khách hàng có nghĩa vụ hợp đồng riêng** | Cần thông báo hoặc bản cập nhật theo yêu cầu đã thỏa thuận | Danh bạ contact hợp đồng, CSM, kênh được ghi trong thỏa thuận. |
| **Bên có nghĩa vụ thông báo pháp lý/quy định** | Có thể được thông tin theo trigger pháp lý cụ thể | Legal/Privacy/Security và quy trình chính thức, không dùng gửi đại trà. |
| **Công chúng hoặc báo chí** | Có thể thấy tình trạng dịch vụ hoặc tác động lan rộng | Status page/PR được phê duyệt; không mặc định mọi incident cần họp báo. |

Bảng này liệt kê **ứng viên** để đánh giá. Không tự ý gửi email cho tất cả các nhóm. Quyết định thực tế phải dựa trên tác động, hợp đồng, tính nhạy cảm, khả năng liên hệ và quyền phát tin.

### 2.2. Người sử dụng dịch vụ không luôn là người mua hoặc người nhận thông báo

Trong B2B2C, công ty có thể bán nền tảng thanh toán cho một merchant; người mua hàng cuối là **end user** của merchant. Phải xác minh:

1. Ai có **quan hệ hợp đồng trực tiếp** với nhà vận hành?
2. Ai có **quyền và trách nhiệm thông báo cho người dùng cuối** theo thỏa thuận?
3. Việc công ty gửi trực tiếp cho end user có **được phép và có dữ liệu liên hệ hợp lệ** không?
4. Merchant cần **thông tin nào để tự hỗ trợ khách của họ**?
5. Có thông điệp **chung đủ an toàn** trên status page mà không làm lộ danh tính tenant không?

Một lỗi kỹ thuật có thể ảnh hưởng khách cuối, nhưng việc nhà cung cấp nền tảng **tự gửi** cho mọi khách cuối có thể không phù hợp quan hệ dữ liệu, thương hiệu hoặc nghĩa vụ. Cần phối hợp đúng merchant/đối tác và người có quyền.

### 2.3. Vendor và khách hàng là hai vai trò khác nhau

Nếu nhà cung cấp hạ tầng gây lỗi, nhóm Vendor Operations có thể cần mở ticket để yêu cầu khắc phục. Đó là **liên lạc điều phối phụ thuộc**; không được lấy nguyên văn tin cho khách hàng rồi gửi vendor, hoặc ngược lại. Vendor cần bằng chứng kỹ thuật được phép chia sẻ; người dùng cần thông tin tác động, biện pháp và mốc cập nhật.

## 3. Bắt đầu từ ảnh hưởng thực tế, không bắt đầu từ danh sách email

Trình tự khuyến nghị:

1. Mô tả **hành trình bị ảnh hưởng** bằng ngôn ngữ người dùng: đăng nhập, tìm kiếm, tạo đơn, thanh toán, nhận callback.
2. Khoanh **phạm vi kỹ thuật**: service, endpoint, region, route, phiên bản, loại client, dependency và khung thời gian.
3. Ánh xạ hành trình/phạm vi đó sang **tập tenant, nhóm khách, đối tác hoặc sản phẩm** thông qua nguồn được cấp quyền.
4. Kiểm tra **ngoại lệ và tác động gián tiếp**: retry, queue, vùng dự phòng, đồng bộ dữ liệu, khâu xử lý sau.
5. Gán **mức chắc chắn và rủi ro bỏ sót** cho từng nhóm.
6. Đối chiếu **nghĩa vụ thông báo** và trách nhiệm liên hệ, độc lập với quy mô lỗi.
7. Chốt **ma trận người nhận** có owner, approver và thời điểm đánh giá lại.

### 3.1. Tín hiệu nào giúp suy ra tập người bị ảnh hưởng?

| Nguồn | Có thể xác định | Giới hạn/cảnh báo |
| --- | --- | --- |
| **SLI/APM theo endpoint** | Request thất bại, latency, route, phiên bản, region | Request không phải người dùng duy nhất; sampling có thể làm sai mức độ. |
| **Synthetic theo user journey** | Hành trình kiểm thử không hoàn tất tại điểm đo | Không chứng minh mọi user trong vùng đều lỗi hoặc đều khỏe. |
| **Distributed traces/logs** | Luồng phụ thuộc và failure point cho một mẫu | Trace bị sampling; chứa định danh hoặc dữ liệu nhạy cảm cần phân quyền. |
| **Business events / audit** | Đơn hàng, giao dịch, webhook được nhận/commit/thất bại | Event có thể trễ hoặc trùng, cần reconciliation và định nghĩa trạng thái. |
| **Support tickets/CS** | Triệu chứng người dùng thấy, nhóm chưa có telemetry | Bias theo người gửi ticket, không dùng số ticket làm mẫu số toàn bộ. |
| **Tenant/account registry** | Mối liên hệ service, region, plan, chủ sở hữu hợp đồng | Registry có thể stale; dữ liệu contact có quyền sử dụng riêng. |
| **Partner integration inventory** | Đối tác sử dụng endpoint, webhook, callback mode nào | “Được đăng ký tích hợp” không chứng minh đã gửi giao dịch trong cửa sổ lỗi. |
| **Change/deployment history** | Version, feature flag, route vừa thay đổi | Trùng thời điểm không tự chứng minh cùng nguyên nhân. |
| **Vendor status/tickets** | Phạm vi thông báo từ phụ thuộc bên ngoài | Vendor có thể thiếu chi tiết hoặc cập nhật chậm; không phải ETA phục hồi của mình. |

Không lấy một nguồn riêng để kết luận “không có ai bị ảnh hưởng” khi dữ liệu đang thiếu. Ghi `TELEMETRY GAP` và đánh giá nguồn thay thế.

### 3.2. Mẫu số phải đúng

Ví dụ “18% lỗi” có thể là:

- 18% **request Checkout API** trong một cửa sổ.
- 18% **attempts thanh toán**, gồm nhiều lần retry của một người.
- 18% **merchant tenants** có ít nhất một lỗi.
- 18% **unique end users** có hành trình thất bại.

Bốn mẫu số không tương đương. Nếu biết 18% request lỗi nhưng chưa tính được người dùng duy nhất, bản thông báo nội bộ phải ghi “18% request” và để **số người dùng affected = UNKNOWN**. Không chuyển đổi sang 18% khách hàng.

### 3.3. Một record phân đoạn có chứng cứ

```text
[AUDIENCE IMPACT SEGMENT] INC-20260416-0042 | as_of 02:24Z
Service/journey: Checkout API / hoàn tất thanh toán.
Scope: APAC, mobile v5.x qua route A, 02:10–02:22Z.
Evidence: Gateway 5xx cao theo route <metrics>; synthetic checkout lỗi;
          audit cho thấy một phần request timeout vẫn có thể commit.
CONFIRMED: Luồng checkout qua route A có lỗi trong cửa sổ được đo.
ESTIMATED: Số merchant/tenant chịu ảnh hưởng cần đối chiếu registry.
UNKNOWN: Unique end users, mức độ giao dịch không chắc chắn và backlog.
Candidate audience: Merchant operations, tích hợp API qua route A,
                    người dùng cuối trong ứng dụng theo phạm vi policy.
Data owner: @impact-analyst (ACK); next review: 02:30Z.
Caution: Không replay giao dịch dựa trên suy đoán rằng timeout = thất bại.
```

Đây là **bản ảnh hưởng kỹ thuật/nghiệp vụ** để chọn người nhận, chưa phải quyết định phát hành tin bên ngoài.

## 4. Xây dựng ma trận phân đoạn có thể thực thi

Một ma trận tốt không chỉ liệt kê nhãn “khách hàng lớn” và “khách hàng nhỏ”; nó kết nối **đối tượng cụ thể với tác động, nghĩa vụ và con đường liên hệ**.

### 4.1. Sáu chiều nên kiểm tra

1. **Hành trình/chức năng:** login, checkout, payout, export, notification, webhook.
2. **Phạm vi phân phối:** vùng hạ tầng, quốc gia sử dụng, tenant, route, channel, version, tier.
3. **Mức độ tiếp xúc:** trực tiếp thấy lỗi, gián tiếp có backlog, chỉ có khả năng liên quan, chưa thấy ảnh hưởng.
4. **Quan hệ:** người dùng trực tiếp, B2B customer, merchant, integration partner, vendor, reseller.
5. **Nghĩa vụ/khả năng hành động:** điều khoản thông báo, cần ngưng retry, đối soát giao dịch, kích hoạt fallback, truyền tin tiếp.
6. **Đường liên hệ:** địa chỉ kỹ thuật, người quyết định nghiệp vụ, CS, portal, status page, webhook, kênh đặc thù.

### 4.2. Ma trận giả lập cho Checkout APAC

| Nhóm | Phạm vi và bằng chứng | Mức chắc chắn | Lý do cân nhắc gửi | Hình thức gợi ý |
| --- | --- | --- | --- | --- |
| **Merchant A/B sử dụng API route A** | Có attempts lỗi trong cửa sổ, mapping tenant được xác minh | Confirmed trong phạm vi đo | Họ cần xử lý đơn hàng và tránh retry thiếu kiểm soát | Đầu mối merchant operations + thông báo trực tiếp được duyệt. |
| **Merchant C dùng route B** | Không có lỗi cùng loại trong mẫu đang có, telemetry đầy đủ chưa được xác nhận | No observed impact, coverage to review | Theo dõi; có thể chịu ảnh hưởng gián tiếp qua callback chung | Có thể status page hoặc chưa gửi trực tiếp, theo policy và review tiếp. |
| **Mobile end users APAC v5.x** | Synthetic thất bại; chưa có tập contact người dùng hợp lệ | Potentially affected | Có thể cần hướng dẫn an toàn trong ứng dụng | Banner/in-app hoặc trang trạng thái theo quyền; không tự trích PII. |
| **Đối tác callback API P1** | Webhook trễ, backlog liên quan cùng incident | Confirmed delay | Hệ thống đối tác có retry và reconciliation riêng | Partner technical contact + developer status; nêu tránh thao tác rủi ro khi đã duyệt. |
| **Nhà cung cấp thanh toán V** | Dependency đang được điều tra, chưa xác nhận lỗi của họ | Relationship/needs investigation | Cần tương trợ kiểm chứng, không quy lỗi | Ticket/bridge vendor với dữ liệu được phép chia sẻ. |
| **Khách hàng enterprise hợp đồng E** | Tác động có thể ít nhưng có điều khoản thông báo riêng | Obligation check needed | Nghĩa vụ khách hàng có thể không phụ thuộc tỷ lệ lỗi lớn | CSM + contract owner/Legal xác minh trigger, contact và hạn. |
| **Khách ngoài APAC** | Chưa thấy lỗi trong synthetic giới hạn, monitoring có khoảng trống | Unknown in gaps | Tránh tuyên bố “không ảnh hưởng” quá phạm vi | Tiếp tục đánh giá; dùng status rộng nếu policy và scope phù hợp. |

**Không đọc bảng thành lệnh gửi.** Từng hàng cần một quyết định **SEND / HOLD / MONITOR / ESCALATE** có bằng chứng, approval và mốc xem lại.

### 4.3. Phân biệt trạng thái đối tượng với quyết định gửi

Một nhóm có thể là **CONFIRMED IMPACTED** nhưng **PENDING CHANNEL APPROVAL**, hoặc **POTENTIALLY IMPACTED** và **SEND GENERAL ADVISORY** theo policy. Tách hai trục:

- **Impact state:** CONFIRMED / LIKELY / POSSIBLE / NO OBSERVED IMPACT / UNKNOWN.
- **Communication state:** CANDIDATE / PENDING_REVIEW / APPROVED / SENT / DELIVERY_FAILED / MONITOR / SUPERSEDED.
- **Obligation state:** REQUIRED / POSSIBLY_REQUIRED / NOT_TRIGGERED / UNKNOWN — chỉ do người có thẩm quyền rà theo hợp đồng/pháp luật.

Không dùng trạng thái `NO OBSERVED IMPACT` như khẳng định an toàn tuyệt đối khi telemetry thiếu.

## 5. Quy trình quyết định chọn nhóm nhận thông báo

Chọn đối tượng là **một quyết định có ràng buộc quyền**, không phải phần việc mặc định của người trực chạy production.

### 5.1. Quy trình tám bước

**Bước 1 — Xác minh tác động:** IC/Impact Analyst nêu user journey, phạm vi, nguồn, thời gian và điều chưa biết.

**Bước 2 — Xác định tập ứng viên:** dùng service map, registry, partner inventory, CS, account relationship và hợp đồng.

**Bước 3 — Phân loại mức tiếp xúc:** impacted / potentially impacted / not observed / unknown, kèm độ tin cậy và dữ liệu còn thiếu.

**Bước 4 — Kiểm tra nghĩa vụ và rủi ro:** ai phải được thông báo theo policy, hợp đồng, luật/quy định hiện hành, quyền dữ liệu, bảo mật; ai cần hành động ngay để tránh side effect?

**Bước 5 — Chọn mục tiêu thông tin:** cảnh báo tác động, hướng dẫn an toàn, cập nhật status, yêu cầu đối tác phối hợp, hay thông báo phục hồi.

**Bước 6 — Chọn kênh và người nhận thực tế:** contact có thẩm quyền, danh sách đã được quản lý, kênh dự phòng, phạm vi hiển thị.

**Bước 7 — Duyệt và phát hành:** Communication Lead/Legal/Privacy/Partner owner theo quy trình quyết định và ghi dấu vết, không để kỹ sư tự gửi công khai.

**Bước 8 — Kiểm chứng và đánh giá lại:** delivery, bounce/ack, phạm vi tác động mới, mốc cập nhật tiếp; thêm/bớt audience bằng một quyết định có lịch sử.

### 5.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Phát hiện incident, xác minh impact có nguồn"] --> B["Liệt kê nhóm liên quan: tenant, users, partner, vendor"]
    B --> C["Phân loại confirmed / possible / unknown + data coverage"]
    C --> D{"Có nghĩa vụ thông báo hoặc rủi ro an ninh/dữ liệu?"}
    D -- "Có/chưa rõ" --> E["Legal/Privacy/contract owner đánh giá trigger và kênh"]
    D -- "Không xác định" --> F["Đánh giá ảnh hưởng và nhu cầu hành động"]
    E --> F
    F --> G{"Người nhận cần hành động hoặc có tác động cần biết?"}
    G -- "Có" --> H["Đề xuất tập nhận và thông điệp theo phạm vi"]
    G -- "Chưa chắc" --> I["MONITOR + owner, evidence gap và review point"]
    H --> J{"Contact, quyền dữ liệu, kênh và approver đã sẵn?"}
    J -- "Chưa" --> K["ESCALATE / giải quyết kênh, giữ nội dung chưa gửi"]
    J -- "Rồi" --> L["Duyệt nội dung + audience + lịch và phát hành"]
    K --> J
    L --> M["Kiểm tra delivery, phản hồi và log"]
    M --> N["Cập nhật impact/obligation và audience khi có bằng chứng mới"]
    I --> N
    N --> C
```

Sơ đồ không định nghĩa trigger pháp lý hoặc thời hạn chung. Khi xuất hiện dấu hiệu dữ liệu cá nhân/an ninh hay điều khoản thông báo, **không tự quyết “đợi chắc chắn rồi mới hỏi Legal”**; kích hoạt đầu mối và hướng dẫn liên quan đúng lúc.

### 5.3. Bốn quyết định thường gặp

| Quyết định | Khi nào hợp lý | Điều kiện cần ghi |
| --- | --- | --- |
| **SEND TARGETED** | Nhóm có impact hoặc nghĩa vụ rõ và contact hợp lệ | Phạm vi danh sách, mục đích, nội dung được duyệt, chủ gửi. |
| **SEND BROAD STATUS** | Ảnh hưởng rộng/chưa phân định hết nhưng cần cung cấp tình hình phù hợp policy | Kênh và mức công bố được duyệt, tránh nêu chi tiết không chắc chắn. |
| **HOLD / MONITOR** | Chưa đủ cơ sở gửi trực tiếp, không có nghĩa vụ đã xác định, có phép kiểm tra tiếp | Lý do, nguồn hiện có, rủi ro bỏ sót, owner và mốc xét lại. |
| **ESCALATE OBLIGATION / CHANNEL** | Nghĩa vụ không rõ, dữ liệu nhạy cảm hoặc contact/approval thiếu | Người có quyền, câu hỏi cần chốt, mốc và phương án giữ an toàn. |

**HOLD không phải bỏ qua mãi mãi.** Nếu nhóm chuyển từ possible sang confirmed, hoặc xuất hiện yêu cầu thông báo có thẩm quyền, ma trận phải được đánh giá lại ngay.

## 6. Ai chịu trách nhiệm quyết định và gửi?

Trong incident, nhiều người đóng góp dữ kiện nhưng **không ai tự động có quyền công bố** chỉ vì họ là kỹ sư chính. Trách nhiệm tham khảo:

| Vai trò | Đóng góp | Ranh giới |
| --- | --- | --- |
| **Incident Commander** | Chốt mục tiêu điều phối, severity/state theo policy, yêu cầu workstream audience, ưu tiên và mốc cập nhật | Không mặc nhiên có quyền phát thông cáo hoặc bỏ kiểm tra nghĩa vụ pháp lý. |
| **Impact Analyst / Service Owner** | Xác minh scope kỹ thuật/nghiệp vụ, phân đoạn tenant/endpoint/region, ghi độ chắc chắn | Không tự lấy contact thô hoặc công bố thông tin ngoài quyền. |
| **Communications Lead** | Đề xuất ma trận người nhận, biên tập nội dung, điều phối duyệt, phát và cập nhật theo kênh | Không tự suy root cause hoặc phê duyệt thay Legal/Privacy khi cần. |
| **Customer Success / Account Owner** | Xác nhận khách hàng doanh nghiệp, contact chính thức, nghĩa vụ phục vụ và ngữ cảnh tài khoản | Không tự hứa ETA, compensation hoặc giải pháp chưa được duyệt. |
| **Partner Manager / Partner Operations** | Xác định đối tác tích hợp, kênh vận hành, hành động phối hợp và cách chuyển tiếp cho downstream | Không chia sẻ logs/secrets hoặc buộc đối tác retry thiếu an toàn. |
| **Legal / Privacy / Security** | Đánh giá trigger, nghĩa vụ, quyền dữ liệu, kênh hạn chế và nội dung nhạy cảm | Cần dùng thẩm quyền thực tế; không suy từ bài học một mốc luật chung. |
| **Data/Payments Owner** | Xác nhận trạng thái giao dịch, an toàn retry và phạm vi đối soát | Không mặc định client timeout là giao dịch thất bại. |
| **Scribe / Timeline Keeper** | Giữ audience decision log, ai duyệt, danh sách phiên bản, mốc phát, phản hồi | Không biến dự thảo thành quyết định đã duyệt. |
| **Status Page / Delivery Operator** | Cập nhật kênh được duyệt, kiểm tra hệ thống gửi và phản hồi delivery | Gửi thành công kỹ thuật không đồng nghĩa người nhận đã đọc. |

Một người có thể kiêm vai nếu tổ chức cho phép, nhưng vẫn phải biết **ai chịu trách nhiệm phê duyệt audience, ai duyệt nội dung và ai thực sự phát**.

### 6.1. Quyền chốt đối tượng khác quyền chốt nội dung

Có thể đã xác định đúng **tenant A/B cần biết**, nhưng nội dung “nguyên nhân do đối tác V” chưa được chứng minh. Khi đó:

- Impact Analyst xác nhận nhóm A/B dựa trên evidence.
- Partner/Account owner xác nhận đầu mối hợp lệ.
- Comms chuẩn bị thông điệp tác động, không nêu giả thuyết root cause.
- Approver có thẩm quyền phê duyệt **cả danh sách người nhận và nội dung** theo quy trình.
- Operator gửi đúng phiên bản được duyệt.
- Scribe lưu dấu vết và lần cập nhật tiếp.

Không có chuyện “audience đã duyệt” đồng nghĩa có thể gửi bất kỳ nội dung gì.

## 7. Xác định nghĩa vụ thông báo mà không bịa quy định

**Nghĩa vụ thông báo** có thể phát sinh từ hợp đồng, chính sách hỗ trợ, điều khoản xử lý dữ liệu, cam kết vận hành, quy định theo lĩnh vực/khu vực hoặc sự kiện an ninh. Mỗi loại có **ngưỡng, đối tượng, thời điểm và người phê duyệt** khác nhau.

### 7.1. Danh mục cần tra, không phải ngưỡng mặc định

| Loại nguồn nghĩa vụ | Cần kiểm tra | Chủ trì xem xét thường gặp |
| --- | --- | --- |
| **SLA/Support agreement** | Sự kiện nào được coi là gián đoạn cần thông báo; contact; kênh; khung cập nhật | Account/Customer Success + chủ hợp đồng. |
| **Enterprise incident clause** | Dịch vụ và phạm vi khách hàng có trigger riêng không; có cần account-specific update? | Chủ hợp đồng/Legal/Comms. |
| **Data processing agreement** | Loại sự kiện về dữ liệu nào kích hoạt thông báo và quy trình nào | Privacy/Legal/Data Protection. |
| **Security incident playbook** | Dấu hiệu an ninh nào cần kênh riêng; thông tin nào được phép chia sẻ | Security + Legal/Privacy. |
| **Partner integration agreement** | Khi API/webhook suy giảm, ai thông báo cho ai và ai gửi downstream | Partner Operations/Contract owner. |
| **Regulatory/sector requirement** | Nghĩa vụ theo khu vực, loại dịch vụ, loại dữ liệu và sự kiện đã được xác định | Legal/Compliance và người có thẩm quyền. |
| **Public status policy** | Khi nào phải/bắt buộc công bố rộng, mức chi tiết và owner | Comms/Incident Management. |

Không tự suy “mọi SEV-1 phải gửi email trong X phút” hoặc “chưa xác nhận data breach thì không cần báo Security”. **Tra văn bản và người có thẩm quyền**; khi chưa rõ, ghi `OBLIGATION_REVIEW_PENDING` cùng người nhận và mốc xem lại.

### 7.2. Đường pháp lý/an ninh không thay thế bản tin dịch vụ thông thường

Một sự cố khả dụng có thể cần gửi status cho người dùng, trong khi một sự kiện dữ liệu nhạy cảm được đánh giá riêng. **Cùng incident ID không bắt buộc tất cả thông tin dùng cùng kênh.**

Ví dụ bên nhận thông báo về khả dụng có thể được biết “đang xác minh trạng thái thanh toán” trong khi chứng cứ truy cập trái phép còn được xử lý ở kênh hạn chế. Không công bố kết luận “dữ liệu bị lộ” từ một alert chưa được xác minh; cũng không che giấu thông tin bắt buộc khi người có thẩm quyền đã xác nhận cần thông báo.

### 7.3. Quy tắc khi chưa chắc điều khoản có áp dụng

```text
[OBLIGATION REVIEW] INC-20260416-0042 | as_of 02:29Z
Customer segment: Enterprise tenants ở APAC sử dụng Checkout API.
Possible source: Enterprise incident clause / partner service agreement.
Known: Một số tenant có attempts thất bại; phạm vi và contact đang xác minh.
Unknown: Điều khoản cụ thể nào kích hoạt thông báo bắt buộc cho từng tenant.
ASK: Contract owner + Legal/Privacy xác nhận nhóm, trigger, người nhận,
     kênh, thời điểm và mức thông tin được phép công bố.
Owner: @enterprise-csm (ACK); next review 02:35Z theo cadence diễn tập.
Safety: Không gửi dữ liệu tài khoản/transaction vào danh sách chung.
Alternative: Status update theo kênh công khai đã được phê duyệt nếu phù hợp.
Record: <incident> <audience-log>.
```

Mốc 02:35Z ở đây là **mốc phối hợp trong diễn tập**, không phải hạn pháp lý. Nếu chính sách yêu cầu báo ngay hoặc sớm hơn, thực hiện theo chính sách.

## 8. Chọn kênh phù hợp với nhóm và mục tiêu

**Kênh** không chỉ là “cách gửi nhanh nhất”. Kênh ảnh hưởng tới ai nhìn thấy, có xác thực, có lưu trữ, có yêu cầu ACK và có phù hợp quyền dữ liệu hay không.

### 8.1. Ma trận kênh tham khảo

| Kênh | Phù hợp khi | Cảnh báo |
| --- | --- | --- |
| **Public status page** | Tác động cần minh bạch rộng; người dùng có thể tự theo dõi; policy cho phép | Không tiết lộ tenant, chi tiết nhạy cảm hoặc hứa mọi vùng đều bị ảnh hưởng. |
| **Segmented status page / subscription** | Có thể chọn service/region/component, người đăng ký theo dõi | Kiểm tra mapping segment, tránh lọc nhầm hoặc không bao phủ người ngoài subscription. |
| **In-app banner / portal notice** | Người dùng đang ở luồng bị ảnh hưởng; cần hướng dẫn tại điểm thao tác | Đường ứng dụng có thể cũng đang lỗi; cần kênh dự phòng. |
| **Email tới admin/enterprise contact** | Thông điệp đủ chi tiết cho chủ tài khoản, có audit và lịch | Contact phải cập nhật, quyền sử dụng rõ, tránh CC lộ danh tính. |
| **Partner operations email/ticket/bridge** | Đối tác cần phối hợp kỹ thuật hoặc điều chỉnh hệ thống | Dùng đầu mối hợp lệ, không chuyển thông tin khách hàng khác. |
| **Developer status/webhook** | Đối tác tích hợp cần biết API/webhook bị ảnh hưởng và cập nhật tự động | Idempotency/retention/retry của kênh thông báo; xác minh subscriber và bảo mật. |
| **Customer Support/Account Manager** | Cần tương tác có ngữ cảnh hoặc liên hệ theo hợp đồng | Thông điệp chuẩn phải cập nhật theo SITREP; không tự phát nguyên nhân/ETA. |
| **SMS/push/phone escalation** | Tình huống được policy cho là cần chú ý trực tiếp, người nhận có quyền và contact hợp lệ | Chi phí, timezone, consent/quyền, xác thực, PII và hạn chế tần suất. |
| **Social media/PR** | Tác động công khai rộng hoặc cần giải thích theo chiến lược truyền thông được duyệt | Không thay thế thông báo hợp đồng hoặc kênh riêng; tránh công bố chưa xác minh. |
| **Kênh pháp lý/an ninh chuyên biệt** | Trigger thuộc Legal/Privacy/Security, yêu cầu chứng cứ và đối tượng riêng | Quyền truy cập, xác thực người nhận, dấu vết và nội dung phải được kiểm soát. |

Một sự cố có thể cần **nhiều kênh bổ sung nhau**: status page cho khả dụng, email tới merchant bị ảnh hưởng, partner ticket để phối hợp kỹ thuật. Không dùng kênh rộng làm lý do bỏ liên hệ trực tiếp nếu hợp đồng yêu cầu.

### 8.2. Kênh có thể hỏng cùng dịch vụ

Nếu sự cố là hệ thống đăng nhập, in-app banner sau login có thể **không đến người cần thông báo nhất**. Nếu email delivery cũng phụ thuộc một service đang lỗi, cần đường dự phòng được phê duyệt.

Trong audience plan, ghi **channel dependency**: người gửi, nơi công bố, trạng thái hệ thống gửi, phương án failover và cách xác minh delivery. Không tự phát tin từ tài khoản cá nhân khi kênh chính không hoạt động nếu chưa có quyền.

## 9. Quản trị danh bạ người nhận và bảo vệ dữ liệu

Xác định đúng tenant chưa đủ; phải tìm đúng **contact và quyền dùng contact cho mục đích sự cố**.

### 9.1. Contact registry cần gì?

- Định danh tài khoản/tenant/đối tác trong hệ thống có quyền.
- Vai trò người nhận: technical on-call, admin, account owner, security contact, billing, legal.
- Kênh ưu tiên cho **incident operations**, tách khỏi newsletter/marketing.
- Kênh dự phòng và thứ tự escalation theo thỏa thuận.
- Vùng/giờ liên hệ và ngôn ngữ ưu tiên nếu có.
- Trạng thái hợp lệ/cập nhật, ai chịu trách nhiệm làm mới.
- Quy tắc chia sẻ với reseller/đối tác và thông tin được phép phát.
- Bằng chứng đã nhận/đã gửi ở mức thích hợp, không phơi bày thông tin riêng tư trong COP chung.

**Không tự suy rằng consent marketing và quyền gửi thông báo sự cố là một.** Tính hợp lệ của mục đích liên hệ phụ thuộc quan hệ hợp đồng/pháp lý, chính sách và khu vực; Legal/Privacy cần xác nhận khi không rõ.

### 9.2. Nguyên tắc giảm thiểu dữ liệu

- Truy vấn **chỉ những trường cần cho phân đoạn**, tránh xuất danh sách người dùng thô nếu không cần.
- Nếu chỉ cần nói “tenant nhóm A bị ảnh hưởng”, dùng aggregated counts và contact owner có thẩm quyền.
- Không chia sẻ ID giao dịch, email cá nhân, token, key hoặc payload nhạy cảm trong kênh rộng.
- Khi dùng email nhiều người nhận, không để lộ danh sách contact của tenant khác qua To/CC.
- Đường dẫn báo cáo phải có phân quyền; không sao chép audit của một khách hàng cho khách hàng khác.
- Không tự dùng dữ liệu support chưa được phê duyệt để tạo danh sách marketing hoặc phát thông cáo ngoài mục đích incident.
- Giữ lịch sử gửi/approval theo quy định retention của tổ chức; không ghi dữ liệu nhạy cảm quá mức vào decision log.

### 9.3. Truy vấn phân đoạn chỉ mang tính minh họa

Ví dụ dưới đây là **SQL giả định trên mô hình dữ liệu không có thật** nhằm minh họa cách **đếm ảnh hưởng ở cấp tenant**. Không sao chép chạy production khi chưa biết schema, quyền, chi phí truy vấn, cách loại retry và quy tắc bảo vệ dữ liệu.

```sql
-- Giả sử request_events đã được chuẩn hóa và người chạy
-- có quyền chỉ đọc cho mục đích Incident Impact Analysis.
SELECT
    tenant_id,
    region,
    COUNT(*) AS checkout_attempts,
    SUM(CASE WHEN outcome = 'api_error' THEN 1 ELSE 0 END) AS api_errors
FROM request_events
WHERE event_time >= :window_start_utc
  AND event_time <  :window_end_utc
  AND product_journey = 'checkout'
  AND gateway_route = 'route_a'
GROUP BY tenant_id, region;
```

**Giới hạn:** `COUNT(*)` là số event trong mô hình ví dụ, **không phải số người dùng duy nhất**; có thể gồm retries và sampling. Kết quả cần đối chiếu event semantics, nguồn quan sát khác, quan hệ tenant/partner và các guardrail truy vấn production. Không đưa email hay dữ liệu thanh toán vào SQL để “tiện gửi”.

## 10. Khi không xác định được chính xác tập người bị ảnh hưởng

Thiếu bằng chứng không có nghĩa nhóm nào cũng an toàn, nhưng cũng **không biện minh cho việc phát tin tùy tiện**.

### 10.1. Bốn loại bất định

| Bất định | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Coverage gap** | Telemetry mobile offline thiếu, synthetic chỉ có một vùng | Ghi phạm vi chưa đo, hỏi CS/partner, dùng nguồn bổ sung; giữ segment POTENTIAL. |
| **Identity gap** | Biết route lỗi nhưng không ánh xạ được tenant do log ẩn danh | Huy động data/service owner được phép; không tự thu PII ngoài quyền. |
| **Causal uncertainty** | Có rollout gần thời điểm lỗi, chưa chứng minh nguyên nhân | Thông báo tác động đã xác minh, không gán lỗi cho rollout/vendor. |
| **Contact/obligation gap** | Registry thiếu partner on-call hoặc không rõ điều khoản | Escalate Partner/Legal, dùng kênh backup được duyệt, ghi nhóm có nguy cơ bỏ sót. |

### 10.2. Thông báo sớm dựa trên ảnh hưởng, không đợi RCA

Khi **người dùng đang thấy lỗi** hoặc cần hành động, Comms có thể đề xuất một **advisory có phạm vi** dù root cause chưa xác định:

```text
[PROPOSED IMPACT ADVISORY — PENDING APPROVAL]
Audience: Người dùng Checkout APAC qua kênh được phép.
Confirmed: Một số yêu cầu thanh toán có thể không hoàn tất như mong đợi.
Unknown: Độ rộng ảnh hưởng theo người dùng; trạng thái một số giao dịch.
Do not say: "Mọi giao dịch đã thất bại" hoặc "nguyên nhân do nhà cung cấp X".
Requested action: Nếu được Payments/Legal/Comms duyệt, hướng dẫn người
                  dùng kiểm tra trạng thái trước khi thử lại.
Next update: <mốc đã thống nhất, có múi giờ>.
```

Đoạn trên **chưa phải thông báo được phép phát**: trạng thái `PENDING APPROVAL` phải còn rõ đến khi người có quyền chốt cả phạm vi người nhận và nội dung. Hướng dẫn retry/payment cần kiểm tra tính an toàn theo nghiệp vụ và chính sách.

### 10.3. Gửi diện rộng khi nào?

Có thể cân nhắc status page hoặc tin rộng nếu:

- Nhiều nhóm/vùng bị ảnh hưởng và khó phân biệt ngay trong thời gian người dùng cần biết.
- Trang trạng thái của dịch vụ thường là nguồn công bố đáng tin theo policy.
- Không có dấu hiệu việc công bố rộng sẽ tiết lộ dữ liệu nhạy cảm hoặc tạo rủi ro an ninh.
- Người có quyền đã đánh giá audience, phạm vi và cách diễn đạt mức bất định.
- Có owner theo dõi phản hồi và kế hoạch **cập nhật sau** khi scope rõ hơn.

Nhưng “đăng status page” không tự thay thế **gửi trực tiếp** cho khách hàng/đối tác cần hành động hoặc có nghĩa vụ liên hệ riêng.

## 11. Đồng bộ danh sách người nhận khi ảnh hưởng thay đổi

Audience không phải danh sách tĩnh sau khi incident được tuyên bố. Blast radius, tình trạng transaction và quan hệ dependency có thể thay đổi.

### 11.1. Những sự kiện yêu cầu xem lại audience

- Sự cố lan sang region, endpoint, version, tenant hoặc loại client mới.
- Một nhóm tưởng bị ảnh hưởng được kiểm chứng không còn/không hề chịu tác động trong phạm vi đo.
- Phát hiện rủi ro data integrity làm thay đổi **hành động người nhận cần thực hiện**.
- Có đối tác downstream nhận callback trễ hoặc không nhận event, trong khi nhóm ban đầu chỉ thấy Checkout API.
- Một hành động mitigation gây tác dụng phụ sang dịch vụ/đối tác khác.
- Có thông tin mới về nghĩa vụ hợp đồng hoặc quy trình Legal/Privacy.
- Contact bị bounce, kênh delivery lỗi, tenant đổi chủ quản hoặc recipient đang vắng mặt.
- Sự cố phục hồi **không đồng thời** ở mọi vùng/segment.
- Incident mới được tách hoặc liên kết, có nguy cơ trùng thông báo.

### 11.2. Lưu phiên bản danh sách

Mỗi lần sửa audience plan phải ghi:

```text
[AUDIENCE DECISION DELTA] INC-20260416-0042 | audience-v3 | 02:39Z
Previous v2: Merchant A/B, mobile APAC users qua in-app advisory.
New evidence: Callback queue của Partner P1 trễ trong 02:20–02:35Z.
Added: Partner P1 operations contact, status = PENDING_APPROVAL.
Removed: Không có. Merchant C vẫn MONITOR vì coverage chưa đủ.
Reason: Partner P1 cần xác minh callback/retry safety, không chỉ API 5xx.
Approval needed: Partner owner + Comms, dữ liệu chia sẻ theo contract.
Next review: 02:45Z | Source: <queue-metrics> <partner-inventory>.
```

Không xóa phiên bản v2 khỏi lịch sử. Nếu sau này có câu hỏi “tại sao Partner P1 không được thông báo từ đầu?”, timeline có thể cho thấy **dữ kiện chỉ xuất hiện lúc 02:39Z** và ai đã quyết định thay đổi.

### 11.3. Tránh thông báo trùng

- Một tenant có thể vừa đăng ký status page vừa nằm trong email targeted; xác định đó là **hai kênh bổ sung** hay bị gửi hai lần cùng nội dung.
- Reseller và khách hàng cuối có thể trùng quan hệ; không tự gửi trực tiếp khi reseller mới là bên chịu trách nhiệm.
- Một đối tác có nhiều contact vai trò; phân biệt **technical action request** với **executive account update**.
- Khi gộp hai incident, giữ alias/ID và liên hệ lịch sử; không phát lặp tin mà không giải thích thay đổi.
- Một bản gửi trễ không nên ghi đè nội dung mới: dùng message version, audience version và `as_of`.

## 12. Thông điệp phải phù hợp đối tượng đã chọn

Bài tập trung vào xác định nhóm nhận; tuy nhiên **một phân đoạn chỉ có ý nghĩa khi biết người nhận cần thông tin gì**.

### 12.1. Thông tin chung tối thiểu

- Chức năng/tác động **đã xác minh** ở phạm vi phù hợp với người nhận.
- Tình trạng hiện tại: đang điều tra, đang giảm ảnh hưởng, đang xác minh khôi phục.
- Hành động người nhận **được khuyến nghị hoặc không nên làm**, chỉ khi chủ dịch vụ/đầu mối có quyền xác nhận an toàn.
- Phần chưa rõ được nêu đúng mức cần thiết; không gán root cause chưa xác minh.
- Kênh để biết thêm hoặc báo trải nghiệm khác và **thời điểm cập nhật tiếp theo**.
- Nội dung/kênh/đối tượng đã qua đúng quy trình phê duyệt.

### 12.2. Mẫu dành cho merchant bị ảnh hưởng

```text
[DRAFT — TARGETED MERCHANT UPDATE]
Audience: Các merchant đã được xác minh có attempts Checkout thất bại
          trong phạm vi APAC được chỉ định. Chỉ gửi sau approval.
Subject: Thông tin tình trạng xử lý Checkout tại APAC
Trong thời gian <cửa sổ đã xác minh>, một số yêu cầu thanh toán có thể
không hoàn tất như mong đợi. Đội ngũ đang giảm ảnh hưởng và đối soát
tình trạng giao dịch có kết quả chưa rõ.
Để tránh thao tác trùng, vui lòng thực hiện hướng dẫn tại <link an toàn
đã duyệt> hoặc liên hệ đầu mối hỗ trợ chính thức nếu cần kiểm tra đơn.
Chúng tôi sẽ cung cấp bản cập nhật tiếp theo vào <mốc và múi giờ>.
```

Không gửi lời khuyên “thử thanh toán lại ngay” khi chưa kiểm tra khả năng transaction đã commit và idempotency. Merchant có thể cần hướng dẫn đối soát khác người mua hàng cuối.

### 12.3. Mẫu dành cho đối tác tích hợp API

```text
[DRAFT — PARTNER TECHNICAL NOTICE]
To: <approved partner operational contact>
Incident: <external incident reference nếu policy cho phép>
Affected interface: Checkout API/webhook callback ở APAC trong phạm vi đo.
Observed: Tăng timeout trên một số attempts; callback có thể đến trễ.
Confirmed/unknown: Phần backlog đang được đối soát; chưa khẳng định
                   mọi timeout là giao dịch thất bại.
Required coordination: Giữ nguyên quy tắc retry/idempotency đã thỏa thuận;
                      không triển khai replay thủ công nếu chưa được xác nhận.
Partner action: Gửi ví dụ/correlation IDs qua kênh bảo mật được phê duyệt.
Next update: <timestamp UTC + timezone hiển thị>.
Contact: <partner incident channel>.
```

Chỉ dùng yêu cầu “không replay thủ công” khi chủ nghiệp vụ/đối tác đã phê duyệt hướng dẫn kỹ thuật. Không gửi transaction IDs thô vào kênh không xác thực.

### 12.4. Mẫu status page chung

```text
[DRAFT — STATUS PAGE]
Chúng tôi đang điều tra sự gián đoạn ảnh hưởng một số yêu cầu
Checkout tại khu vực APAC. Nhóm kỹ thuật đang triển khai các biện pháp
giảm ảnh hưởng và kiểm tra kết quả. Chúng tôi sẽ tiếp tục cập nhật
tình trạng tại trang này.
```

Nội dung cần dùng **scope đã biết**, không tuyên bố đã xác định nguyên nhân hay thời điểm khôi phục nếu chưa có căn cứ. Nếu status page có nhiều components/regions, chọn đúng component để người ngoài phạm vi không hiểu nhầm.

### 12.5. Mẫu yêu cầu phối hợp với vendor

```text
[VENDOR ESCALATION — RESTRICTED]
Reference: INC-20260416-0042 / <vendor ticket id>
Our impact: Checkout APAC timeout tại <interface được phép chia sẻ>.
Evidence: <redacted metrics/traces>, window 02:10–02:25Z.
Ask: Xác minh tình trạng dependency/region liên quan và phương án an toàn;
     cung cấp next update qua kênh vận hành đã đăng ký.
Security/data: Không gửi PII, tokens hay dữ liệu của tenant khác.
Owner: @vendor-liaison (ACK), next review <UTC timestamp>.
```

Thông điệp vendor nhằm **mở khóa xử lý**, không phải bản giải thích chính thức gửi cho khách hàng.

## 13. Thời điểm và lịch liên hệ phụ thuộc đối tượng

Câu hỏi **“ai cần nhận?”** đi cùng câu hỏi **“khi nào cần nhận để có ích hoặc đáp ứng nghĩa vụ?”**. Nhưng không tự đặt hạn pháp lý/hợp đồng từ kinh nghiệm chung.

### 13.1. Ba loại thời điểm

| Thời điểm | Ý nghĩa | Điều phối |
| --- | --- | --- |
| **First notice decision** | Đủ bằng chứng/trigger để quyết định nhóm cần tin sớm | IC/Comms/Legal/Partner owner theo policy; không đợi RCA nếu không cần. |
| **Recurring update** | Người nhận đã được hứa mốc tiếp hoặc policy yêu cầu cập nhật | Có owner, phiên bản thông điệp, mốc có múi giờ và nguồn SITREP. |
| **Recovery/closure notice** | Có bằng chứng nhóm đó đã phục hồi hoặc được chuyển monitoring | Xác minh riêng theo hành trình, backlog/dữ liệu, không suy từ một chart. |

Các nhóm khác nhau có thể có **mốc cập nhật khác nhau**. Một direct customer notice không thay lịch status page, và một đối tác API cần hành động khẩn có thể phải được liên hệ ngoài cadence thông thường.

### 13.2. Dùng UTC và IANA timezone

Ví dụ kịch bản ngày **16/04/2026**:

- 02:30 UTC là 09:30 ICT tại Việt Nam.
- Cũng là 03:30 BST tại London (đang áp dụng giờ mùa hè).
- Là 19:30 PDT **ngày 15/04** tại Los Angeles.

Trong audience plan, dùng `2026-04-16T02:30:00Z` là nguồn chuẩn; khi cần hiển thị bản địa, lưu timezone IANA như `Asia/Ho_Chi_Minh`, `Europe/London` và `America/Los_Angeles`. Không gửi lời hứa “cập nhật lúc 9:30” nếu đối tác ở nơi khác có thể hiểu khác ngày/múi giờ.

### 13.3. Đừng nhầm lịch cập nhật với ETA khôi phục

Nếu hiện chưa có ETA đáng tin, nói rõ **“cập nhật tiếp vào …”**, không “dịch vụ sẽ trở lại vào …”. Nếu ảnh hưởng mở rộng hoặc xuất hiện rủi ro dữ liệu, Comms phải đánh giá **gửi ngay theo sự kiện**, không chờ lịch hẹn.

## 14. Bản ghi quyết định audience có thể kiểm toán

Mỗi nhóm nhận có thể cần quyết định riêng. Bản ghi giúp bàn giao, tránh trùng gửi, phát hiện bỏ sót và giải thích sau sự cố.

### 14.1. Trường tối thiểu

| Trường | Nội dung |
| --- | --- |
| `incident_id / audience_version` | Liên kết tới sự cố và phiên bản quyết định đối tượng. |
| `segment_id / relationship_type` | Nhóm tenant, người dùng, merchant, partner, vendor hoặc nhóm pháp lý. |
| `scope / evidence / confidence` | Vì sao chọn nhóm, thời gian/phạm vi và độ tin cậy. |
| `obligation_review` | REQUIRED/POSSIBLE/NONE/UNKNOWN; nguồn và người có thẩm quyền. |
| `decision` | SEND_TARGETED, BROAD_STATUS, HOLD_MONITOR hoặc ESCALATE. |
| `recipient_source` | Registry hoặc đầu mối được phép, không chép contact thô vào log rộng. |
| `channel / backup_channel` | Kênh và cách liên lạc khi hỏng. |
| `content_version / approval` | Bản đã duyệt và người duyệt danh sách/nội dung. |
| `planned_at / sent_at` | Mốc dự kiến và mốc thực tế theo UTC. |
| `delivery_state / follow_up` | Phát được không, phản hồi/ack nếu yêu cầu, người xử lý bounce. |
| `review_trigger / owner` | Khi nào phải mở lại quyết định và ai chịu trách nhiệm. |

### 14.2. Ví dụ YAML vận hành

YAML sau là **mô hình minh họa**, không phải metadata của bài học hoặc schema chuẩn mọi nền tảng.

```yaml
incident_id: INC-20260416-0042
audience_plan_version: 3
as_of: "2026-04-16T02:39:00Z"
service: Checkout
incident_impact_source: "<official-sitrep>"
coordination:
  incident_commander: ic-oncall
  impact_owner: impact-analyst
  communications_owner: comms-lead
  approval_policy: "<internal-comms-policy-reference>"
segments:
  - segment_id: merchants-route-a-apac
    relationship: direct_b2b_customer
    impact_state: confirmed_in_observed_scope
    evidence_window: "2026-04-16T02:10:00Z/2026-04-16T02:22:00Z"
    evidence_url: "<tenant-aggregated-impact-report>"
    obligation_state: review_complete_by_contract_owner
    decision: SEND_TARGETED
    recipient_source: "<approved-customer-contact-registry>"
    channel: enterprise_incident_email
    backup_channel: account_owner_call
    content_version: merchant-update-v2
    recipient_list_approved: true
    content_approved: true
    approver_record_url: "<approval>"
    sent_at: "2026-04-16T02:36:00Z"
    delivery_state: dispatched_with_reconciliation_pending
    follow_up_owner: account-team
    next_update_at: "2026-04-16T03:00:00Z"
  - segment_id: integration-partner-p1
    relationship: api_partner
    impact_state: confirmed_callback_delay
    evidence_url: "<queue-metrics>"
    obligation_state: possible_check_in_progress
    decision: PENDING_REVIEW
    recipient_source: "<partner-operations-registry>"
    channel: partner_incident_ticket
    content_version: partner-update-draft-v1
    recipient_list_approved: false
    content_approved: false
    planned_review_at: "2026-04-16T02:45:00Z"
    follow_up_owner: partner-manager
  - segment_id: other-regions
    relationship: general_users
    impact_state: no_observed_impact_with_coverage_gaps
    evidence_url: "<region-synthetic>"
    obligation_state: unknown
    decision: HOLD_MONITOR
    review_reason: "Độ bao phủ quan sát ngoài APAC chưa đủ"
    review_at: "2026-04-16T02:50:00Z"
    follow_up_owner: impact-analyst
audience_decision_log: "<audience-decision-record>"
customer_status_url: "<approved-status-page>"
```

Bản ghi phân biệt **`sent_at`** với **`delivery_state`**. “Đã bấm gửi” không chứng minh mọi đối tượng đã nhận hoặc đọc, và `PENDING_REVIEW` không được suy thành approval.

### 14.3. Không để tự động hóa tự quyết nghĩa vụ

Hệ thống có thể:

- Tự tổng hợp segment từ dữ liệu đã được phê duyệt.
- Nhắc xem lại nhóm chưa rõ, mốc Comms, contact hard bounce.
- Cảnh báo audience version không khớp content version.
- Tạo draft hoặc kiểm tra một nhóm đã có lần gửi nào.

Nhưng không nên **tự suy nghĩa vụ pháp lý**, tự chấp thuận nội dung nhạy cảm, hoặc gửi cho tập người nhận mở rộng dựa trên một giả thuyết chưa được xác minh. Phải có kiểm soát quyền và audit theo chính sách.

## 15. Xác minh đã gửi đúng nhóm và đạt mục đích liên hệ

Việc lập ma trận chưa hoàn tất nếu không biết thông điệp có đến đúng người hay không.

### 15.1. Ba lớp xác minh

1. **Selection correctness:** nhóm người nhận có phù hợp evidence/obligation và không bỏ sót nhóm quan trọng?
2. **Delivery correctness:** nội dung phiên bản nào đã gửi, kênh có hoạt động, danh sách có đúng người, có bounce/failure/duplicate?
3. **Outcome usefulness:** người nhận cần hành động có hiểu và có đầu mối hỗ trợ không; có báo tác động mới hoặc câu hỏi cần IC đánh giá?

### 15.2. Các chỉ số tham khảo

| Chỉ số | Có ích để kiểm tra | Giới hạn |
| --- | --- | --- |
| Số/tỷ lệ segment có quyết định và owner | Độ đầy đủ công việc audience selection | Nhiều segment không đồng nghĩa đủ coverage. |
| Phạm vi tenant/region được ánh xạ bằng evidence | Vùng tối và khoảng trống telemetry | Không suy tỉ lệ affected end users từ tỉ lệ tenants. |
| Tỷ lệ nhóm có nghĩa vụ được chủ hợp đồng/Legal rà | Giảm bỏ sót trigger | Chất lượng rà soát quan trọng hơn dấu tick. |
| Tỷ lệ contact registry còn hợp lệ | Khả năng liên lạc | Địa chỉ hợp lệ không đồng nghĩa đúng vai trò/người trực. |
| Tỷ lệ gửi thành công kỹ thuật, bounce hoặc webhook failure | Phát hiện kênh hỏng | Delivered không bằng read/understood. |
| Thời gian từ impact xác nhận tới quyết định audience | Độ nhanh của quy trình | Không ép “gửi nhanh” vượt safety/privacy approval. |
| Số thông báo trùng/nhầm đối tượng được phát hiện | Chất lượng segment/dedupe | Cần xem quyền dữ liệu và cơ chế version. |
| Tỷ lệ bản tin có `as_of`, scope, next update | Tính khả dụng của thông tin | Đúng định dạng không đảm bảo tác động đã xác minh. |

Không dùng tỷ lệ mở email của từng cá nhân làm thước đo duy nhất; với một số kênh, không thể xác định người đã đọc. Khi thông điệp có **yêu cầu đối tác thực hiện thao tác kỹ thuật**, cần một cơ chế xác nhận thích hợp theo thỏa thuận thay vì suy từ trạng thái `DELIVERED`.

### 15.3. Khi contact không nhận được tin

```text
[DELIVERY EXCEPTION] INC-20260416-0042 | 02:43Z
Audience: Merchant B operations contact (approved group).
Content version: merchant-update-v2.
Channel: enterprise incident email.
State: Hard bounce, chưa xác nhận người có trách nhiệm đã nhận.
Action: Account owner kiểm tra contact dự phòng qua registry được duyệt;
        không tự lấy email cá nhân từ nguồn khác.
Owner: @merchant-csm (ACK), review 02:47Z.
Comms: Ghi vào delivery log; không đánh dấu audience này đã được thông báo.
```

Nếu nghĩa vụ liên hệ có mốc riêng, chuyển cấp theo chính sách khi kênh chính thất bại; không tự kéo dài hạn bằng cách nói “đã gửi rồi”.

## 16. Case study: Checkout APAC, merchant, end users và đối tác callback

Tình huống **mô phỏng** một nền tảng giao dịch đa tenant. Dịch vụ gồm Checkout API, Merchant Portal, Callback Queue và Payments Service. Người dùng mua hàng trực tiếp trên ứng dụng của merchant; một số merchant tích hợp API qua gateway.

### 16.1. Dữ kiện theo thời gian

| Giờ ICT | Diễn biến | Ý nghĩa chọn người nhận |
| --- | --- | --- |
| **09:10** | Gateway Checkout APAC tăng timeout/5xx trên route A | Biết ảnh hưởng kỹ thuật, chưa biết tập người dùng/merchant. |
| **09:14** | Synthetic Checkout mobile APAC thất bại; EU không thấy lỗi cùng dạng trong mẫu nhỏ | Cân nhắc status theo vùng; không kết luận EU hoàn toàn không ảnh hưởng. |
| **09:18** | Tenant-level report xác định Merchant A/B có attempts lỗi trong cửa sổ | Có tập B2B direct candidates với evidence, cần kiểm tra contact. |
| **09:20** | DB cho thấy một số client timeout nhưng giao dịch đã commit | Thông điệp không được bảo người dùng retry vô điều kiện. |
| **09:23** | Partner inventory cho biết P1 có callback qua queue dùng chung | P1 là candidate, chưa chứng minh callback bị trễ. |
| **09:25** | Customer Success xác nhận contact operations của Merchant A/B, hợp đồng enterprise E cần được rà | Chuẩn bị targeted contact; Legal/contract owner nhận task rà nghĩa vụ. |
| **09:30** | Comms/approver duyệt thông báo tác động có phạm vi; status page được cập nhật theo policy | Gửi nhóm đã duyệt, ghi phiên bản và mốc update. |
| **09:36** | Merchant B email hard bounce; Account owner kiểm tra contact backup | “Đã bấm gửi” chưa nghĩa Merchant B đã được thông báo. |
| **09:39** | Callback queue P1 tăng tuổi chờ theo metric, đối tác báo thiếu event | Chuyển P1 thành impacted candidate, đánh giá partner notice riêng. |
| **09:45** | Ops giảm 5xx Gateway nhưng một phần Checkout synthetic còn thất bại | Giữ thông báo “đang cải thiện”, chưa tuyên bố phục hồi. |
| **10:05** | Merchant A/B được đối soát giao dịch, P1 queue còn backlog | Không gộp trạng thái recovery của Merchant và Partner P1. |
| **10:30** | Verification đạt tiêu chí giả định của runbook cho từng segment | Comms đánh giá thông báo recovery theo phạm vi/đối tượng. |

Mốc/điều khoản trong case không phải hạn cố định. Từng đối tượng có thể có cadence, approver và trigger khác do chính sách.

### 16.2. Bản đồ đối tượng tại 09:25 ICT

| Segment | Bằng chứng hiện tại | Quyết định dự kiến | Ai chốt/chịu trách nhiệm? |
| --- | --- | --- | --- |
| **Merchant A/B** | Attempts lỗi trong phạm vi đo, registry xác nhận quan hệ | Đề xuất SEND_TARGETED sau duyệt | Impact Analyst + CSM + Comms. |
| **Người mua hàng của Merchant A/B** | Khả năng chịu ảnh hưởng, không có danh sách contact hợp lệ từ bên cung cấp | Kênh ứng dụng/merchant theo thỏa thuận, không tự gửi thẳng | Merchant owner + Comms/Privacy nếu cần. |
| **Merchant C** | Không thấy lỗi trực tiếp trong mẫu nhưng có dependency shared | HOLD_MONITOR, kiểm tra tiếp | Impact Analyst, mốc review. |
| **Partner P1** | Sử dụng callback queue chung, chưa có chứng cứ trễ | Candidate MONITOR rồi cập nhật khi có queue evidence | Partner Operations. |
| **Enterprise E** | Cần rà điều khoản riêng | ESCALATE obligation review | Contract owner/Legal. |
| **Người dùng ngoài APAC** | Synthetic không thấy lỗi trong mẫu giới hạn | Chưa targeted; status theo policy, đánh giá coverage | Service Owner + Comms. |

### 16.3. Trích đoạn điều phối

```text
09:18 [IMPACT FINDING] INC-20260416-0042
Tenant report cho thấy attempts Checkout lỗi của Merchant A/B qua route A,
khung 09:10–09:18 ICT. Không quy đổi sang số người dùng duy nhất.
Impact owner @impact-analyst, evidence <link>.

09:20 [DATA SAFETY FINDING]
Một số timeout đã commit; không hướng dẫn retry hàng loạt.
Partner/user guidance cần Payments owner và Comms approval.

09:25 [AUDIENCE REVIEW]
Candidates: Merchant A/B direct, end users qua merchant, Partner P1 monitor,
Enterprise E contract review, ngoài APAC coverage review.
Comms owner @comms-a; next decision 09:30 ICT.
Approval chưa có; không phát bản nháp.

09:30 [AUDIENCE DECISION v2]
SEND_TARGETED Merchant A/B theo contact đã kiểm tra, content merchant-v2.
PUBLIC STATUS theo scope APAC đã duyệt.
Partner P1 = MONITOR, obligation E = REVIEW_PENDING.
Decision approver <link>, delivery owner @comms-a.

09:36 [DELIVERY FAILURE]
Merchant B contact hard bounce. @merchant-csm gọi đường backup theo registry,
báo kết quả 09:43. Không đánh dấu Merchant B delivered.

09:39 [AUDIENCE DELTA v3]
Partner P1 callback delay confirmed trong phạm vi mới.
Đề xuất notice kỹ thuật riêng có hướng dẫn đối soát đã duyệt.
Owner @partner-ops, next review 09:45 ICT.

09:45 [UPDATE]
Gateway 5xx cải thiện nhưng synthetic APAC và backlog P1 chưa đạt.
Không phát recovery notice chung. Duy trì cập nhật theo audience plan.
```

### 16.4. Vì sao lựa chọn này tốt hơn “gửi cho tất cả”?

- Merchant A/B được xác định từ **attempts có nguồn**, không chỉ danh sách toàn bộ merchant.
- Người mua hàng cuối được phục vụ qua **đúng mối quan hệ và kênh**, không tự động trích contact từ dữ liệu thanh toán.
- Partner P1 được thêm khi xuất hiện **bằng chứng callback delay**, không vì cứ sử dụng API là chắc bị lỗi.
- Enterprise E được **rà nghĩa vụ**, không suy khỏi mức độ tác động nhỏ.
- Merchant B hard bounce được **xử lý như lỗ hổng thông báo**, không che bằng trạng thái gửi của cả batch.
- Recovery được kiểm chứng **theo từng hành trình**, không chỉ Gateway xanh.

### 16.5. Khi tình huống biến đổi

Nếu phát hiện ảnh hưởng lan sang EU lúc 09:47, Impact Analyst cần lập **delta v4** gồm phạm vi mới, source, confidence, candidate users/tenants EU, channel/contract riêng và mốc duyệt. Không tự sửa ngược v2 thành “đã gửi EU từ 09:30”. Timeline phải phản ánh **khi nào đội biết và quyết định**.

Nếu xuất hiện dấu hiệu dữ liệu cá nhân bị truy cập trái phép, kích hoạt Security/Privacy/Legal; không mặc định dùng toàn bộ recipient list của thông báo khả dụng cho thông điệp an ninh. Hai tập người nhận có thể khác vì **triggers và quyền** khác.

## 17. Case study đối trọng: lỗi callback của đối tác nhưng người dùng web vẫn checkout được

Giả sử luồng checkout web hiển thị thành công, nhưng hệ thống không gửi callback đến một nhóm đối tác vận chuyển trong cửa sổ 30 phút. API lỗi bề mặt thấp và khách hàng cuối chưa thấy tác động ngay.

Một đội có thể kết luận sai: “Không thấy user 5xx nên không cần thông báo.” Trên thực tế:

- Đối tác vận chuyển không nhận đơn hàng, có thể cần **ngừng xử lý tự động hoặc đối soát**.
- Merchant có đơn hàng chờ chuyển trạng thái, cần xử lý vận hành.
- Người mua hàng cuối có thể bị giao chậm, nhưng **thông báo trực tiếp cho họ** cần xem quan hệ và thời điểm tác động đã xác minh.
- Nhà cung cấp event bus có thể là **bên hỗ trợ kỹ thuật**, không phải bên bị ảnh hưởng theo cùng nghĩa.

### 17.1. Ma trận quyết định

| Nhóm | Tác động | Hành động có thể cần | Kênh |
| --- | --- | --- | --- |
| **Đối tác vận chuyển P2/P3** | Thiếu callback xác nhận trong phạm vi queue | Kiểm tra trạng thái nhận, đối soát event theo hợp đồng, tránh replay tự phát | Partner technical operations contact. |
| **Merchant có đơn thuộc queue** | Một số đơn chưa chuyển trạng thái giao hàng | Chuẩn bị quy trình xử lý ngoại lệ | Merchant admin/CSM. |
| **Người mua hàng cuối** | Chưa xác nhận bị chậm giao thực tế | Theo dõi; thông báo qua merchant nếu điều khoản và impact đạt | Kênh do merchant/CS phối hợp. |
| **Vendor event bus** | Chưa khẳng định nguyên nhân nhưng có dependency | Hỗ trợ xác minh queue và processing | Vendor ticket/bridge. |
| **Toàn bộ người dùng web** | Không có bằng chứng ảnh hưởng trực tiếp, monitoring vẫn có giới hạn | Không mặc định email all-users; rà policy status nếu có tác động rộng | HOLD_MONITOR hoặc status phù hợp. |

**Bài học:** Nhóm phải thông báo có thể là **đối tác B2B có hành động cần làm**, dù người dùng cuối chưa thấy ngay một lỗi HTTP. Xác định audience phải dựa trên **hậu quả nghiệp vụ downstream**, không chỉ biểu đồ API công khai.

## 18. Tình huống đặc biệt cần ra quyết định thận trọng

### 18.1. Không xác minh được tenant do telemetry bị gián đoạn

Ghi impact scope bằng source còn sẵn, đánh dấu coverage gap, gọi Data/Service Owner trong quyền. Nếu cần cập nhật công khai do user-facing impact đã thấy, dùng thông điệp phạm vi cẩn trọng theo policy; **không tự dựng danh sách khách hàng**.

### 18.2. Sự cố chỉ ở kênh nội bộ, không có user impact đã xác minh

Chưa chắc cần gửi bên ngoài. Kiểm tra nghĩa vụ và tác động gián tiếp, giữ quyết định HOLD/MONITOR với evidence/owner. Không nói “không có khách hàng bị ảnh hưởng” khi nguồn chỉ đo một endpoint.

### 18.3. Khách hàng có nhiều tenant và nhiều vùng

Không mặc định một tenant tương ứng một công ty hoặc một email. Có thể một doanh nghiệp có nhiều tenant, contact chung và nghĩa vụ region-specific; cần **dedupe theo quan hệ contact được quản lý**, giữ scope rõ trong nội dung.

### 18.4. Đối tác phải chuyển tiếp tin cho khách cuối

Cần xác minh ranh giới trách nhiệm, nội dung đã phê duyệt có thể chuyển tiếp, người liên hệ, thời điểm cập nhật và kênh phản hồi. Không tự bypass đối tác bằng dữ liệu của họ nếu không được phép.

### 18.5. Partner API tiếp tục retry gây rủi ro ghi trùng

Chuyển thông tin rủi ro cho Partner Operations/Payments trước khi đưa lời khuyên. Hướng dẫn kỹ thuật được phát phải phù hợp **hợp đồng retry/idempotency** và scope version, không nói chung “retry mọi request”.

### 18.6. Thông báo gửi qua kênh đang hỏng

Kích hoạt contact backup/portal/status theo quy trình đã duyệt, theo dõi delivery exception. Không dùng tài khoản cá nhân hoặc CC tùy tiện để “cho nhanh” khi kênh chính hỏng.

### 18.7. Hai incident dùng chung tenant/đối tác

Giữ incident ID và impact riêng, kiểm tra liệu nên gửi một bản tổng hợp có scope rõ hay hai bản riêng theo nghĩa vụ. Không làm một issue đã recovered bị hiểu là chưa recovered chỉ vì issue kia còn mở.

### 18.8. Sự cố có nhánh Privacy/Security

Không phát tin theo giả thuyết “dữ liệu đã rò rỉ”; cũng không tự bỏ nghĩa vụ thông báo khi có trigger. Dùng quy trình chuyên biệt và người có quyền; đối tượng pháp lý có thể khác nhóm bị lỗi API.

### 18.9. Bản contact list bị stale ngay trước khi gửi

Không tự xác nhận một địa chỉ “có vẻ đúng” từ chat không có quyền. Gọi owner contact registry hoặc partner manager, kiểm tra nguồn và mốc, giữ lịch sử thay danh sách.

### 18.10. Dịch vụ đang cải thiện nhưng backlog còn

Có thể thông báo cải thiện khả dụng cho một nhóm, nhưng giữ trạng thái đối soát/mất event cho nhóm khác. Không gửi một bản “đã khôi phục toàn bộ” dựa trên chỉ số 5xx.

### 18.11. Sự cố xuyên múi giờ và ngày chuyển DST

Giữ UTC làm mốc chuẩn; nếu contract quy định thời điểm liên lạc theo vùng, dùng IANA timezone và lịch thực tế, tránh cộng offset cố định. Một contact ở Mỹ có thể đang ở ngày hôm trước khi đội Việt Nam cập nhật.

### 18.12. Người nhận hỏi nguyên nhân hoặc bồi thường khi chưa có kết luận

Chuyển câu hỏi theo Account/Legal/Comms policy; không để một kỹ sư tự hứa nguyên nhân, ETA, hoàn tiền hay điều kiện bồi thường khi chưa có quyền. Người nhận vẫn cần thông tin tác động và mốc tiếp theo đáng tin.

## 19. Checklist chọn đối tượng gửi thông báo

**Xác minh ảnh hưởng:**

- [ ] Có incident ID, severity/state theo nguồn có thẩm quyền và IC/Comms owner.
- [ ] Mô tả user journey bị ảnh hưởng và phân biệt request/transaction/user/tenant.
- [ ] Xác định scope sản phẩm, version, region, route, tenant và cửa sổ quan sát.
- [ ] Đối chiếu metrics, synthetic, nghiệp vụ, CS, partner signals với giới hạn từng nguồn.
- [ ] Có nhãn confirmed/likely/possible/no observed impact/unknown và coverage gap.
- [ ] Đánh giá tác động gián tiếp: queue, callback, retry, reconciliation, downstream.

**Lập và phê duyệt ma trận người nhận:**

- [ ] Phân biệt direct users, tenant admin, merchant, B2B customer, API partner, reseller, vendor.
- [ ] Tra quan hệ hợp đồng và trách nhiệm thông báo cho người dùng cuối.
- [ ] Legal/Privacy/Security hoặc contract owner đã xem xét trigger liên quan nếu cần.
- [ ] Mỗi segment có lý do, bằng chứng, quyết định SEND/HOLD/ESCALATE và mốc review.
- [ ] Có owner quyết định audience, approver nội dung và operator phát hành.
- [ ] Chọn kênh theo nhu cầu người nhận; không chỉ chọn kênh tiện nhất.
- [ ] Contact lấy từ nguồn được phép, có phương án dự phòng và bảo vệ PII.
- [ ] Kiểm tra nội dung cho nhóm cần hành động kỹ thuật, tránh hướng dẫn retry nguy hiểm.
- [ ] Audience list và content version đã được duyệt, có thời điểm hiệu lực rõ.
- [ ] Status page và targeted notice có quan hệ bổ sung, không tự thay nghĩa vụ riêng.

**Gửi và theo dõi:**

- [ ] Lịch thông báo có UTC, timezone khi cần và owner theo từng đối tượng.
- [ ] Có message ID, `sent_at`, delivery status và nơi lưu audit.
- [ ] Không đánh đồng dispatched/delivered/read/ack.
- [ ] Bounce, delivery failure và duplicate có người xử lý, đường backup hợp lệ.
- [ ] Khi incident thay đổi, audience plan được cập nhật phiên bản và ghi delta.
- [ ] Có trigger báo sự kiện khẩn ngoài cadence định kỳ.
- [ ] Recovery được xác minh theo từng nhóm/hành trình, không suy từ một metric.
- [ ] Dữ liệu nhạy cảm và nghĩa vụ pháp lý xử lý trong kênh/phê duyệt phù hợp.
- [ ] Sau incident, đối chiếu nhóm bỏ sót/nhầm nhận và cải tiến registry/runbook.

## 20. Bài tập thực hành có gợi ý đáp án

### Bài tập A — Lỗi request không phải số khách hàng

Gateway báo 18% Checkout API request lỗi ở APAC. Một đồng nghiệp đề xuất email “18% khách hàng của chúng ta đã bị ảnh hưởng” tới toàn bộ danh bạ.

**Yêu cầu:** Chỉ ra hai suy luận sai và đề xuất dữ liệu/nhóm nhận ban đầu.

*Gợi ý đáp án:* 18% request không phải 18% unique users; APAC Checkout không đồng nghĩa toàn bộ khách hàng. Xác định user journey, route/tenant, data semantics và coverage, CS/merchant mapping; cân nhắc status theo vùng và targeted groups đã xác minh, có Legal/Comms review nếu nghĩa vụ/ảnh hưởng cần.

### Bài tập B — Merchant và người mua cuối khác mối quan hệ

Merchant A có nhiều đơn Checkout timeout; bên cung cấp nền tảng có transaction logs nhưng không có quyền dùng email người mua để liên hệ trực tiếp theo quan hệ hiện tại.

**Yêu cầu:** Ai là nhóm cần được cân nhắc thông báo, kênh nào phù hợp và không được làm gì?

*Gợi ý đáp án:* Merchant operations/admin và chủ quan hệ khách hàng là nhóm trực tiếp, người mua cuối là nhóm cần thông tin qua merchant/in-app nếu có quyền và phương thức được duyệt. Không trích email từ logs để gửi hàng loạt, không thông báo “mọi giao dịch thất bại”, không khuyên retry khi timeout có thể đã commit.

### Bài tập C — API partner có callback trễ

Partner P1 không nhận webhook trong 20 phút, nhưng web Checkout đang trả 200 bình thường.

**Yêu cầu:** Giải thích vì sao cần đánh giá partner notice dù không có 5xx, xác định evidence và một đề nghị đối tác nên/không nên làm.

*Gợi ý đáp án:* Tác động downstream là event delay và workflow của đối tác, không phải HTTP checkout. Kiểm tra queue age, event deliveries, correlation trong quyền, partner inventory và hợp đồng. Thông điệp phối hợp nên nêu phạm vi callback delay, yêu cầu đối soát theo quy trình và tránh replay thủ công không an toàn nếu chủ nghiệp vụ đã xác nhận.

### Bài tập D — Contact hard bounce

Một batch targeted notice được gửi tới 12 merchant, email Merchant B bị hard bounce. Hệ thống gửi trả trạng thái batch “success”.

**Yêu cầu:** Record trạng thái Merchant B và cách khắc phục.

*Gợi ý đáp án:* Ghi `DELIVERY_FAILED` cho recipient/segment Merchant B, không đánh dấu đã thông báo. Giao Account Owner tìm contact dự phòng từ registry được phép, kiểm tra quyền và gửi lại bản đúng version/phạm vi; lưu timestamp và kết quả. Nếu có nghĩa vụ thời gian, chuyển cấp theo quy trình.

### Bài tập E — Nghĩa vụ hợp đồng chưa rõ

Enterprise E chỉ có vài API failures nhưng hợp đồng được cho là có điều khoản phải thông báo. Không ai trong bridge biết trigger hoặc contact chính thức.

**Yêu cầu:** Có được tự bỏ qua vì ít lỗi? Hãy viết ASK cụ thể cho người có quyền.

*Gợi ý đáp án:* Không bỏ qua dựa trên số lỗi nhỏ. Giao Contract Owner/Legal xác minh phạm vi, trigger, recipient, kênh, thời điểm, yêu cầu nội dung và approval. Ghi `OBLIGATION_REVIEW_PENDING` với mốc/owner và phương án công bố chung theo policy nếu có; không bịa deadline pháp lý.

### Bài tập F — Sự cố lan vùng sau khi đã gửi

Lúc 09:30 chỉ APAC có lỗi được xác minh; lúc 09:47 xuất hiện synthetic EU và support tickets EU tăng. Bản thông báo APAC đã gửi.

**Yêu cầu:** Cập nhật audience plan và giải thích cách tránh sửa ngược lịch sử.

*Gợi ý đáp án:* Lập audience-v mới với nguồn/cửa sổ, triage EU, ánh xạ tenants/partners, nghĩa vụ/kênh riêng; xin approval và gửi update nếu đạt điều kiện. Giữ v cũ và `sent_at` ban đầu; ghi delta vì sao EU được thêm lúc 09:47, không tuyên bố đã biết EU bị ảnh hưởng từ 09:30.

### Bài tập G — Security phát hiện tín hiệu mới

Trong lúc đang gửi status Checkout, Security nhận alert về truy cập bất thường tới dữ liệu giao dịch; chưa xác minh xâm nhập hay lộ dữ liệu.

**Yêu cầu:** Cần thay đổi nhóm người nhận và mức nội dung thế nào?

*Gợi ý đáp án:* Kích hoạt Security/Privacy/Legal theo playbook, giữ chi tiết chứng cứ ở kênh hạn chế; đánh giá riêng trigger và đối tượng có nghĩa vụ. Không dùng toàn bộ recipient list status để tự gửi “data breach notice”, cũng không loại bỏ thông tin an ninh khi người có quyền kết luận cần thông báo. Trong bản khả dụng chỉ đưa thông tin tác động đã xác minh và ràng buộc cần thiết.

### Bài tập H — Diễn tập quyết định audience toàn vòng

Phân nhóm thành Incident Commander, Impact Analyst, Comms Lead, Customer Success/Contract Owner, Partner Manager, Legal/Privacy, Payments SME và Scribe. Người hướng dẫn cung cấp bốn đợt dữ liệu:

1. Checkout APAC lỗi 18% request, không rõ unique users; mobile synthetic cũng thất bại.
2. Tenant-level report xác định Merchant A/B, còn Merchant C thiếu coverage; Enterprise E có điều khoản chưa được rà.
3. Một phần timeout đã commit, Partner P1 callback delay; Merchant B contact hard bounce.
4. Gateway 5xx giảm nhưng queue P1 chưa hết; sau đó synthetic EU có lỗi mới.

**Mỗi đợt**, nhóm phải:

- Cập nhật scope có timestamp, nguồn và độ chắc chắn, không nhầm request thành người.
- Lập audience matrix theo user, merchant, partner, contract và vùng.
- Chọn SEND_TARGETED / BROAD_STATUS / HOLD_MONITOR / ESCALATE cho từng segment.
- Giao owner ACK, approver, contact source, kênh và mốc review.
- Soạn một thông điệp phù hợp, không tiết lộ dữ liệu và không hứa ETA vô căn cứ.
- Ghi `audience-vN`, lý do thêm/bớt người nhận và delivery exception.
- Xử lý quyền thông báo khi có nghi vấn data/security.
- Chỉ gửi recovery notice theo bằng chứng riêng từng hành trình/đối tác.
- Kết thúc với một action item cải tiến registry hoặc runbook.

**Tiêu chí đánh giá:** Từ bản ghi, một người mới có thể trả lời **nhóm nào đã được thông báo, nhóm nào còn chờ, tại sao, ai phê duyệt, kênh đã hoạt động chưa, điều gì chưa biết, khi nào xem lại và ai chịu trách nhiệm**. Nếu chỉ nhìn thấy “đã gửi email cho khách”, quy trình chưa đủ truy vết.

## 21. Câu hỏi ôn tập

1. Tại sao tập người bị ảnh hưởng không đồng nhất với tập người cần được thông báo?
2. “Đối tác hỗ trợ khắc phục” khác “đối tác đang chịu tác động nghiệp vụ” ở điểm nào?
3. Làm sao phân biệt khách hàng mua dịch vụ với người dùng cuối của một merchant?
4. Vì sao 18% Checkout requests lỗi không chứng minh 18% khách hàng lỗi?
5. Những nguồn dữ liệu nào có thể giúp ánh xạ endpoint/route sang tenant và partner?
6. Khi telemetry thiếu, có thể kết luận các nhóm không thấy alert là không bị ảnh hưởng không?
7. Tại sao phải có ma trận impact state và communication state riêng?
8. Một segment ở trạng thái HOLD_MONITOR cần thêm những trường nào để không bị lãng quên?
9. Ai nên đánh giá nghĩa vụ thông báo theo hợp đồng/dữ liệu và tại sao không dùng deadline chung?
10. Trong B2B2C, vì sao có thể không được phép email trực tiếp người mua từ transaction logs?
11. Khi nào dùng status page, khi nào cần direct notice và tại sao chúng không thay thế nhau?
12. Những rủi ro nào phát sinh nếu hướng dẫn đối tác retry callback khi timeout có thể đã commit?
13. Một thông báo đã dispatched nhưng email bị bounce có được ghi “đã thông báo” không?
14. Vì sao danh sách người nhận phải có version và quyết định cập nhật khi phạm vi lan rộng?
15. Trường hợp Security nghi vấn truy cập trái phép, tập đối tượng thông báo có nhất thiết giống tập bị lỗi API không?
16. Tại sao recovery notice cần dựa vào user journey và backlog riêng của nhóm nhận?
17. Mốc cập nhật tiếp theo khác ETA khôi phục như thế nào?
18. Làm sao biết một chiến lược phân đoạn giúp thông báo kịp thời mà không tiết lộ dữ liệu hoặc gửi sai người?

**Kết quả mong đợi:** Người học có thể xác định **đúng nhóm người dùng và đối tác cần được thông báo** bằng cách kết hợp bản đồ ảnh hưởng, quan hệ dịch vụ, nghĩa vụ và khả năng hành động của người nhận; xây dựng ma trận người nhận có owner, quyền, kênh, chứng cứ và mốc xem lại; kiểm tra delivery và cập nhật khi incident biến đổi. Cách làm này giúp truyền thông khẩn cấp minh bạch, có trách nhiệm, bảo vệ dữ liệu và duy trì niềm tin mà không suy đoán root cause hoặc gửi thông tin thiếu kiểm soát.
