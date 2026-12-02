# Xác định dịch vụ trọng yếu, hành trình người dùng và phụ thuộc

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Khi hệ thống báo 500 lỗi HTTP, 2.000 message tồn trong queue hay một node CPU 95%, câu hỏi quan trọng với người chỉ huy sự cố không phải “thành phần nào đỏ trên dashboard?” mà là **“người dùng đang không làm được việc gì, mức ảnh hưởng đến đâu, và những dịch vụ nào phải hoạt động để khôi phục việc đó?”**

Xác định **dịch vụ trọng yếu**, **hành trình người dùng** (user journey) và **phụ thuộc hệ thống** là bước chuẩn bị để đội DevOps/SRE có thể phát hiện sự cố, phân cấp ảnh hưởng, huy động đúng đội dưới sự điều phối của Incident Commander (IC), ưu tiên giảm thiểu và xác nhận khôi phục dựa trên kết quả thực tế. Bản đồ này còn giúp truyền thông nhất quán, viết postmortem không đổ lỗi, cải tiến runbook và thiết kế diễn tập có giá trị.

**Kết quả học tập:** Sau bài học, người học có thể:

1. Phân biệt độ trọng yếu *của dịch vụ* với mức nghiêm trọng *của một sự cố đang diễn ra*.
2. Lựa chọn các hành trình người dùng có ảnh hưởng lớn, mô tả điểm bắt đầu, kết quả thành công và các bước bắt buộc.
3. Liên kết hành trình với dịch vụ/thành phần và dựng bản đồ phụ thuộc ở cả tầng nghiệp vụ lẫn kỹ thuật.
4. Phân tích đường đi trọng yếu, điểm lỗi đơn (single point of failure), phụ thuộc dùng chung, lỗi dây chuyền và phương án giảm thiểu.
5. Chọn tín hiệu quan sát để phát hiện, đánh giá mức ảnh hưởng và xác nhận đã khôi phục từ góc nhìn người dùng.
6. Duy trì bản đồ như một công cụ vận hành sống, được kiểm thử trong diễn tập và sau sự cố.

## 1. Ba góc nhìn bổ sung cho nhau

| Góc nhìn | Đơn vị quan sát | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- | --- |
| **Dịch vụ trọng yếu** | Dịch vụ/năng lực nghiệp vụ | Nếu bị gián đoạn, hậu quả và mức ưu tiên chuẩn bị là gì? | Thanh toán, xác thực, xử lý đơn hàng |
| **Hành trình người dùng** | Chuỗi thao tác để đạt một kết quả | Người dùng có làm xong việc quan trọng không? | Chọn hàng → xác nhận → thanh toán → nhận mã đơn |
| **Phụ thuộc** | Quan hệ gọi, dữ liệu, hạ tầng, bên thứ ba | Hỏng ở đâu có thể khiến hành trình thất bại hoặc suy giảm? | Checkout phụ thuộc Payment Adapter, Inventory, cơ sở dữ liệu |

Ba góc nhìn phải được nối với nhau. **Dịch vụ** cho biết ai có trách nhiệm vận hành; **hành trình** cho biết điều gì có ý nghĩa với người dùng; **phụ thuộc** cho biết phạm vi điều tra, lan truyền lỗi và thứ tự khôi phục.

Một dashboard “mọi pod đều Running” vẫn có thể đi cùng thất bại nghiệp vụ: thanh toán đã được ngân hàng ghi nhận nhưng hệ thống không tạo đơn, hoặc đơn được tạo nhưng người dùng không thấy thông báo xác nhận. Ngược lại, một worker gửi email bị lỗi có thể không ngăn khách hàng hoàn tất mua hàng ngay lúc đó, nhưng gây hậu quả đáng kể nếu email chứa mã xác thực bắt buộc. **Tính trọng yếu phụ thuộc vai trò của thành phần trong từng hành trình và bối cảnh sử dụng.**

### Thuật ngữ cần phân biệt

- **Business capability (năng lực nghiệp vụ):** Tổ chức cần có khả năng gì, chẳng hạn “thu tiền”, “xác thực khách hàng”.
- **Service (dịch vụ):** Hệ thống/đội vận hành cung cấp một chức năng xác định, có tín hiệu sức khỏe và đầu mối trách nhiệm.
- **User journey (hành trình người dùng):** Chuỗi bước một nhóm người dùng thực hiện để đạt kết quả có giá trị; có thể vượt qua nhiều dịch vụ.
- **Critical path (đường đi trọng yếu):** Các bước và phụ thuộc **bắt buộc** để hành trình đạt tiêu chí thành công trong ngữ cảnh xét đến. Không đồng nghĩa “đường chạy chậm nhất” theo nghĩa thuật toán.
- **Dependency (phụ thuộc):** Quan hệ mà kết quả hoặc chất lượng của một thành phần chịu ảnh hưởng từ thành phần khác; có thể đồng bộ, bất đồng bộ, dữ liệu, điều khiển hoặc tổ chức.
- **Blast radius (phạm vi ảnh hưởng):** Tập người dùng, hành trình, dịch vụ hoặc vùng triển khai có thể bị tác động bởi một lỗi hoặc thay đổi.
- **SLI/SLO:** Chỉ số chất lượng đo được và mục tiêu chất lượng của dịch vụ/hành trình; dùng để phát hiện suy giảm và đánh giá khôi phục.

## 2. Xác định dịch vụ trọng yếu từ tác động thật

### 2.1. Bắt đầu từ kết quả kinh doanh và người dùng

Không nên bắt đầu bằng danh sách máy chủ rồi gắn nhãn “critical” theo cảm giác. Hãy làm việc với đại diện sản phẩm/nghiệp vụ, hỗ trợ khách hàng, kỹ thuật, bảo mật và vận hành để trả lời:

- Những việc gì **người dùng phải hoàn thành** để sản phẩm tạo ra giá trị? Đăng nhập, gửi đơn, thanh toán, truy cập dữ liệu, nhận kết quả xét duyệt…?
- Những hành trình nào có số người dùng lớn, giá trị giao dịch cao hoặc liên quan an toàn, quyền truy cập hay nghĩa vụ pháp lý?
- Gián đoạn kéo dài **5 phút, 30 phút, 4 giờ, 1 ngày** gây hậu quả gì? Khác nhau thế nào theo giờ cao điểm, ngày lễ và thị trường?
- Nếu hành trình lỗi, có **đường thay thế an toàn** không? Người dùng có thể thử lại? Có rủi ro ghi nhận hai lần, mất dữ liệu, sai trạng thái không?
- Dịch vụ nào là điều kiện cần của **nhiều hành trình** hoặc là phụ thuộc dùng chung cho phần lớn nền tảng?

Nên thu thập cả dữ liệu định lượng (lưu lượng, giao dịch, doanh thu ảnh hưởng, số người dùng, sự cố quá khứ) lẫn định tính (nghĩa vụ hợp đồng, an toàn, danh tiếng, hậu quả mất dữ liệu). Không quy mọi tác động thành doanh thu: dịch vụ khôi phục mật khẩu, gửi cảnh báo bảo mật hoặc tiếp nhận dữ liệu pháp lý có thể quan trọng dù lưu lượng thấp.

### 2.2. Xây dựng tiêu chí đánh giá

Một khung xem xét đơn giản:

| Tiêu chí | Gợi ý đánh giá | Dấu hiệu rủi ro cao |
| --- | --- | --- |
| Tác động trực tiếp đến người dùng | Bao nhiêu người không thể hoàn thành việc quan trọng? | Hành trình lõi bị chặn hoặc giao dịch thất bại diện rộng |
| Tác động nghiệp vụ | Doanh thu, đơn hàng, năng suất, niềm tin khách hàng | Mất giao dịch hoặc ngừng hoạt động then chốt |
| Dữ liệu và tuân thủ | Mất toàn vẹn dữ liệu, quyền riêng tư, nghĩa vụ pháp lý | Ghi nhận sai, mất dữ liệu, rủi ro bảo mật nghiêm trọng |
| Thời gian chịu gián đoạn | Bao lâu tác động trở nên khó chấp nhận? | Phải khôi phục rất nhanh, không có cách làm thủ công |
| Phụ thuộc dây chuyền | Có bao nhiêu dịch vụ/hành trình dựa vào nó? | Nút dùng chung gây ảnh hưởng nhiều vùng hoặc đội |
| Khả năng thay thế/giảm thiểu | Có fallback, giới hạn chức năng, retry an toàn? | Không có thay thế, khôi phục phức tạp |
| Thời điểm và nhóm người dùng | Giờ cao điểm, sự kiện bán hàng, khách hàng đặc biệt | Mức ảnh hưởng tăng mạnh theo thời gian |

Nhóm nên xác định thang phân loại dùng chung, **có ví dụ biên và người phê duyệt**. Ví dụ minh họa:

| Nhóm mức trọng yếu | Ý nghĩa theo tác động dự kiến | Hướng chuẩn bị |
| --- | --- | --- |
| **C1 — Rất trọng yếu** | Mất chức năng cốt lõi, gây rủi ro dữ liệu/an toàn lớn hoặc lan truyền rộng; thời gian gián đoạn chấp nhận rất ngắn | Giám sát từ góc nhìn người dùng; trực và leo thang phù hợp; runbook, fallback, diễn tập định kỳ |
| **C2 — Trọng yếu** | Ảnh hưởng đáng kể tới người dùng hoặc vận hành nhưng có phương án tạm thời/khung chịu gián đoạn dài hơn | SLI/alert, người xử lý, phương án giảm ảnh hưởng, kiểm thử phụ thuộc |
| **C3 — Hỗ trợ** | Tác động giới hạn, có thể trì hoãn hoặc xử lý thủ công trong thời hạn xác định | Đầu mối xử lý, giám sát phù hợp, kênh hỗ trợ và hướng dẫn xử lý |

Đây là **nhóm phân loại ví dụ** cho việc chuẩn bị, không phải định nghĩa tiêu chuẩn chung. Một tổ chức có thể dùng Tier 0/1/2 hoặc nhãn khác; phải giải thích rõ chính sách. **Không gán mức incident tự động từ C1/C2/C3.** Một dịch vụ C1 lỗi ở một tài khoản thử nghiệm có thể ít nghiêm trọng hơn sự cố C2 làm gián đoạn hàng triệu người dùng.

### 2.3. Cách ra quyết định khi tiêu chí mâu thuẫn

Ví dụ, Notification Worker có lưu lượng thấp nhưng gửi mã OTP bắt buộc cho đăng nhập. Nếu không gửi được OTP, hành trình đăng nhập cho người dùng mới có thể bị chặn hoàn toàn: nó có thể là **phụ thuộc trọng yếu của hành trình đăng nhập**, dù không phải dịch vụ giao dịch cốt lõi.

Ngược lại, hệ thống gợi ý sản phẩm có lưu lượng rất cao nhưng nếu lỗi có thể ẩn module gợi ý, người dùng vẫn mua hàng bình thường. Thành phần này có thể quan trọng ở khía cạnh doanh thu dài hạn nhưng **không nằm trên đường bắt buộc để hoàn tất đơn** nếu fallback thực sự hoạt động.

Khi còn tranh luận, tổ chức một buổi xem xét với bằng chứng, ghi **lý do và giả định** thay vì tính điểm thập phân tạo cảm giác chính xác giả. Nếu dùng thang điểm, nêu rõ trọng số, nguồn dữ liệu và trường hợp phải ưu tiên ngoại lệ (an toàn, dữ liệu, pháp lý).

### 2.4. RTO/RPO, SLO và mức trọng yếu khác nhau ra sao?

- **SLO (Service Level Objective):** Mục tiêu chất lượng đo bằng SLI trong cửa sổ thời gian, ví dụ “ít nhất 99,9% yêu cầu checkout hợp lệ thành công trong 30 ngày”. Nó hỗ trợ theo dõi chất lượng và rủi ro vi phạm mục tiêu.
- **RTO (Recovery Time Objective):** Mục tiêu thời gian khôi phục sau gián đoạn theo kịch bản đã định nghĩa, thường dùng trong kế hoạch liên tục kinh doanh/khôi phục thảm họa.
- **RPO (Recovery Point Objective):** Mức mất dữ liệu theo thời gian có thể chấp nhận trong kịch bản khôi phục dữ liệu, ví dụ tối đa 5 phút dữ liệu.
- **Criticality:** Độ quan trọng và mức ưu tiên đầu tư để chuẩn bị; được suy ra từ tác động, không phải một ngưỡng giám sát cụ thể.
- **Incident severity:** Mức nghiêm trọng được phân cấp **theo sự cố đang xảy ra**, dựa trên ảnh hưởng hiện tại, tốc độ lan rộng và quy định tổ chức.

Ví dụ, một dịch vụ C1 có SLO 99,95% nhưng RTO theo kịch bản mất vùng là 1 giờ và RPO là 5 phút; ba con số trả lời các câu hỏi khác nhau. Không suy ra RTO chỉ từ SLO hoặc dùng RPO như “độ trễ chấp nhận được” của người dùng.

## 3. Lập bản đồ hành trình người dùng

### 3.1. Chọn hành trình dựa trên mục tiêu thành công

Hành trình nên có **chủ thể**, **điểm khởi đầu**, **điểm hoàn tất**, **điều kiện thành công** và **hậu quả khi không thành công**. Tránh mô tả “người dùng gọi API X” nếu người dùng thực tế quan tâm “đơn hàng được xác nhận và không bị thu tiền hai lần”.

Một số mẫu hành trình:

| Người dùng/đối tượng | Điểm bắt đầu | Thành công nhìn từ bên ngoài | Hỏng có ý nghĩa |
| --- | --- | --- | --- |
| Khách mua hàng | Chọn “Đặt hàng” | Đơn có mã và trạng thái xác nhận chính xác, không tính tiền trùng | Không đặt được, tiền đã trừ nhưng đơn chưa có, tạo đơn trùng |
| Người dùng đăng nhập | Nhập thông tin hoặc xác thực SSO | Nhận phiên hợp lệ, vào được chức năng được phép | Không vào được, cấp quyền sai hoặc mắc vòng lặp xác thực |
| Đối tác gửi dữ liệu | Gửi payload và nhận xác nhận | Dữ liệu được tiếp nhận, xử lý và tra cứu theo cam kết | ACK thành công nhưng dữ liệu thất lạc, xử lý sai thứ tự |
| Nhân viên hỗ trợ | Tra cứu đơn hàng | Thấy trạng thái đúng, đủ thông tin xử lý | Dữ liệu quá cũ dẫn đến hướng dẫn sai |

Phải phân biệt **thành công tạm thời** (HTTP 202 Accepted, message đã đưa vào queue) với **thành công cuối cùng** (đơn được ghi nhận, tiền được đối soát, tác vụ bất đồng bộ hoàn tất). Chọn tiêu chí phù hợp cam kết với người dùng: với quy trình xử lý nền, có thể cần hai SLI cho **tiếp nhận** và **hoàn tất trong thời hạn**.

### 3.2. Phân rã một hành trình thành bước quan sát được

Ví dụ hành trình “Khách mua hàng hoàn tất thanh toán”:

1. Khách mở giỏ hàng và nhấn **Đặt hàng**.
2. Hệ thống xác định phiên/quyền; khách có thể đi theo luồng guest nếu chính sách cho phép.
3. Checkout kiểm tra giá, hạn mức và tình trạng tồn kho.
4. Payment Adapter yêu cầu nhà cung cấp thanh toán chấp thuận giao dịch.
5. Dịch vụ đơn hàng ghi nhận trạng thái nhất quán, trả **mã đơn** cho khách.
6. Sự kiện đơn hàng được phát, dịch vụ thông báo gửi email/SMS; đây có thể là bước **không chặn** phản hồi mua hàng nhưng có thời hạn hoàn tất riêng.

**Điểm kiểm soát chất lượng:** Bước 4 thành công nhưng bước 5 thất bại có thể tạo tình huống đã trừ tiền nhưng không thấy đơn. Vì vậy cần định nghĩa cơ chế idempotency, reconciliation và kịch bản bù trừ (compensation) ở mức thiết kế; trong ứng phó sự cố, không tự động retry thu tiền khi chưa kiểm tra trạng thái thật.

### 3.3. Phân biệt bước bắt buộc và bước có thể suy giảm

| Bước | Bắt buộc để xác nhận mua hàng? | Khi lỗi có thể làm gì? | Kiểm tra khôi phục |
| --- | --- | --- | --- |
| Xác thực theo chính sách | Có cho khách đăng nhập; có thể khác cho guest | Chuyển luồng guest nếu sản phẩm và chính sách cho phép | Tạo phiên hợp lệ, không cấp quyền sai |
| Kiểm tra tồn kho | Có với hàng hữu hạn | Chặn tạo đơn nếu không xác định được tồn kho; không đoán số lượng | Không bán vượt mức và trạng thái nhất quán |
| Thu tiền/ủy quyền giao dịch | Có với phương thức trả trước | Chuyển phương thức hợp lệ được cho phép hoặc dừng giao dịch | Giao dịch được ghi nhận đúng một lần |
| Lưu đơn hàng | Có | Không trả “thành công” khi chưa có cam kết trạng thái | Truy vấn được mã đơn và trạng thái đúng |
| Gửi email xác nhận | Có thể không chặn việc tạo đơn | Đưa vào hàng đợi retry có kiểm soát, hiển thị xác nhận trên màn hình | Thông báo hoàn tất trong hạn đã cam kết |
| Gợi ý sản phẩm | Không | Ẩn gợi ý, dùng dữ liệu dự phòng nếu an toàn | Trang chính vẫn cho phép mua hàng |

Tính “bắt buộc” là **theo hành trình và chính sách**, không phải thuộc tính cố định của một dịch vụ. Cần ghi những nhánh điều kiện như trả trước/trả sau, guest/đăng nhập, từng khu vực hoặc từng phương thức thanh toán.

### 3.4. Mẫu mô tả hành trình

~~~yaml
# Vi du du lieu minh hoa, khong phai schema cua mot cong cu cu the
journey_id: purchase-paid-order
name: Khach mua hang tao don tra truoc
persona: buyer
entry_point: nut Dat hang tren web va ung dung
success_criteria:
  - nhan duoc ma don hop le
  - trang thai thanh toan va don hang nhat quan
  - khong bi thu tien hai lan
outcome_sli:
  name: valid_paid_orders_completed
  description: ty le giao dich hop le hoan tat dung va khong trung lap
owner_group: commerce-product
criticality: C1
mandatory_steps:
  - validate-session
  - reserve-inventory
  - authorize-payment
  - persist-order
async_followup_steps:
  - dispatch-order-confirmation
important_variants:
  - guest-checkout
  - saved-card
  - regional-payment-provider
fallbacks:
  - type: disable-product-recommendations
    requires_approval: false
  - type: switch-payment-provider
    requires_approval: true
known_risks:
  - payment-approved-but-order-missing
  - duplicated-payment-on-retry
last_validated_on: "2026-11-20"
~~~

Khi dùng bản mẫu, cần liên kết nó tới các dịch vụ, SLI, runbook và kênh liên hệ thực có; không đặt token truy cập hay dữ liệu cá nhân vào tài liệu.

## 4. Kết nối hành trình với đồ thị phụ thuộc

### 4.1. Đọc đúng chiều phụ thuộc

Nếu **A gọi hoặc cần B** để hoàn thành chức năng, nói “**A phụ thuộc B**”. Khi B lỗi, A có nguy cơ lỗi hoặc suy giảm. Với đồ thị có hướng A → B, mũi tên biểu thị bên sử dụng → bên cung cấp.

- **Downstream của A:** Những thành phần A sử dụng, ví dụ Checkout → Payment Adapter.
- **Upstream của B:** Những thành phần dùng B, ví dụ Checkout là upstream của Payment Adapter.
- **Tầng trải nghiệm:** Web/mobile, API gateway, edge, CDN, các luồng người dùng.
- **Tầng ứng dụng và dữ liệu:** API, job, queue, cache, database, dịch vụ đồng bộ trạng thái.
- **Tầng nền tảng:** DNS, mạng, container orchestration, secrets, identity/permission, kiểm soát cấu hình.
- **Phụ thuộc ngoài tổ chức:** PSP, nhà cung cấp SMS, dịch vụ xác thực, hệ thống đối tác.

Một thành phần “hỗ trợ” ở tầng kỹ thuật có thể tạo **blast radius lớn** nếu là phụ thuộc chung của nhiều hành trình. DNS, certificate, identity provider hoặc điều khiển traffic có thể cần mức chuẩn bị cao dù người dùng không gọi trực tiếp.

### 4.2. Sơ đồ ví dụ cho hành trình mua hàng

~~~mermaid
flowchart LR
    BUYER["Khách mua hàng"] --> WEB["Web / Mobile"]
    WEB --> EDGE["Edge / API Gateway"]
    EDGE --> CHECKOUT["Checkout API"]
    CHECKOUT --> ID["Identity"]
    CHECKOUT --> INV["Inventory"]
    CHECKOUT --> PAY["Payment Adapter"]
    PAY --> PSP["Payment Provider"]
    CHECKOUT --> ORDER["Order Store"]
    CHECKOUT --> EVENT["Order Event Bus"]
    EVENT --> EMAIL["Notification Worker"]
    EMAIL --> MAIL["Email Provider"]
    CHECKOUT -. "tùy chọn" .-> REC["Recommendation"]
~~~

Sơ đồ trên thể hiện **phụ thuộc logic**; không khẳng định mọi lời gọi xảy ra tuần tự, cũng không khẳng định thứ tự phát sự kiện so với commit dữ liệu. Thực tế, cần chỉ rõ ràng buộc transaction/outbox, hành vi retry và cơ chế đảm bảo không xử lý trùng. Với người dùng guest, nhánh Identity có thể không bắt buộc; với trả sau, Payment Provider có thể không nằm trên đường xác nhận đơn. Vì vậy phải duy trì sơ đồ **theo các nhánh hành trình có ý nghĩa**, không dựa duy nhất vào ảnh chụp một trace.

### 4.3. Ghi loại phụ thuộc và cách nó thất bại

| Loại | Ví dụ | Tác động hỏng đặc trưng | Tín hiệu cần quan sát |
| --- | --- | --- | --- |
| **Đồng bộ (sync)** | Checkout gọi Inventory qua HTTP | Timeout/5xx có thể chặn ngay request và tăng latency | Tỷ lệ lỗi, latency, timeout, retry, saturation |
| **Bất đồng bộ (async)** | Order Event → Notification Worker | Luồng chính có thể thành công nhưng queue tăng, thông báo trễ/mất | Queue age, backlog, consumer lag, DLQ, tỷ lệ hoàn tất |
| **Dữ liệu** | Order Service dùng Order DB | Lỗi commit, đọc dữ liệu cũ hoặc không thể truy vấn | Tỷ lệ giao dịch DB lỗi, replication lag, tính toàn vẹn dữ liệu |
| **Điều khiển** | DNS, config service, secret manager | Instance đang chạy có thể ổn nhưng instance mới không khởi tạo được; lỗi bùng khi deploy | DNS error, config fetch error, restart/readiness |
| **Dùng chung** | Gateway, cache, cluster, mạng | Một thay đổi có thể tác động nhiều dịch vụ cùng lúc | Lỗi tương quan theo vùng/cluster và lưu lượng |
| **Bên thứ ba** | Payment Provider | Thất bại ngoài quyền kiểm soát trực tiếp của đội nội bộ | Tỷ lệ chấp thuận theo provider, mã lỗi, latency, trạng thái đối tác |
| **Tổ chức/vận hành** | Quyền deploy, người duyệt, lịch trực, vendor support | Không thể rollback hoặc kéo người xử lý dù kỹ thuật có phương án | Quyền truy cập được thử, kênh liên hệ còn hiệu lực |

Các mối liên hệ cần được ghi **mức quan trọng, môi trường/vùng, chiều phụ thuộc, cơ chế timeout/retry/fallback, đội sở hữu và bằng chứng kiểm chứng**. Đặc biệt phân biệt **phụ thuộc khi phục vụ traffic** với **phụ thuộc khi triển khai/khởi động/khôi phục**: việc mất control plane có thể chỉ biểu hiện khi autoscale hoặc restart.

### 4.4. Bản đồ hành trình và đồ thị kỹ thuật không phải một

Một đồ thị gọi dịch vụ có thể cho thấy Checkout gọi Recommendation, nhưng không nói Recommendation có cần thiết để **tạo đơn** hay không. Ngược lại, hành trình có thể chứa bước xác nhận của khách hàng phụ thuộc vào email hoặc thao tác thủ công mà distributed trace không thể quan sát hết.

Để tránh hiểu sai, nên có bảng liên kết **Journey → Step → Service → Dependency → Failure impact**. Đồ thị cho đường lan truyền kỹ thuật; bảng cung cấp ngữ nghĩa nghiệp vụ và hậu quả người dùng.

## 5. Thu thập và kiểm chứng phụ thuộc

Không nên tin hoàn toàn một sơ đồ do đội kiến trúc viết từ nhiều tháng trước. Dùng nhiều nguồn và xác minh chéo:

1. **Top-down từ hành trình:** Cùng product owner đi theo luồng thành công/thất bại, ghi từng bước và các nhánh điều kiện.
2. **Từ runtime và telemetry:** Xem distributed tracing, service mesh, API gateway access log, message broker, metric, log tương quan để biết các lời gọi thực tế.
3. **Từ cấu hình và mã nguồn:** Kiểm tra API clients, environment variables, endpoints, job definitions, queue subscriptions, migrations và tài nguyên cloud được cấp quyền.
4. **Từ nền tảng và tài sản:** Liên kết database, DNS, certificate, load balancer, cluster, cloud region, secrets/identity và nhà cung cấp ngoài.
5. **Xác nhận với owner:** Hỏi chuyện gì xảy ra nếu phụ thuộc chậm, lỗi hoàn toàn, trả dữ liệu sai hoặc chỉ mất ở một vùng.
6. **Kiểm thử giả thuyết an toàn:** Dùng staging, fault injection có kiểm soát, game day hoặc bằng chứng incident trước đó để kiểm tra fallback và blast radius.

Traces có thể **không nhìn thấy** phụ thuộc qua batch job, kênh webhook, DNS, chia sẻ dữ liệu, code path hiếm hoặc các lỗi xảy ra trước khi trace được tạo. Ngược lại, một cạnh xuất hiện trong trace **không chứng minh đó là phụ thuộc bắt buộc của hành trình**. Cần kết hợp dữ liệu hệ thống với phân tích tác động.

### 5.1. Ma trận chứng cứ của một quan hệ phụ thuộc

| Trường | Ví dụ minh họa | Câu hỏi xác minh |
| --- | --- | --- |
| Bên sử dụng → bên cung cấp | checkout-api → payment-adapter | Có đúng chiều gọi không? |
| Hành trình liên quan | purchase-paid-order | Có nhánh nào bỏ qua lời gọi này không? |
| Loại/khoảng thời gian | Sync, tại bước authorize-payment | Chậm 3 giây ảnh hưởng thế nào? |
| Mức bắt buộc | Bắt buộc với thanh toán trả trước | Có fallback được phép không? |
| Chế độ lỗi | Timeout, 429, từ chối giao dịch, phản hồi không rõ | Cách phân biệt lỗi kỹ thuật và từ chối hợp lệ? |
| Hành vi ứng dụng | Timeout 2 giây, tối đa 1 retry theo chính sách | Retry có idempotent? Có khuếch đại tải? |
| Đội sở hữu | payments-reliability | Ai có quyền đổi cấu hình và liên hệ PSP? |
| Nguồn chứng cứ | Trace sản xuất + runbook + xác nhận owner | Lần cuối kiểm tra khi nào? |
| Hướng giảm thiểu | Chuyển PSP nếu được phép, ngừng phương thức lỗi | Ai quyết định và chỉ số nào xác nhận an toàn? |

Nên đánh dấu quan hệ **đã kiểm chứng / suy đoán hợp lý / chưa rõ** cùng ngày kiểm chứng. Đưa những cạnh chưa rõ có khả năng gây hậu quả lớn vào danh sách nghiên cứu hoặc diễn tập, thay vì mặc nhiên coi là đúng.

### 5.2. Phụ thuộc đa vùng, tenant và phiên bản

Một dịch vụ có thể hoạt động tốt ở vùng A nhưng phụ thuộc cơ sở dữ liệu ở vùng B; hoặc 5% người dùng dùng một provider khác. Khi phân tích blast radius, xét các chiều:

- **Vùng và khu vực địa lý:** Region/AZ, đường mạng, DNS routing và replication.
- **Nhóm người dùng:** Miễn phí/doanh nghiệp, quốc gia, thiết bị, phiên bản ứng dụng.
- **Cách triển khai:** Canary, rollout theo phần trăm, feature flag, phiên bản API.
- **Dữ liệu:** Partition, shard, tenant, kho khóa mã hóa và cơ chế đồng bộ.
- **Thời gian:** Batch theo giờ, peak traffic, TTL cache, thời gian tích tụ backlog.

Hai biểu đồ có cùng tỷ lệ lỗi tổng thể có thể phản ánh tác động rất khác nếu một lỗi chỉ xảy ra với khách hàng trả phí hoặc với lệnh thanh toán có giá trị cao. Dùng phân đoạn SLI phù hợp, nhưng tránh gắn dữ liệu cá nhân nhận dạng vào dashboard hay báo cáo sự cố.

## 6. Từ bản đồ phụ thuộc đến ưu tiên ứng phó

### 6.1. Phân tích đường đi và phạm vi ảnh hưởng

Với một lỗi tại node X:

1. Tìm **những dịch vụ phụ thuộc trực tiếp và gián tiếp vào X**.
2. Xem những hành trình nào sử dụng các dịch vụ đó, và X có **bắt buộc** ở các nhánh đang lỗi không.
3. Xác định phạm vi thực tế: tỷ lệ request lỗi, nhóm người dùng, vùng, thời gian, giao dịch bị treo hoặc dữ liệu chưa nhất quán.
4. Xem có fallback nào đang hoạt động, hậu quả phát sinh sau khi fallback được bật và những hạn chế của phương án đó.
5. Liên hệ owner của dịch vụ đang ảnh hưởng và owner của các phụ thuộc có tín hiệu lỗi; IC điều phối nếu vượt ranh giới một đội.

Ví dụ, một DNS resolver dùng chung có thể làm lỗi cả Login và Checkout dù hai dịch vụ không gọi nhau. Việc thấy hai đội báo động đồng thời là **dấu hiệu tìm nguyên nhân chung**, không phải bằng chứng dịch vụ Login gây hỏng Checkout.

### 6.2. Những cơ chế làm lỗi lan rộng

| Cơ chế | Diễn biến | Phòng ngừa/giảm thiểu tham khảo |
| --- | --- | --- |
| **Retry storm** | Downstream chậm, upstream retry đồng loạt làm downstream quá tải hơn | Exponential backoff có jitter, giới hạn retry, deadline toàn yêu cầu |
| **Cạn tài nguyên chung** | Connection pool/worker đầy, dịch vụ không liên quan cùng lỗi | Bulkhead, giới hạn đồng thời, rate limit, quota |
| **Cascade timeout** | Một lời gọi chậm chiếm thread và làm các lời gọi khác đợi | Timeout phù hợp, circuit breaker, degrade an toàn |
| **Queue backlog** | Worker giảm tốc độ, thời gian hoàn tất tăng dù API tiếp nhận vẫn 202 | Đo tuổi message, scale consumer có giới hạn, DLQ, replay có kiểm soát |
| **Thứ tự sự kiện sai** | Retry/trễ khiến trạng thái ghi không theo trình tự dự kiến | Idempotency, version/sequence, reconciliation |
| **Control plane failure** | Deploy/scale/restart không thành công, lỗi bùng khi thay đổi | Cấu hình dự phòng, chạy dựa trên trạng thái đã kiểm chứng khi phù hợp |
| **Phụ thuộc vendor** | PSP/SMS/SSO lỗi theo vùng hoặc nhà cung cấp | Theo dõi theo provider, phương án dự phòng có kiểm thử và quyền phê duyệt |

Một phương án fallback **không luôn an toàn**. Bỏ bước kiểm tra tồn kho hoặc xác thực để “cho hệ thống chạy” có thể tạo sai lệch dữ liệu hoặc rủi ro bảo mật nghiêm trọng. Đánh giá tính đúng đắn, an toàn và quyền quyết định trước khi đưa fallback vào runbook.

### 6.3. Sự cố hiện tại có thể không khớp mức trọng yếu dự kiến

Giả sử Checkout là C1 nhưng chỉ 0,1% yêu cầu ở một vùng thử nghiệm lỗi, trong khi công cụ trích xuất hóa đơn C2 bị ngừng hoàn toàn vào hạn chốt sổ, khiến nhiều doanh nghiệp không hoàn thành nghĩa vụ. Đội ứng phó phải **đánh giá severity theo dữ liệu hiện tại và quy tắc tổ chức**, có thể cập nhật mức độ khi tác động tăng/giảm.

Criticality giúp quyết định **đầu tư giám sát, trực, phương án khôi phục và diễn tập từ trước**; bản đồ journey và dependency giúp **phân cấp đúng khi sự cố xảy ra**.

## 7. Chọn SLI và cảnh báo gắn với hành trình

Nếu chỉ đo CPU và trạng thái pod, đội vận hành có thể bỏ sót những lỗi người dùng thật đang gặp. Nên kết hợp:

- **SLI kết quả:** Tỷ lệ người dùng hoàn tất checkout hợp lệ, số đơn được tạo chính xác, tỷ lệ đăng nhập hợp lệ thành công.
- **SLI thời gian:** Latency toàn hành trình và percentile phù hợp, thời gian hoàn tất job/notification bất đồng bộ.
- **SLI tính đúng đắn:** Tỷ lệ lệch trạng thái thanh toán–đơn hàng, giao dịch trùng, dữ liệu sai hoặc mất.
- **SLI theo phân đoạn:** Region, tenant class, phương thức thanh toán, phiên bản ứng dụng.
- **Tín hiệu phụ thuộc:** Tỷ lệ lỗi/timeout theo downstream, queue age, DB latency/replication lag, trạng thái vendor.
- **Kiểm thử chủ động (synthetic):** Giao dịch thử an toàn từ điểm nhìn người dùng, có kiểm soát tránh tính tiền hoặc tạo tác động thực không mong muốn.

### 7.1. Mẫu định nghĩa một chỉ số

Ví dụ SLI “tỷ lệ hoàn tất đơn trả trước hợp lệ”:

\[
\text{Journey success rate}
= \frac{\text{số hành trình hợp lệ hoàn tất đúng}}
{\text{tổng số hành trình hợp lệ bắt đầu}}
\]

**Cần thống nhất trước**:

1. Điều kiện một hành trình “bắt đầu”: click của người dùng, lần gửi yêu cầu đầu tiên hay transaction ID? Nếu một người nhấn lại nhiều lần, đếm thế nào?
2. Tiêu chí “hợp lệ”: Loại yêu cầu lỗi do input người dùng, giao dịch gian lận bị từ chối hợp lệ hoặc người dùng tự hủy có được loại khỏi mẫu số không?
3. “Hoàn tất đúng”: Đơn được commit, thanh toán nhất quán, không tạo trùng và có trạng thái hiển thị phù hợp.
4. Cửa sổ quan sát: Giao dịch bất đồng bộ có thể hoàn tất sau vài phút; đo theo cohort và deadline nghiệp vụ.
5. Khả năng đo: Event có thể thất lạc hay ghi trùng không? Dữ liệu client/server có đối chiếu được không?

**Đo sai mẫu số tạo kết luận sai.** Nếu chỉ tính HTTP 200 từ Checkout, một giao dịch đã thu tiền nhưng không có đơn có thể bị đếm “thành công”. Nếu đo chỉ bằng request đi vào backend, lỗi CDN chặn người dùng trước đó có thể biến mất khỏi số liệu.

### 7.2. Từ phát hiện đến xác nhận khôi phục

| Giai đoạn | Cần quan sát | Cách sử dụng |
| --- | --- | --- |
| Phát hiện | Journey success rate giảm, latency tăng, synthetic test thất bại | Kích hoạt xem xét sự cố |
| Xác định phạm vi | Phân đoạn theo người dùng/vùng/phiên bản, volume ảnh hưởng | Phân cấp severity theo chính sách và cập nhật IC |
| Khoanh vùng | Trace, error codes, saturation, queue age, phụ thuộc ngoài | Xây giả thuyết có chứng cứ và huy động đúng owner |
| Giảm thiểu | Tỷ lệ lỗi sau rollback/circuit breaker, tải chuyển vùng, tính đúng đắn dữ liệu | Kiểm chứng biện pháp có hiệu quả và an toàn |
| Xác nhận khôi phục | Journey thành công lại, giao dịch cũ được đối soát, backlog giảm về mức bình thường | Chỉ tuyên bố khôi phục khi có bằng chứng end-to-end |
| Sau sự cố | Bản đồ còn đúng không, bước kiểm tra nào thiếu, cảnh báo có đến đúng người | Cập nhật runbook, SLI, sơ đồ và diễn tập |

Một đồ thị error rate xanh lại chưa đủ: cần kiểm tra backlog, giao dịch pending, trạng thái dữ liệu và từng phân đoạn bị ảnh hưởng. Nếu phát hiện thiệt hại dữ liệu hoặc tiền, quy trình đối soát có thể kéo dài sau khi đường phục vụ traffic đã ổn định.

## 8. Tài liệu vận hành tối thiểu để dùng trong incident

Đối với mỗi hành trình trọng yếu, tạo một **journey card** ngắn, có liên kết đến hồ sơ dịch vụ và runbook. Nên chứa:

| Nhóm thông tin | Nội dung tối thiểu |
| --- | --- |
| Mục tiêu | Người dùng nào, làm việc gì, tiêu chí thành công |
| Trọng yếu | Criticality, lý do, hậu quả khi thất bại, khung thời gian nhạy cảm |
| Đường bắt buộc | Bước bắt buộc và dịch vụ phụ trách theo từng biến thể |
| Phụ thuộc lớn | Hệ thống dùng chung, third-party, dữ liệu, sự kiện bất đồng bộ |
| Quan sát | SLI hành trình, dashboard, synthetic test, cảnh báo phụ thuộc |
| Ứng phó | Tuyến trực, owner, kênh liên hệ liên đội, runbook khởi đầu |
| Giảm thiểu | Fallback đã kiểm thử, giới hạn, người có thẩm quyền quyết định |
| Xác nhận khôi phục | Kiểm tra end-to-end, kiểm tra dữ liệu/batch/backlog còn tồn |
| Độ tin cậy | Nguồn chứng cứ, ngày kiểm chứng, thay đổi kiến trúc gần đây |

**Ví dụ journey card rút gọn:**

| Thuộc tính | Hành trình “Thanh toán đơn trả trước” |
| --- | --- |
| Kết quả thành công | Khách có một mã đơn hợp lệ và một kết quả thanh toán nhất quán |
| Nhóm ảnh hưởng | Khách mua trả trước ở các vùng đang triển khai |
| Đường bắt buộc | Edge → Checkout → Inventory/Payment Adapter → Order Store |
| Đường bổ trợ | Order Event → Notification; Recommendation tùy chọn |
| Chỉ số chính | Tỷ lệ hoàn tất đơn đúng, p95 end-to-end, số giao dịch thanh toán–đơn hàng lệch trạng thái |
| Cảnh báo phụ | PSP approval/timeout, DB commit error, event backlog |
| Giảm thiểu | Ẩn tính năng bổ trợ; chuyển provider khi quy trình cho phép; đối soát trước khi retry giao dịch |
| Khôi phục | Giao dịch mẫu hoàn tất; số liệu journey về mức mục tiêu; pending được xử lý; không có thu tiền trùng |

Lưu card ở nguồn dễ tìm từ dashboard, alert và runbook. Nếu tổ chức đã có service catalog, dùng liên kết tới danh mục để xác định owner và lịch trực; không tạo nguồn owner thứ hai dễ sai lệch. Chỉ định nhóm chịu trách nhiệm **duy trì hành trình**, có thể khác với owner của từng dịch vụ trên đường đi.

## 9. Tình huống ứng phó minh họa

### 9.1. Kịch bản

Lúc 09:05 trong sự kiện bán hàng, dashboard tổng thể cho thấy CPU và pod đều bình thường, nhưng tỷ lệ hoàn tất đơn hàng giảm từ 98% xuống 67%. Traces chỉ ra lời gọi Payment Adapter có timeout tăng; cùng lúc queue gửi email tích tụ. Một nhóm kết luận “Notification gây nghẽn” vì queue có số lượng lớn; nhóm khác cho rằng “Payment Provider đang lỗi”.

Áp dụng bản đồ đã chuẩn bị:

1. **Xác định ảnh hưởng:** Đo journey success theo phương thức thanh toán, region, nhóm khách hàng và thời gian bắt đầu. Kiểm tra lỗi từ client, không chỉ backend.
2. **Xác định đường bắt buộc:** Payment Adapter là bước bắt buộc của đơn trả trước trong kịch bản; Notification là bước bất đồng bộ. Email backlog có thể là hậu quả chung hoặc sự cố riêng, chưa phải nguyên nhân được chứng minh.
3. **Khoanh vùng:** Đối chiếu trace payment với mã lỗi và status của provider, kiểm tra saturation/retry, idempotency và số giao dịch đã được provider chấp thuận nhưng đơn chưa ghi.
4. **Điều phối:** Theo chính sách severity, huy động IC nếu phạm vi lớn; IC phân công người điều tra payment, người đo ảnh hưởng khách hàng, người theo dõi tính toàn vẹn dữ liệu và người phụ trách truyền thông.
5. **Giảm thiểu an toàn:** Đánh giá phương án ngừng phương thức thanh toán lỗi hoặc chuyển provider đã được kiểm thử; không retry hàng loạt các giao dịch có trạng thái chưa rõ.
6. **Truyền thông:** Báo rõ hành trình nào bị ảnh hưởng, khoảng thời gian và phương án tạm thời; không khẳng định nguyên nhân gốc khi chưa đủ bằng chứng.
7. **Khôi phục:** Kiểm thử đơn trả trước end-to-end, theo dõi thành công theo phân đoạn, xác minh không thu tiền trùng và đối soát các giao dịch pending; xử lý backlog thông báo theo cam kết riêng.
8. **Cải tiến:** Trong postmortem không đổ lỗi, ghi lại cạnh phụ thuộc chưa rõ, điểm observability thiếu, cơ chế retry gây tải, cách runbook hỗ trợ hoặc cản trở và hành động có người phụ trách.

### 9.2. Ví dụ cách phát biểu trạng thái

**Thông tin ban đầu:** “Từ khoảng 09:05, một phần khách hàng dùng thanh toán trả trước không thể hoàn tất đặt hàng. Chúng tôi đang xác minh phạm vi theo phương thức thanh toán và kiểm tra trạng thái các giao dịch có kết quả chưa rõ. Nhóm ứng phó đang áp dụng biện pháp giảm ảnh hưởng.”

**Thông tin khôi phục:** “Tỷ lệ hoàn tất đơn trả trước đã trở lại mức mục tiêu trong thời gian theo dõi, giao dịch kiểm thử hoạt động và chưa ghi nhận lỗi mới ở các phân đoạn trước đó bị ảnh hưởng. Các giao dịch pending vẫn được đối soát riêng; chúng tôi sẽ tiếp tục cập nhật cho các trường hợp cần xử lý.”

Thông tin này tập trung vào **trải nghiệm người dùng, mức độ chắc chắn và việc còn lại**; không cần suy đoán thủ phạm kỹ thuật hoặc cá nhân.

## 10. Quy trình triển khai trong đội DevOps/SRE

### Giai đoạn A — Chọn phạm vi có tác động

Liệt kê hành trình quan trọng cùng product/business owner. Lấy dữ liệu lỗi và sự cố gần đây, giờ cao điểm, nhóm khách hàng nhạy cảm, nghĩa vụ pháp lý. Chọn trước **3–5 hành trình quan trọng nhất** để làm mẫu, không cố vẽ mọi ngóc ngách ngay từ đầu.

**Đầu ra:** Danh sách journey có chủ thể, tiêu chí hoàn tất, hậu quả khi hỏng và lý do ưu tiên.

### Giai đoạn B — Đi từ hành trình xuống kỹ thuật

Trong workshop có product, developer, SRE và hỗ trợ:

1. Vẽ các bước nghiệp vụ và nhánh quan trọng.
2. Gán dịch vụ/thành phần triển khai cho mỗi bước.
3. Đánh dấu bước bắt buộc, bước có thể suy giảm, trạng thái bất đồng bộ và kết quả cuối cùng.
4. Bổ sung phụ thuộc nền tảng, dữ liệu, vùng và nhà cung cấp ngoài.
5. Thu thập owner, runbook, SLI và dashboard liên quan.

**Đầu ra:** Journey map, dependency graph và ma trận journey-step-service.

### Giai đoạn C — Đối chiếu với hệ thống thật

So sánh sơ đồ với trace, log, queue subscriptions, cấu hình deploy và sơ đồ cloud. Kiểm tra các nhánh ít chạy như provider dự phòng, đăng nhập guest, failover region, retry và replay. Đánh dấu quan hệ chưa xác nhận, người nhận nghiên cứu và hạn xử lý.

**Đầu ra:** Bản đồ kèm mức độ tin cậy của từng cạnh, không đánh đồng bản vẽ với thực tế.

### Giai đoạn D — Gắn với ứng phó

Đặt dashboard theo hành trình, cảnh báo trên SLI kết quả và tín hiệu phụ thuộc, liên kết lịch trực và runbook. Xác định ngưỡng cần gọi IC theo **mức ảnh hưởng của incident**; lập danh sách giảm thiểu được chấp thuận và bước khôi phục có thể kiểm thử.

**Đầu ra:** Journey card có thể mở ngay từ alert/incident ticket.

### Giai đoạn E — Diễn tập và cập nhật

Thực hiện tabletop hoặc game day có kiểm soát: giả lập PSP timeout, DNS lỗi cục bộ, consumer dừng xử lý, database lag hoặc mất vùng. Người tham gia phải giải thích:

- Hành trình nào bị ảnh hưởng ngay, hành trình nào bị ảnh hưởng sau độ trễ?
- Phụ thuộc nào là bắt buộc, phụ thuộc nào có thể suy giảm an toàn?
- Tín hiệu nào xác định được phạm vi người dùng thực tế?
- Khi nào cần kích hoạt Incident Command và kéo thêm các owner?
- Điều kiện khôi phục gồm những gì ngoài việc hết alert?

**Đầu ra:** Ghi nhận khoảng trống, cập nhật runbook/cảnh báo/sơ đồ, thử lại những đường ứng phó thất bại.

### Giai đoạn F — Duy trì qua thay đổi

Thêm bước rà soát journey/dependency khi thay đổi API, tách dịch vụ, chuyển provider, thêm region, bật feature flag, sửa phương thức thanh toán hoặc thay đổi luồng nghiệp vụ. Sau incident, so sánh điều đội **tưởng** sẽ xảy ra với điều **thực tế** đã xảy ra. Đánh dấu vòng đời và ngày xác minh; tránh để một sơ đồ cũ trở thành “sự thật” không ai kiểm tra.

## 11. Chỉ số đánh giá chất lượng bản đồ chuẩn bị ứng phó

| Chỉ số | Cách tính hoặc kiểm thử | Ý nghĩa |
| --- | --- | --- |
| Độ phủ journey trọng yếu | Số journey ưu tiên đã có tiêu chí thành công và owner / tổng journey ưu tiên | Có định nghĩa được trải nghiệm cần bảo vệ không? |
| Độ phủ đường bắt buộc | Số journey đã xác nhận bước bắt buộc, nhánh chính, phụ thuộc và fallback / tổng journey ưu tiên | Có hiểu điều kiện tạo giá trị không? |
| Độ phủ SLI kết quả | Số journey trọng yếu đo được kết quả cuối cùng / tổng journey trọng yếu | Có nhìn thấy lỗi mà người dùng đang gặp không? |
| Độ phủ phụ thuộc kiểm chứng | Số cạnh quan trọng có nguồn chứng cứ mới và owner / tổng cạnh quan trọng | Có thể tin đồ thị đến đâu? |
| Độ phủ kiểm tra khôi phục | Số journey có bài kiểm tra end-to-end và tiêu chí dữ liệu / tổng journey ưu tiên | Có thể tuyên bố khôi phục có căn cứ không? |
| Chất lượng diễn tập | Tỷ lệ tình huống mô phỏng đội tìm đúng owner, đường bắt buộc và kênh giảm thiểu theo mục tiêu | Bản đồ dùng được trong áp lực thực tế không? |
| Sai lệch trong incident | Số lần thiếu cạnh phụ thuộc hoặc nhầm nhánh làm chậm đánh giá / số incident đã rà soát | Cần ưu tiên cải thiện chỗ nào? |

Đặt ngưỡng theo thực tế tổ chức và ưu tiên cải thiện các khoảng trống có hậu quả lớn. “100% sơ đồ đã vẽ” không có nhiều ý nghĩa nếu không định tuyến được người xử lý hoặc không phát hiện hành trình thực tế đang thất bại.

## 12. Sai lầm thường gặp và cách sửa

1. **Gắn “critical” cho mọi thành phần production.** Kết quả là thiếu ưu tiên đầu tư. Cần phân loại dựa trên hành trình, hậu quả và khả năng thay thế, kèm lý do.
2. **Nhầm độ trọng yếu với severity.** Mức C1 dùng để chuẩn bị; incident severity phải đánh giá từ tác động đang xảy ra và chính sách phân cấp.
3. **Chỉ vẽ API call và bỏ qua dữ liệu, queue, vendor, DNS hoặc thao tác thủ công.** Dùng kiểm chứng đa nguồn và kịch bản lỗi để mở rộng đồ thị.
4. **Đánh đồng HTTP 200 với hoàn tất nghiệp vụ.** Định nghĩa SLI từ kết quả cuối cùng, độ trễ và tính đúng đắn của dữ liệu.
5. **Coi mọi cạnh trong trace là bắt buộc.** Gắn loại bước, điều kiện và fallback theo từng hành trình.
6. **Bỏ qua nhánh ít dùng.** Những nhánh như provider dự phòng, guest, failover region thường chỉ lỗi khi cần nhất; phải kiểm thử có kiểm soát.
7. **Retry vô hạn khi downstream chậm.** Có thể làm sự cố lan rộng; cần deadline, backoff, giới hạn tải và cơ chế idempotency.
8. **Chỉ kiểm tra dịch vụ xanh sau rollback.** Phải kiểm tra trải nghiệm người dùng, giao dịch pending, queue và trạng thái dữ liệu.
9. **Không phân công người cập nhật journey map.** Thiết kế thay đổi nhưng sơ đồ không đổi; gắn việc cập nhật vào quy trình thay đổi và postmortem.
10. **Suy đoán nguyên nhân từ tương quan.** Hai lỗi cùng thời điểm có thể do phụ thuộc chung; cần trace, metrics, diễn biến thời gian và phép kiểm chứng giả thuyết.

## 13. Bài tập thực hành

**Bối cảnh:** Một sản phẩm đặt lịch khám có các thành phần: Web, Identity, Appointment API, Slot Database, Payment Adapter, nhà cung cấp thanh toán, Notification Worker, SMS Provider và Recommendation. Người dùng phải đăng nhập để đặt lịch; có thể chọn trả trước hoặc thanh toán tại cơ sở. Khi đặt lịch xong, hệ thống hiển thị mã lịch hẹn; SMS được gửi bất đồng bộ. Có ba sự kiện:

- **A:** Identity lỗi trên một vùng, 35% người dùng không đăng nhập được.
- **B:** SMS Provider không nhận message trong 45 phút, nhưng mã lịch hẹn vẫn được hiển thị sau khi lưu dữ liệu.
- **C:** Payment Adapter timeout với một phương thức trả trước; có một số giao dịch đã được provider chấp thuận nhưng chưa rõ Appointment API có ghi lịch thành công hay không.

**Yêu cầu:**

1. Vẽ hai journey: **đặt lịch trả trước** và **đặt lịch trả tại cơ sở**. Xác định thành công cuối cùng, đường bắt buộc, các bước bất đồng bộ và những nhánh không cần Payment Adapter.
2. Phân loại sơ bộ mức trọng yếu của Identity, Appointment API, Slot Database, Payment Adapter, Notification Worker và Recommendation; với mỗi mức phải nêu lý do và điều kiện có thể làm đánh giá thay đổi.
3. Vẽ đồ thị phụ thuộc và ghi chiều mũi tên theo quy tắc **bên dùng → bên cung cấp**. Thêm phụ thuộc nền tảng dùng chung mà nhóm cần kiểm tra.
4. Với sự kiện A/B/C, nêu hành trình chịu ảnh hưởng, nhóm người dùng, dữ liệu cần thu thập để đánh giá severity và phương án giảm thiểu an toàn.
5. Đề xuất ít nhất ba SLI theo **kết quả người dùng**, một SLI cho xử lý bất đồng bộ và hai phép kiểm tra **khôi phục** (bao gồm tính đúng đắn).
6. Chỉ ra vì sao **không được tự động retry thanh toán** trong sự kiện C khi trạng thái giao dịch chưa rõ; đề xuất cách đối soát và phòng ngừa xử lý trùng.
7. Viết một thông điệp cập nhật trạng thái không đổ lỗi, thể hiện rõ điều đã biết, điều chưa chắc chắn và công việc đang làm.

**Gợi ý tự đối chiếu:**

- Identity là phụ thuộc bắt buộc trong cả hai journey theo chính sách bài tập. Payment Adapter chỉ bắt buộc cho nhánh trả trước. Recommendation không phải đường bắt buộc để đặt lịch.
- SMS Provider không làm thất bại việc **đặt lịch ngay lúc đó** nếu mã đã lưu/hiển thị, nhưng cần đo thời gian gửi SMS và đánh giá nghĩa vụ liên lạc; hậu quả có thể tăng theo thời gian.
- Trạng thái “đã chấp thuận thanh toán nhưng lịch chưa rõ” là rủi ro **nhất quán dữ liệu và giao dịch trùng**, cần reconciliation/idempotency trước khi retry.
- Nếu Identity hỏng trên một vùng, độ trọng yếu của dịch vụ không tự quyết định severity; tỷ lệ người dùng thật chịu ảnh hưởng, thời gian và fallback mới là đầu vào đánh giá.

## 14. Checklist sẵn sàng cho một hành trình trọng yếu

- [ ] Có **persona, điểm bắt đầu, kết quả thành công**, thời hạn và nhánh hành trình quan trọng.
- [ ] Có **lý do ưu tiên/criticality** dựa trên tác động người dùng, dữ liệu, kinh doanh và nghĩa vụ.
- [ ] Mỗi bước đã phân biệt **bắt buộc, tùy chọn, bất đồng bộ** và fallback được chấp thuận.
- [ ] Có đồ thị dependency với chiều đúng, bao gồm **dịch vụ, dữ liệu, nền tảng, vùng và vendor** quan trọng.
- [ ] Có bằng chứng cho các cạnh quan trọng; **những chỗ chưa xác minh** được đánh dấu.
- [ ] Có liên kết owner, on-call, nhóm hỗ trợ và runbook của các dịch vụ trên đường đi.
- [ ] Có SLI **kết quả người dùng** và tín hiệu kỹ thuật đủ để phát hiện, xác định phạm vi, tìm nguyên nhân.
- [ ] Có cách kiểm tra **tính đúng đắn dữ liệu**, idempotency, backlog và giao dịch pending sau giảm thiểu.
- [ ] Có phương án **giảm thiểu an toàn**, giới hạn và người có thẩm quyền quyết định.
- [ ] Có hướng dẫn khi nào kích hoạt **Incident Command** và cách cập nhật thông tin ảnh hưởng.
- [ ] Đã kiểm thử qua diễn tập/tabletop; có ngày kiểm chứng, người phụ trách và quy trình cập nhật sau thay đổi.

**Ghi nhớ:** Một hành trình trọng yếu chỉ được coi là sẵn sàng ứng phó khi đội có thể lần từ **triệu chứng của người dùng → bước hành trình → dịch vụ và phụ thuộc → người có thể xử lý → biện pháp giảm thiểu → bằng chứng khôi phục**. Chính chuỗi liên kết này giúp quản lý sự cố có cơ sở, tránh suy đoán và liên tục cải thiện sau mỗi lần diễn tập hoặc incident.
