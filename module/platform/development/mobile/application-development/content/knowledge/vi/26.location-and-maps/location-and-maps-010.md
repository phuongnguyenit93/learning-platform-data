# Bảo vệ lịch sử vị trí và giới hạn thời gian lưu dữ liệu

## 1. Từ một tọa độ đến một hồ sơ di chuyển

Một nhân viên kỹ thuật dùng ứng dụng di động **Sổ tay hiện trường** để đánh dấu vị trí thiết bị, xem bản đồ công việc và, khi chủ động bật chức năng, ghi tuyến đường khảo sát. Một tọa độ riêng lẻ có vẻ chỉ phục vụ hiển thị một ghim trên bản đồ. Nhưng **nhiều tọa độ kèm thời gian** có thể tiết lộ địa điểm thường xuyên lui tới, lịch trình làm việc, chỗ ở, thói quen và các điểm nhạy cảm. Ngay cả khi không lưu họ tên, chuỗi vị trí có thể đủ để nhận diện một người trong một số hoàn cảnh.

Nếu ứng dụng liên tục ghi GPS rồi giữ dữ liệu không có ngày hết hạn, nó có thể vẫn hoạt động đúng trên giao diện nhưng tạo một kho lịch sử nhạy cảm vượt xa nhu cầu thực. Việc chỉ xóa bảng `locations` trong thiết bị cũng chưa chắc xóa những bản sao đã:

- Đồng bộ lên máy chủ và các thiết bị khác.
- Chuyển sang hệ thống phân tích, logs, crash reports hoặc dịch vụ bản đồ bên thứ ba.
- Đưa vào queue offline, tệp xuất, ảnh/screenshot có EXIF tọa độ.
- Sao lưu trong database snapshots, object storage hoặc backup.
- Gắn vào một bản ghi báo cáo có chính sách lưu trữ riêng.

Do đó bài toán **không kết thúc sau khi xin quyền vị trí**. Nó là quá trình quản trị dữ liệu từ lúc phát sinh đến khi xóa hoặc chuyển thành dạng ít nhạy cảm hơn.

Bài thuộc chương **Vị trí và bản đồ** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng khi cần. Nội dung tập trung vào **bảo vệ lịch sử vị trí và thời hạn lưu**, có ví dụ Android (Kotlin/Room/WorkManager) và iOS (Swift/Core Location/SwiftData hoặc SQLite/file protection), backend và các trường hợp đồng bộ đa thiết bị. Không có `SPECIAL_NOTE` hoặc bộ `PRACTICE_CONTEXT` bổ sung trong đầu vào.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện dữ liệu vị trí **đơn lẻ, liên tục, suy diễn, đã làm thô và dữ liệu phụ trợ** có nguy cơ tiết lộ thông tin di chuyển.
2. Xây dựng **bảng mục đích–loại dữ liệu–độ chính xác–nguồn–người truy cập–thời hạn lưu–nơi lưu–cách xóa** trước khi thu thập.
3. Phân biệt **permission hệ điều hành**, **sự đồng ý/mục đích xử lý**, **quyền backend** và **chính sách giữ/xóa**, tránh coi một lần người dùng nhấn Allow là giấy phép giữ dữ liệu mãi.
4. Giảm lượng dữ liệu bằng cách chọn **foreground/one-shot**, coarse/approximate accuracy, sampling theo mục tiêu, tổng hợp hoặc chỉ giữ kết quả.
5. Tính **thời hạn hết hiệu lực (TTL)** từ mốc thời gian được định nghĩa rõ; xử lý timestamp UTC, clock skew, thay đổi policy và thiết bị offline.
6. Thiết kế dữ liệu vị trí bảo vệ bằng **phân vùng tài khoản, giới hạn quyền truy cập, mã hóa trong truyền và lưu, bảo vệ khóa và audit tối thiểu**.
7. Triển khai **hết hạn và yêu cầu xóa** xuyên thiết bị, server, offline outbox, cache, backups và bộ xử lý thứ ba, không để đồng bộ hồi sinh dữ liệu.
8. Thiết kế UX cho **xem/xóa/xuất lịch sử, tắt thu thập, đổi độ chính xác**, cùng fallback khi người dùng từ chối.
9. Kiểm thử race giữa delete/sync, restore backup, process death, quyền bị thu hồi, đa tài khoản và giới hạn giữ dữ liệu.

### 1.2. Tình huống xuyên suốt

Ứng dụng thử có tài khoản **A** và **B**, một báo cáo hiện trường `REPORT-101`, và ba chức năng độc lập:

| Chức năng | Dữ liệu thực sự cần | Mức thu thập gợi ý |
|---|---|---|
| **Đánh dấu vị trí báo cáo** | Một địa điểm user chọn, có thể chỉ cần tên khu vực hoặc điểm bản đồ. | Một lần tại thao tác, không lưu chuỗi GPS liên tục. |
| **Đang dẫn đường đến điểm làm việc** | Vị trí hiện tại để cập nhật UI và chỉ đường. | Dùng trong phiên dẫn đường, dừng khi kết thúc; không mặc định lưu đường đi. |
| **Ghi lịch sử khảo sát do user chủ động bật** | Dãy điểm và dấu thời gian trong một phiên xác định. | Lấy điểm theo điều kiện đo và quyền, dừng đúng phiên, áp dụng retention cụ thể. |

Những chức năng khác nhau **không được tự chia sẻ dữ liệu vị trí** chỉ vì một permission OS đã cấp. Ví dụ bản đồ có thể hiển thị vị trí hiện tại mà **không** lưu lịch sử; một báo cáo có thể cần giữ **địa điểm đã xác nhận** lâu hơn dữ liệu GPS thô dùng để tạo ra nó.

## 2. Lịch sử vị trí là dữ liệu nhạy cảm ngay cả khi không có tên

### 2.1. Những thành phần nên xem xét

| Trường dữ liệu/nguồn | Có thể tiết lộ gì? | Có luôn cần lưu không? |
|---|---|---|
| `latitude, longitude` | Địa điểm, nơi ở, nơi làm việc, nơi thường đến. | Không. Chỉ dùng tại chỗ nếu cần hiển thị hiện thời. |
| `recordedAt` | Thời điểm ở một địa điểm, chu kỳ sinh hoạt, giờ làm. | Chỉ khi logic nghiệp vụ yêu cầu. |
| `horizontalAccuracy` | Mức tin cậy của fix; có thể suy phạm vi địa điểm. | Chỉ giữ nếu cần giải thích độ chính xác sau này. |
| `altitude, speed, course` | Phương tiện, chuyển động, tầng/cao độ. | Không mặc định; bỏ khi chỉ cần ghim bản đồ. |
| `tripId / deviceId` | Liên kết nhiều điểm thành hành trình, liên kết giữa thiết bị. | Dùng ID mờ và retention phù hợp. |
| `geofence event` | Có mặt/vắng mặt tại vùng nhạy cảm theo thời gian. | Có thể chỉ cần trạng thái tác vụ, không giữ mọi lần vào/ra. |
| `reverse-geocoded address` | Địa chỉ/điểm đến cụ thể có thể nhạy cảm như tọa độ. | Chỉ giữ trường cần thiết, không mặc định full address. |
| `map search query / viewport` | Người dùng quan tâm đến một khu vực, nơi đã xem dù chưa đến. | Không nên log bừa bãi. |
| `photo EXIF GPS` | Vị trí ẩn trong ảnh đính kèm/xuất. | Xem policy riêng cho ảnh/báo cáo. |
| `push, analytics, crash, server logs` | Có thể mang tọa độ qua URL, payload, error string. | Cần loại bỏ/redact trước khi phát sinh. |

**Nhóm dữ liệu liên kết** có thể nhạy cảm hơn từng trường đơn: `(tọa độ, dấu thời gian, account ID)` trở thành một lịch sử di chuyển có thể liên kết người thật. Đổi tên trường hoặc hash user ID không tự làm dữ liệu vô danh.

### 2.2. Bốn kiểu dữ liệu cần chính sách riêng

1. **Current location tạm thời**: một fix dùng để định tâm bản đồ, có thể giữ trong RAM đến khi user rời chức năng.
2. **Raw location history**: nhiều fixes thời gian–vị trí, có thể cần tạm để tính đường đi; rủi ro cao.
3. **Derived location data**: quãng đường, thời gian di chuyển, vùng đã kiểm tra, các điểm dừng; có thể vẫn nhạy cảm.
4. **Confirmed business record**: địa điểm user chủ động đính vào một báo cáo, có mốc retention nghiệp vụ độc lập.

Không được nói “đã xóa vị trí” khi chỉ xóa raw points mà còn giữ một **timeline chi tiết có cùng khả năng suy ra đường đi**. Cũng không nên xóa nhầm địa chỉ đã được user đưa vào báo cáo chính thức nếu yêu cầu xóa chỉ áp dụng dòng telemetry tạm; cần giải thích phạm vi dữ liệu và quyền xử lý.

### 2.3. Threat model tối thiểu

~~~mermaid
flowchart LR
    OS[GPS / Wi-Fi / Cell / Core Location] --> APP[Ứng dụng Android hoặc iOS]
    APP --> RAM[Live state và buffer RAM]
    APP --> LOCAL[Local DB, file, offline outbox]
    APP --> MAP[Map SDK / geocoding provider]
    LOCAL --> CLOUD[API và backend database]
    CLOUD --> JOB[Background jobs / analytics]
    CLOUD --> BACKUP[Backup và replicas]
    CLOUD --> EXPORT[Export / admin UI]
    MAP --> THIRD[Nhà cung cấp bên thứ ba]
~~~

Tại **mỗi mũi tên** cần trả lời: dữ liệu nào đi qua, có cần thiết không, ai là controller/processor tương ứng theo hợp đồng, có mã hóa và xác thực không, ai được đọc, hết hạn khi nào và cách xóa/thu hồi ra sao.

### 2.4. Những đối tượng/rủi ro cần xét

- Thiết bị bị thất lạc hoặc người khác dùng chung.
- Tài khoản bị chiếm đoạt, nhân viên support có quyền quá rộng.
- Một backend endpoint thiếu row-level authorization.
- Third-party map/analytics SDK âm thầm gửi tọa độ qua telemetry.
- Crash/log pipeline giữ request URL chứa lat/lon.
- Old offline device tiếp tục upload dữ liệu đã bị xóa trên server.
- Backup restore đưa các bản ghi đã hết TTL trở lại.
- Vụ rò rỉ dữ liệu tổng hợp đủ chi tiết để truy ra nhà riêng hoặc lịch trình.

Mục tiêu bảo vệ không chỉ là **không để người khác đọc**, mà còn **không thu thập quá mức, không giữ lâu hơn cần, không hiển thị sai phạm vi và không tái xuất hiện sau xóa**.

## 3. Xác định mục đích trước khi xây bảng `location_history`

### 3.1. Bảng inventory mẫu

| Data/purpose | Độ chi tiết | Thời gian sử dụng | Nơi xử lý | Quy tắc không được quên |
|---|---|---|---|---|
| Định tâm bản đồ | Một current fix, coarse nếu đủ. | Khi màn đang dùng. | RAM của app. | Không tự ghi lịch sử. |
| Gợi ý điểm hiện trường gần nhất | Vùng/khoảng cách, không cần toàn bộ track. | Trong lượt user tìm. | Trên thiết bị nếu có thể. | Không upload tọa độ chính xác chỉ để lấy gợi ý. |
| Ghi tuyến khảo sát | Các điểm có timestamp/accuracy và phiên hợp lệ. | Trong explicit recording session. | DB private rồi server nếu user chọn sync. | Dừng khi user hủy; TTL rõ cho raw points. |
| Tổng hợp chuyến khảo sát | Thời lượng/quãng đường hoặc vùng chung. | Để xem báo cáo hiệu suất nếu có nhu cầu thật. | Derived record với quyền riêng. | Derived data có thể vẫn nhận dạng; TTL riêng. |
| Địa điểm đã xác nhận trên báo cáo | Điểm/địa chỉ user chọn. | Theo vòng đời báo cáo. | Repository/business DB. | Không tự xóa đồng bộ với raw track TTL nếu thuộc retention business khác. |
| Sự kiện hệ thống/cảnh báo | Mã trạng thái, lỗi, độ trễ; thường **không** cần tọa độ. | Chẩn đoán và vận hành. | Observability. | Ngăn lọt lat/lon vào logs. |

Một **bảng inventory** nên ghi thêm owner nghiệp vụ, quốc gia xử lý, nhà cung cấp, mục tiêu pháp lý, cơ sở xử lý, đối tượng có quyền xóa và điều kiện legal hold nếu có. Đừng biến “thông tin kỹ thuật” thành lý do lưu mãi toàn bộ GPS.

### 3.2. Phân biệt dữ liệu dùng một lần và lịch sử

User bấm “Lấy vị trí” để gắn báo cáo:

~~~text
User action
  → OS trả một CLLocation/Location
  → Kiểm tra quyền, age, accuracy và user intent
  → Cho user xác nhận địa điểm
  → Lưu địa điểm đã chọn theo report ownership
  → Giải phóng source và xóa raw fix không cần thiết
~~~

Không có yêu cầu “giữ mọi fix 30 ngày” chỉ vì app dùng API vị trí. Nếu sản phẩm cần lịch sử để audit hành trình, phải là **một chức năng độc lập** có mô tả, thời hạn và cách tắt/xóa tương ứng.

### 3.3. Nguyên tắc mục đích không được tự mở rộng

Một permission hệ điều hành cho phép app lấy vị trí trong phạm vi nhất định; nó **không tự cho phép** bán/chia sẻ lịch sử cho bên thứ ba, dùng lại cho quảng cáo hay tạo báo cáo giám sát nhân viên. Mỗi mục đích mới cần privacy review, disclosures/consent hoặc cơ sở xử lý hợp lệ theo quy định áp dụng, và UI không gây hiểu nhầm.

## 4. Giảm dữ liệu ở nguồn: không phải thu rồi mới tìm cách xóa

### 4.1. Chọn vị trí tối thiểu cần thiết

| Nhu cầu | Thu thập phù hợp hơn | Nên tránh |
|---|---|---|
| Hiển thị thời tiết theo khu vực. | Thành phố/khu vực hoặc coarse location. | Lịch sử GPS từng phút. |
| Hiển thị điểm làm việc gần đó. | Current fix hoặc vùng user chọn trên bản đồ. | Tracking liên tục khi app không tương tác. |
| Một ghim báo cáo. | User chọn điểm hoặc nhập địa chỉ. | Lưu các điểm GPS trung gian khi chờ fix. |
| Chỉ đường thời gian thực. | Location stream khi navigation session active. | Tự động ghi lịch sử không hạn định. |
| Ghi lại tuyến khảo sát có opt-in. | Dãy điểm theo độ chính xác/tần suất cần thiết. | Lấy every frame hoặc giữ cả raw và derived không thời hạn. |

Android có coarse/approximate và fine/precise theo OS; iOS có `reducedAccuracy`/`fullAccuracy`. **Luôn chấp nhận quyền hẹp hơn khi đủ đáp ứng chức năng**. Không liên tục xin nâng full precision chỉ vì có thể.

### 4.2. Điều chỉnh tần suất không biến dữ liệu thành vô hại

Lấy điểm mỗi 15 giây trong hai giờ cho khoảng:

\[
N=\frac{2\times60\times60}{15}=480\text{ điểm}
\]

trong điều kiện nguồn thực sự phát đều và không mất mẫu. Với 20 phiên như vậy, lý thuyết đã có **9.600 điểm**, đủ tạo một lịch sử chi tiết. Thay lấy mỗi 15 giây bằng **mỗi 60 giây** sẽ còn **120 điểm/phiên**, giảm khoảng 75% số điểm trong giả định lý tưởng; nhưng việc giảm mật độ **không làm lịch sử thành dữ liệu vô danh**.

Sampling thật phụ thuộc OS, khoảng cách di chuyển, accuracy và background restrictions. Chọn sampling interval/distance filter theo chất lượng nghiệp vụ; không hứa có đúng N points.

### 4.3. Giảm độ chính xác và giới hạn hiển thị

Thay tọa độ cụ thể bằng một vùng/lưới có thể giảm độ phân giải của dữ liệu. Tuy nhiên:

- Cắt số chữ số thập phân của lat/lon không tương đương một vùng kích thước cố định theo mét ở mọi vĩ độ.
- Một điểm làm tròn hoặc geohash có thể vẫn trùng nhà riêng/địa điểm nhạy cảm.
- Tổng hợp theo nhóm quá nhỏ hoặc theo giờ có thể làm lộ cá nhân.
- Kết hợp nhiều điểm coarse qua thời gian vẫn có thể suy đoán tuyến di chuyển.

Nếu mục tiêu là thống kê, cân nhắc **giảm địa lý + giảm thời gian + ngưỡng nhóm tối thiểu + kiểm soát truy vấn**; không dùng từ **“ẩn danh hoàn toàn”** nếu chưa đánh giá tái nhận dạng.

### 4.4. Chỉ lưu kết quả khi có thể

Ví dụ business cần quãng đường khảo sát cuối phiên. Có thể tính tổng quãng đường trên thiết bị, cho user xem và lưu **một tổng số cùng khoảng thời gian**, bỏ raw trace nếu nghiệp vụ không cần tái dựng tuyến. Nhưng ngay cả quãng đường + thời gian + account ID vẫn là derived personal data khi có khả năng liên kết, cần TTL và access control.

### 4.5. Xóa dữ liệu trung gian

Thuật toán route matching/reverse geocoding có thể tạo nhiều candidate positions, distance matrices và temporary files. Đừng chỉ áp retention lên bảng lịch sử chính; mọi **intermediate cache, result file, job payload** có thể giữ dấu vết vị trí. Thời hạn xóa của chúng nên bằng hoặc ngắn hơn nhu cầu xử lý tương ứng.

## 5. Thiết kế bảng chính sách lưu trữ trước khi viết cơ chế TTL

Không có một con số **30 ngày** đúng cho mọi loại vị trí, quốc gia, nhóm người dùng và nghiệp vụ. Hãy lập retention policy theo **mục đích, mức nhạy cảm, khả năng khôi phục, quy định và nhu cầu thực**.

### 5.1. Ví dụ chính sách đào tạo (không phải chuẩn pháp lý)

| Data class | Mốc tính thời hạn | TTL minh họa | Lý do nghiệp vụ trong ví dụ |
|---|---|---|---|
| **LIVE_FIX**: current location để định tâm bản đồ. | Kết thúc tương tác/session. | **Không lưu bền vững**. | Chỉ cần hiện thời. |
| **RAW_TRACK_POINT**: điểm GPS thô từ phiên khảo sát. | `recordedAt` của từng điểm. | **24 giờ**. | Tính và đối chiếu sơ bộ phiên. |
| **SESSION_SUMMARY**: quãng đường/tổng thời lượng/báo cáo tối thiểu. | `sessionEndedAt`. | **7 ngày**. | User rà soát kết quả sau phiên. |
| **COARSE_AGGREGATE**: số lượt theo vùng/ngày có biện pháp giảm rủi ro. | `aggregationPeriodEndedAt`. | **30 ngày**. | Xem xu hướng ngắn hạn. |
| **REPORT_PIN**: địa điểm user chủ động gắn vào hồ sơ công việc. | Theo vòng đời báo cáo. | **Theo chính sách hồ sơ riêng**. | Có thể phải giữ dài hơn raw track nhưng chỉ điểm cần thiết. |
| **LOCATION_ERROR_EVENT**: mã lỗi không chứa tọa độ. | `createdAt`. | Ví dụ **7 ngày**. | Chẩn đoán lỗi kỹ thuật. |

**24 giờ/7 ngày/30 ngày chỉ là dữ kiện bài học**. Không viện dẫn chúng như giới hạn bắt buộc của Android, Apple, luật bảo vệ dữ liệu hay Google Play. Trong một sản phẩm thật, policy phải được phê duyệt qua privacy/legal/security review và hiển thị dễ hiểu.

### 5.2. Một bản ghi chính sách phải có gì?

~~~yaml
# Mô tả học thuật, KHÔNG phải file cấu hình được tạo trong repo.
policyId: raw-track-v1
dataClass: RAW_TRACK_POINT
purpose: temporary_route_processing
retentionBasis: recordedAt
ttlSeconds: 86400
maxPrecision: feature_required
storage: app_private_and_authorized_backend
accessScope: account_and_workflow
deletionMode: scheduled_purge_or_on_user_request
backupHandling: expire_again_after_restore
exceptions: reviewed_legal_hold_only
~~~

Một rule chỉ ghi `ttlDays: 7` mà không có **mốc bắt đầu**, **đối tượng chịu trách nhiệm xóa**, **scope bản sao** và **ngoại lệ được kiểm soát** là chưa đủ. `policyId` giúp audit và migration khi thay đổi yêu cầu.

### 5.3. Trình tự phê duyệt chính sách

1. Xác định user value và dữ liệu tối thiểu thực sự cần.
2. Thẩm định rủi ro tái nhận dạng, giám sát, xuất khẩu/xử lý bởi bên thứ ba.
3. Chọn TTL ngắn phù hợp và xác định mốc tính.
4. Kiểm tra yêu cầu luật, hợp đồng, lưu chứng cứ hay quyền xóa đặc thù nếu áp dụng.
5. Viết notice/copy UX và kiểm soát access/delete/export.
6. Áp dụng vào schema, API, job và backup retention.
7. Kiểm thử cả **hết hạn tự động** và **xóa theo yêu cầu** trước khi phát hành.

## 6. Tính TTL và xử lý thời gian đúng

### 6.1. Công thức đơn giản nhưng quan trọng

Với policy TTL theo số giây:

\[
\text{expiresAt}=\text{retentionBasisTime}+\text{ttlSeconds}
\]

Một bản ghi **hết hạn tại hoặc sau** mốc đó:

\[
\text{expired}=(\text{nowUTC}\ge\text{expiresAtUTC}).
\]

Đây là **quy ước của bài học**: tại đúng `expiresAt`, bản ghi không còn được hiển thị hoặc dùng trong query thường. Backend job xóa bytes vật lý có thể được lập lịch và chạy sau đó, nhưng **logical access phải ngừng ngay khi hết hạn**. Nếu policy cần grace period hoặc retention luật, phải được định nghĩa tường minh.

### 6.2. `recordedAt` khác `receivedAt`

Thiết bị có thể ghi một point lúc **09:00 UTC**, offline hai ngày, rồi server nhận lúc **09:00 UTC hai ngày sau**. Nếu mục đích là “giữ raw point tối đa 24 giờ kể từ khi xảy ra”, tính từ `receivedAt` sẽ **vô tình kéo dài thêm hai ngày**. Khi nhận, server phải quyết định:

- Không chấp nhận/không lưu raw data đã hết TTL.
- Hoặc xử lý thoáng qua để rút derived result được phép, rồi loại raw data ngay.
- Không để upload retry reset `recordedAt` hoặc `expiresAt`.

Nhưng **timestamp do client cung cấp không hoàn toàn đáng tin**: clock có thể sai hoặc cố ý bị sửa. Thiết kế cần so sánh với server receive time, giới hạn độ lệch/tuổi được chấp nhận, signed session boundaries và canonical policy. Không tự dùng client clock làm nguồn thẩm quyền cho mọi trường hợp.

### 6.3. UTC và múi giờ

Lưu timestamp dưới dạng **UTC instant** (`2026-04-01T09:00:00Z`), chuyển sang timezone người dùng **chỉ khi hiển thị**. Chuyển múi giờ, ngày có DST, ngày cuối tháng hoặc locale định dạng **không** được kéo dài/thu ngắn TTL tính theo giây.

Khi business policy nói “hết hạn cuối ngày địa phương” thay vì 24 giờ, phải lưu **timezone IANA của kỳ dữ liệu** và quy tắc lịch riêng; không cộng 24 giờ để đại diện mọi ngày trong một timezone có DST.

### 6.4. Giữ phiên bản policy khi thay đổi

Nếu app đang dùng TTL 30 ngày rồi sửa còn 7 ngày:

- Xác định rõ policy mới có áp dụng cho **bản ghi cũ** hay chỉ dữ liệu mới, theo review/quy định.
- Nếu áp dụng cho bản cũ, recompute `expiresAt` và purging theo kế hoạch; không chỉ thay một hằng số trong code.
- Nếu pháp luật/hợp đồng yêu cầu giữ một số hồ sơ, phân biệt đúng **data class và exception**, không bật một flag “retain forever” toàn account.
- Đảm bảo bản sao offline/server/backup cùng hiểu phiên bản chính sách tương ứng.

### 6.5. Hết TTL là chặn truy cập trước, dọn bytes sau

~~~text
Time now >= expiresAt
  → Query/API không còn trả raw location
  → App UI không còn hiển thị lịch sử hết hạn
  → Sync worker không còn upload/revive record đó
  → Cleanup job xóa DB/cache/file theo SLA vận hành
  → Backup retention/restore path loại bản ghi hết hạn
~~~

“Job xóa chạy mỗi đêm” **không** có nghĩa phải để data quá TTL truy cập công khai cả ngày. Để giảm cửa sổ lộ dữ liệu, filters trong query/API phải dựa trên `expiresAt > now` ngay cả khi cron/WorkManager chưa thực thi.

## 7. Kiến trúc privacy-aware cho dữ liệu vị trí

Một hệ thống location history có thể được chia thành **đường thu**, **đường sử dụng** và **đường xóa**. Không cho screen tự chèn fix liên tục vào DB mà không có kiểm soát purpose.

~~~mermaid
flowchart TD
    USER[User action: bản đồ / khảo sát / ghim báo cáo] --> INTENT[FeatureSessionCoordinator]
    INTENT --> GATE[Permission + purpose + account + foreground policy]
    GATE --> LOCATION[Android Location / iOS Core Location]
    LOCATION --> FILTER[Age, accuracy, source và sampling filter]
    FILTER --> POLICY[Data policy engine: class, TTL, precision]
    POLICY --> EPHEMERAL[Live RAM state, không persist]
    POLICY --> LOCAL[Private local history + expiresAt]
    POLICY --> REPORT[User-confirmed report pin]
    LOCAL --> OUTBOX[Authorized offline outbox]
    OUTBOX --> API[Backend authorization + policy validation]
    API --> SERVER[(Account-scoped data store)]
    SERVER --> DERIVED[Minimized derived data]
    POLICY --> DELETE[Retention + deletion coordinator]
    LOCAL --> DELETE
    OUTBOX --> DELETE
    SERVER --> DELETE
    DERIVED --> DELETE
    DELETE --> ACK[Deletion status + reconciliation]
~~~

**Điểm chặn quan trọng:** một location update chỉ được persist khi `FeatureSessionCoordinator` còn hoạt động, người dùng đã bật đúng chức năng, quyền OS còn đủ, account/report owner vẫn khớp và `DataPolicy` cho phép lưu. Nếu chỉ cần vị trí hiện tại để xem bản đồ, dữ liệu có thể dừng ở RAM, không cần đi qua DB/outbox/server.

### 7.1. Ba mức owner khác nhau

| Owner | Dùng cho | Không nên phụ trách |
|---|---|---|
| **Screen/session owner** | Một yêu cầu vị trí hoặc track phiên user đã bật. | Quyết định giữ dữ liệu vô thời hạn. |
| **Local repository** | Mã hóa/lưu, TTL filtering, account partition, outbox. | Tự ý mở GPS nền. |
| **Backend retention/deletion owner** | Quyền truy cập, server timestamps, purge, backup/processor coordination. | Tin tưởng mọi client timestamp và yêu cầu chỉnh data bất kỳ. |

Không chuyển thẳng `CLLocation`/`android.location.Location` vào analytics service. Đầu tiên ánh xạ sang **domain data tối thiểu**, rồi quyết định có phải lưu hay không.

### 7.2. Event envelope giúp truy vết đúng mục đích

~~~json
{
  "pointId": "opaque-random-id",
  "accountId": "A",
  "sessionId": "survey-opaque-id",
  "dataClass": "RAW_TRACK_POINT",
  "purpose": "survey_route_processing",
  "recordedAt": "2026-04-01T09:00:00Z",
  "expiresAt": "2026-04-02T09:00:00Z",
  "accuracyMeters": 25,
  "policyId": "raw-track-v1",
  "coordinateStoredSeparately": true
}
~~~

Đây là **metadata giả lập**, không phải payload API đầy đủ. Tọa độ thực được xử lý trong trường/đối tượng dữ liệu riêng có bảo vệ; **đừng log cả envelope** nếu chứa user/account/session ID và không có nhu cầu. Mốc `expiresAt` được tính theo event và policy tin cậy, backend cần xác minh chứ không chấp nhận bất kỳ hạn sử dụng nào client gửi.

### 7.3. Live data và historical data cần hai queries khác nhau

Màn bản đồ có thể lấy current fix từ OS rồi vẽ chấm xanh; màn lịch sử lấy **chỉ records còn hạn** từ repository. Không đưa camera-like continuous GPS subscription vào một `StateFlow` toàn ứng dụng rồi persist mọi update tự động. Những derived points đã hết hạn phải được loại khỏi map overlays, không chỉ khỏi danh sách văn bản.

### 7.4. Chia tách quyền đọc trên backend

- **Owner user** chỉ được đọc các lịch sử mà chính sách cho phép họ xem.
- **Team reviewer** chỉ được xem dữ liệu gắn báo cáo được phân quyền, không được truy vấn lịch sử GPS thô của mọi nhân viên.
- **Support/operations** ưu tiên metadata trạng thái không có tọa độ; truy cập dữ liệu nhạy cảm cần phê duyệt/audit.
- **Processor** có tài khoản dịch vụ và scope tối thiểu, không lấy nguyên bộ data để thử nghiệm/analytics.

Không dựa duy nhất vào `WHERE owner_id = ?` do client gửi; server phải lấy principal đã xác thực, enforce authorization và policy expiry ở query/API.

## 8. Android: xin quyền tối thiểu trước khi thu thập

### 8.1. Cách chọn quyền theo tính năng

| Chức năng | Android permission/access | Lưu ý về privacy |
|---|---|---|
| Chọn khu vực bằng tay hoặc bản đồ tĩnh. | Có thể **không cần location permission**. | Tránh lấy GPS nếu user đã cung cấp điểm. |
| Lấy vị trí hiện tại gần đúng. | `ACCESS_COARSE_LOCATION` khi phù hợp. | Android 12+ user có thể chọn approximate. |
| Tính vị trí chính xác theo mục đích thật. | `ACCESS_FINE_LOCATION` theo API/OS, vẫn có thể nhận approximate. | Không tự buộc upgrade nếu sản phẩm dùng coarse được. |
| Theo dõi đang foreground trong phiên user bật. | Foreground location scope, service nếu thực sự cần duy trì theo vòng đời app. | Không tự lưu history khi chỉ hiển thị live. |
| Theo dõi trong nền thật sự cần cho core functionality. | `ACCESS_BACKGROUND_LOCATION` theo điều kiện OS/target/Google Play; FGS rules nếu áp dụng. | Không dùng như permission mặc định; có review/disclosure riêng. |

Android 11+ có cơ chế cấp quyền một lần trong ngữ cảnh location; Android có thể thu hồi/reset quyền. **Không** dùng giá trị `wasLocationGranted` trong Preferences làm nguồn thật. Trước tác vụ, kiểm tra permission hiện tại; khi user đổi Settings hoặc app resume, đánh giá lại điều kiện. Trạng thái quyền OS và quyền lưu lịch sử là **hai tầng khác nhau**.

### 8.2. Không yêu cầu background để giữ lịch sử có sẵn

Ứng dụng có thể đọc và hiển thị **những bản ghi lịch sử được phép còn lưu trong DB** mà không cần `ACCESS_BACKGROUND_LOCATION`. Background permission chỉ liên quan **thu thập location khi app không ở foreground** trong phạm vi OS. Không thể dùng nhu cầu “người dùng muốn xem lại đường cũ” làm lý do xin theo dõi GPS nền.

### 8.3. Dừng nguồn cập nhật khi session kết thúc

`FusedLocationProviderClient.requestLocationUpdates(...)`/`LocationCallback` cần đối tác `removeLocationUpdates(callback)`; nếu chỉ cần một fix, cân nhắc `getCurrentLocation(...)`. Khi user bấm **Dừng ghi hành trình**, coordinator cần:

1. Chuyển session sang `Stopping` và invalidating token.
2. Ngừng native location updates/cancel request nếu API hỗ trợ.
3. Không nhận điểm mới vào local history từ callback phiên cũ.
4. Đóng/commit phiên theo policy, chỉ giữ dữ liệu cần và còn TTL.
5. Không tự start lại chỉ vì Activity `onResume()` khi user đã tắt ý định.

Không có permission hoặc location service bị tắt cần UX nhập địa điểm tay, **không tự tìm cách suy ra GPS bằng các quyền khác** ngoài mong đợi user.

## 9. Android: Location callback gắn với purpose và session owner

### 9.1. Pseudocode Kotlin xử lý một điểm

~~~kotlin
import android.location.Location
import java.time.Instant

data class TrackSession(
    val id: String,
    val accountId: String,
    val generation: Long,
    val purpose: String,
    val isRecording: Boolean
)

data class PreparedPoint(
    val sessionId: String,
    val accountId: String,
    val recordedAt: Instant,
    val expiresAt: Instant,
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float
)

fun preparePoint(
    location: Location,
    session: TrackSession,
    currentAccountId: String,
    currentGeneration: Long
): PreparedPoint? {
    if (!session.isRecording) return null
    if (session.accountId != currentAccountId) return null
    if (session.generation != currentGeneration) return null
    if (session.purpose != "survey_route_processing") return null
    if (!location.hasAccuracy()) return null
    if (location.accuracy < 0f) return null

    val recorded = Instant.ofEpochMilli(location.time)
    val expires = recorded.plusSeconds(24 * 60 * 60L)

    return PreparedPoint(
        sessionId = session.id,
        accountId = session.accountId,
        recordedAt = recorded,
        expiresAt = expires,
        latitude = location.latitude,
        longitude = location.longitude,
        accuracyMeters = location.accuracy
    )
}
~~~

**Đây là code minh họa domain mapping, không phải production collector.** Những điều còn thiếu gồm:

- Đánh giá age/freshness, accuracy upper bound, `isMock` và source reliability theo threat model (mock không mặc định là gian lận).
- So sánh timestamp với server clock/verified session bounds; `Location.time` là wall-clock do thiết bị cung cấp, có thể sai.
- Permission/foreground/background restrictions và user consent/purpose policy.
- Sampling/distance filters, quyền account trên server, lưu encrypted repository và error handling.
- Generation/session data được đọc **nhất quán trên một serialized dispatcher/transaction**, không truyền currentAccountId từ state cũ rồi chờ lâu.

Không được lưu raw `PreparedPoint` vào log. Điểm quan trọng là **không có tự động persist**: caller phải kiểm tra policy và gửi vào repository phù hợp. Nếu ứng dụng chỉ muốn định tâm bản đồ, không gọi `preparePoint` để đưa vào history.

### 9.2. Dùng thời gian của fix đúng ngữ nghĩa

Android `Location.elapsedRealtimeNanos` hữu ích để xét age trong cùng boot/time base; `Location.time` dùng timestamp wall-clock nhưng có khả năng skew. Không đơn giản lấy `System.currentTimeMillis()` tại lúc callback và viết rằng người dùng đã ở vị trí đó **vào thời điểm callback**, vì có thể là cached fix nhiều phút trước. Có thể dùng thời gian server nhận như mốc audit bổ sung nhưng không dùng nó tự gia hạn raw point retention.

### 9.3. Chặn callback đến muộn

~~~text
t0  Account A bắt đầu survey session generation 17.
t1  A dừng session/logout; coordinator invalidates gen 17.
t2  Account B login.
t3  LocationCallback của gen 17 trả point.
t4  Handler kiểm tra owner/session generation.
    → Không persist, không phát lại UI, không gán point vào B.
~~~

OS cấp quyền cho **ứng dụng**, không cấp quyền business trên server cho account B. Một callback có tọa độ hợp lệ về mặt SDK vẫn có thể **không hợp lệ về mặt ý định và owner**.

## 10. Android: Room lưu raw points kèm TTL và owner

### 10.1. Schema mẫu

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query

@Entity(
    tableName = "raw_track_points",
    indices = [
        Index(value = ["ownerId", "expiresAtEpochMs"])
    ]
)
data class RawTrackPointEntity(
    @PrimaryKey val id: String,
    val ownerId: String,
    val sessionId: String,
    val recordedAtEpochMs: Long,
    val expiresAtEpochMs: Long,
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float,
    val policyId: String
)

@Dao
interface RawTrackPointDao {
    @Insert
    suspend fun insert(point: RawTrackPointEntity)

    @Query(
        "SELECT * FROM raw_track_points " +
        "WHERE ownerId = :ownerId " +
        "AND expiresAtEpochMs > :nowEpochMs " +
        "ORDER BY recordedAtEpochMs DESC LIMIT :limit"
    )
    suspend fun visibleHistory(
        ownerId: String,
        nowEpochMs: Long,
        limit: Int
    ): List<RawTrackPointEntity>

    @Query(
        "DELETE FROM raw_track_points " +
        "WHERE expiresAtEpochMs <= :nowEpochMs"
    )
    suspend fun purgeExpired(nowEpochMs: Long): Int
}
~~~

**Điểm học chính:** màn hình chỉ query `expiresAt > now`; cleanup job dùng điều kiện **`<=`**, tránh off-by-one tại đúng mốc hết hạn. `ownerId` ràng buộc truy vấn account, `limit` cần được giới hạn hợp lý ở tầng gọi để tránh tải hàng trăm nghìn rows vào RAM.

### 10.2. Room không tự mã hóa dữ liệu

Room là lớp ánh xạ SQLite, **không phải cơ chế mã hóa toàn bộ DB mặc định**. Android app-private storage, sandbox và encryption-at-rest cấp thiết bị giúp giảm rủi ro, nhưng không thay **threat model**, khóa mã hóa riêng nếu dữ liệu nhạy cảm cao và kiểm soát backup. Nếu cần encrypted SQLite, chọn thư viện đã được đánh giá, lưu khóa bằng phương pháp bảo vệ thích hợp (Android Keystore/khóa quấn), xây migration/rotation và thử phục hồi.

### 10.3. SQL DELETE không chứng minh byte đã biến mất khỏi mọi bản sao

Sau `DELETE FROM raw_track_points`, dữ liệu có thể còn trong **SQLite WAL, free pages, snapshots, OS backup, cache hoặc export**, tùy config và vòng đời. Trách nhiệm ứng dụng là:

- Không cho truy vấn/khôi phục logic dữ liệu hết hạn.
- Cấu hình lưu trữ/mã hóa/backup policy theo rủi ro.
- Có quy trình purging/checkpoint/vacuum phù hợp vận hành và OS; không mặc định `VACUUM` xóa mọi forensic trace trên flash storage.
- Xóa/invalidate key khi phù hợp và đánh giá khả năng phục hồi.
- Không khẳng định “đã xóa sạch mọi bản sao vật lý ngay tức thì” nếu chưa có bằng chứng.

### 10.4. Tệp và map overlay cache ngoài Room

Raw points có thể đã được dựng thành polyline, cached GeoJSON hoặc bitmap map snapshot. Dù Room query đã lọc TTL, UI vẫn có thể hiển thị **polyline cache stale**. Những cache đó phải dùng `account + session/version/policy`, có expiry và invalidation khi delete. Thumbnail/screenshot có thể chứa đường đi, cũng cần chính sách riêng.

## 11. Android: WorkManager dọn dữ liệu, nhưng truy cập phải bị chặn ngay

`WorkManager` phù hợp để lên lịch **tác vụ bảo trì có thể trì hoãn** như xóa records hết TTL và dọn staging. Nó không bảo đảm chạy đúng mốc `expiresAt`, vì scheduler chịu network/battery/Doze/quotas. Do đó TTL enforcement **phải nằm trong query/API**, không trông cậy duy nhất vào worker.

### 11.1. Worker mẫu

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.time.Clock

class LocationRetentionWorker(
    context: Context,
    params: WorkerParameters,
    private val dao: RawTrackPointDao,
    private val clock: Clock
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        return try {
            dao.purgeExpired(clock.millis())
            // Sau DB purge: dọn đúng cache/file/outbox scope nếu có.
            Result.success()
        } catch (error: Exception) {
            // Phân loại retryable/terminal + metrics không chứa GPS.
            Result.retry()
        }
    }
}
~~~

Code **minh họa dependency injection**, không thể tạo worker bằng constructor tùy ý nếu chưa cấu hình `WorkerFactory`/Hilt integration. Trong production, lỗi vĩnh viễn không nên `Result.retry()` mãi; cần retry budget/backoff, batching, metrics và audit. Một periodic work chỉ là **cleanup hỗ trợ**, không thay chặn đọc tại thời điểm hết TTL.

### 11.2. Tránh retry upload dữ liệu đã hết hạn

Nếu outbox chứa điểm `RAW_TRACK_POINT` 25 giờ tuổi với TTL 24 giờ, **sync worker phải bỏ** theo policy, không upload chỉ vì mạng vừa trở lại. Nếu server nhận vì race, server cũng phải kiểm tra `recordedAt, expiresAt, version và deletion generation`. WorkManager chỉ bảo đảm xếp lịch/thử lại theo contract, **không tự biết policy privacy**.

### 11.3. Database migrations và reinstall

Migration thêm cột `expiresAt` phải xác định TTL cho **dữ liệu cũ**, tránh để `NULL` đồng nghĩa “giữ mãi”. Khi reinstall hoặc restore backup, OS có thể khôi phục app data tùy backup configuration. Lúc app init, chạy reconciliation/expiry filtering **trước khi UI mở lịch sử**, không đợi worker vài giờ sau.

## 12. iOS/iPadOS: Core Location và chính sách không giữ lịch sử mặc định

Trên iOS, Core Location cung cấp location updates với mức authorization và accuracy. Đây là cơ chế **thu thập**, không phải bộ quản trị retention của dữ liệu do app đã lưu.

### 12.1. Authorization scope và độ chính xác là hai chiều độc lập

| Khía cạnh | Trạng thái/API | Tác động đến bài toán lưu lịch sử |
|---|---|---|
| Thời gian truy cập | `notDetermined`, `authorizedWhenInUse`, `authorizedAlways`, `denied`, `restricted`. | Chỉ bắt đầu lấy dữ liệu khi scope hợp lệ; không suy Always từ When In Use. |
| Độ chính xác | `accuracyAuthorization`: `.fullAccuracy` hoặc `.reducedAccuracy`. | Khi user chỉ cho reduced, không lưu/hiển thị như tọa độ precise. |
| Yêu cầu vị trí | `requestLocation()` cho một fix; `startUpdatingLocation()` cho stream. | Một fix không tự tạo history; stream cần explicit session và stop. |
| Tùy chọn độ chính xác | `desiredAccuracy`, `distanceFilter`, `NSLocationDefaultAccuracyReduced` khi phù hợp. | Chọn mức thấp nhất đạt user goal, giảm thu thập/pin. |
| Quyền truy cập | `NSLocationWhenInUseUsageDescription`, `NSLocationAlwaysAndWhenInUseUsageDescription` theo nhu cầu. | Purpose string nói lý do xin quyền, không thay retention notice. |

`requestTemporaryFullAccuracyAuthorization(withPurposeKey:)` chỉ nên dùng khi một tính năng thật cần precise và có purpose key/Info.plist đúng. **Không** dùng nó để âm thầm nâng accuracy rồi lưu lịch sử dài hạn. Core Location có các API/behavior mới theo phiên bản; bài minh họa những nguyên tắc và APIs thông dụng, **không hứa một cơ chế xin quyền cố định cho mọi iOS deployment target**.

### 12.2. Không tự bật Always/background vì muốn có dữ liệu đẹp hơn

Một màn **gắn vị trí báo cáo** thường chỉ cần When In Use và một fix, hoặc cho user nhập điểm tay. Theo dõi trong nền có thể chỉ hợp lệ với use case liên tục được user chủ động bật, có background mode/OS behavior và privacy disclosure phù hợp. **Ngay cả khi Always được cấp, retention vẫn phải được giới hạn theo purpose**; Always không cho phép giữ dữ liệu vô thời hạn.

### 12.3. Trường hợp reduced accuracy

Nếu user chỉ cấp approximate/reduced:

- Dùng vùng gần đúng nếu đủ cho hiển thị/thống kê.
- Không đặt độ chính xác ngầm là 5 m hoặc hiển thị “GPS verified” nếu không có bằng chứng.
- Nếu một báo cáo cần vị trí chính xác vì lý do nghiệp vụ, cho user **chọn thủ công điểm bản đồ** hoặc giải thích giới hạn, không vòng lặp xin full accuracy.
- Không cố kết hợp các điểm coarse để suy lại vị trí chính xác ngoài mục đích đã giải thích.

## 13. iOS: kiểm tra session trước khi chấp nhận một CLLocation

### 13.1. Mẫu Swift chuyển dữ liệu tối thiểu

~~~swift
import CoreLocation
import Foundation

struct LocationSession {
    let id: String
    let ownerId: String
    let generation: Int
    let purpose: String
    let recordingEnabled: Bool
}

struct RawTrackPoint: Codable {
    let id: UUID
    let ownerId: String
    let sessionId: String
    let latitude: Double
    let longitude: Double
    let recordedAt: Date
    let expiresAt: Date
    let accuracyMeters: Double
}

func prepareLocation(
    _ location: CLLocation,
    session: LocationSession,
    currentAccountId: String,
    currentGeneration: Int,
    receivedAt: Date
) -> RawTrackPoint? {
    guard session.recordingEnabled,
          session.purpose == "survey_route_processing",
          session.ownerId == currentAccountId,
          session.generation == currentGeneration
    else {
        return nil
    }

    guard location.horizontalAccuracy >= 0 else {
        return nil
    }

    // Ngưỡng 120 giây chỉ là ví dụ chính sách:
    // tránh gắn fix quá cũ hoặc bất thường trong tương lai.
    guard abs(receivedAt.timeIntervalSince(
        location.timestamp
    )) <= 120 else {
        return nil
    }

    return RawTrackPoint(
        id: UUID(),
        ownerId: session.ownerId,
        sessionId: session.id,
        latitude: location.coordinate.latitude,
        longitude: location.coordinate.longitude,
        recordedAt: location.timestamp,
        expiresAt: location.timestamp.addingTimeInterval(86400),
        accuracyMeters: location.horizontalAccuracy
    )
}
~~~

Đây là **mẫu privacy-aware mapping**, chưa phải location manager hay hệ thống bảo vệ đầy đủ. Ngưỡng 120 giây và TTL 24 giờ thuộc policy mẫu, không phải yêu cầu Apple. Trong production cần:

- Kiểm tra authorization/accuracy capability và sử dụng owner state trên một actor/serial executor.
- Không lưu khi user không bật chức năng khảo sát, dù `CLLocationManagerDelegate` vẫn gửi callback.
- Kiểm tra `horizontalAccuracy` theo ngưỡng thật; giới hạn lat/lon hợp lệ nếu parser nhận dữ liệu ngoài OS.
- Đối chiếu client clock với server, session bounds, consent và data class/version.
- Không tự động lưu `RawTrackPoint` vào analytics/log; gửi sang repository bảo vệ nếu đủ điều kiện.

### 13.2. SwiftUI `onDisappear` không giải quyết mọi trường hợp

Core Location manager/delegate có thể sống lâu hơn SwiftUI View. Nếu user bấm **Dừng khảo sát**, coordinator phải dừng stream (`stopUpdatingLocation()` khi dùng continuous mode), invalidating generation và loại callback queued. Một callback có tọa độ vừa được thu **không được persist** sau khi user đã tắt recording. Nếu app thực sự hỗ trợ tracking nền, lifecycle owner phải là **explicit workflow session**, không phải view render.

### 13.3. Đọc một fix không nên trở thành lịch sử

`requestLocation()` trả một location fix qua delegate, có thể dùng để hiện vị trí hiện tại. Nếu user chỉ đang định tâm bản đồ, giữ trong `@State`/coordinator ngắn hạn rồi bỏ; không gọi `locationHistoryRepository.insert(...)` theo mọi callback. Cần phân biệt **request bị hủy** và callback đến muộn: `stopUpdatingLocation()` chủ yếu dừng stream, không có lời hứa thu hồi mọi one-shot callback đã queued, nên phải có owner/generation check.

## 14. iOS: SwiftData/SQLite, TTL filtering và dọn dữ liệu

### 14.1. SwiftData model minh họa

~~~swift
import Foundation
import SwiftData

@Model
final class RawHistoryRecord {
    @Attribute(.unique) var id: UUID
    var ownerId: String
    var sessionId: String
    var latitude: Double
    var longitude: Double
    var recordedAt: Date
    var expiresAt: Date
    var policyId: String

    init(
        id: UUID = UUID(),
        ownerId: String,
        sessionId: String,
        latitude: Double,
        longitude: Double,
        recordedAt: Date,
        ttl: TimeInterval = 86400
    ) {
        self.id = id
        self.ownerId = ownerId
        self.sessionId = sessionId
        self.latitude = latitude
        self.longitude = longitude
        self.recordedAt = recordedAt
        self.expiresAt = recordedAt.addingTimeInterval(ttl)
        self.policyId = "raw-track-v1"
    }
}
~~~

Đây là model minh họa trên deployment target hỗ trợ SwiftData; nếu dùng Core Data/SQLite thuần, áp dụng cùng concept với schema tương ứng. **SwiftData/Core Data không tự bảo đảm mã hóa tùy mục đích, TTL cleanup hoặc account-level authorization**. Khi dùng sync tự động, cần thiết kế deletion/tombstone theo store/backend behavior, không xem `modelContext.delete` là xóa ở mọi thiết bị.

### 14.2. Lọc trước khi hiển thị

~~~swift
import SwiftData
import Foundation

func activeHistory(
    context: ModelContext,
    ownerId: String,
    now: Date
) throws -> [RawHistoryRecord] {
    let descriptor = FetchDescriptor<RawHistoryRecord>(
        predicate: #Predicate<RawHistoryRecord> {
            $0.ownerId == ownerId && $0.expiresAt > now
        },
        sortBy: [
            SortDescriptor(\.recordedAt, order: .reverse)
        ]
    )
    return try context.fetch(descriptor)
}
~~~

Lọc `expiresAt > now` giúp dữ liệu hết hạn không đi vào UI dù background cleanup chưa chạy. Với dataset lớn, thêm fetch limit/pagination/index và định nghĩa cách lấy authoritative clock. Việc caller truyền `ownerId` **không phải backend auth**, cần bảo vệ session/account ở tầng gọi và server.

### 14.3. Xóa theo policy

~~~swift
import SwiftData
import Foundation

func purgeExpiredHistory(
    context: ModelContext,
    now: Date
) throws {
    let descriptor = FetchDescriptor<RawHistoryRecord>(
        predicate: #Predicate<RawHistoryRecord> {
            $0.expiresAt <= now
        }
    )
    let expired = try context.fetch(descriptor)
    expired.forEach { context.delete($0) }
    try context.save()
}
~~~

Đây là ví dụ phù hợp cho **dataset nhỏ**, không phải job tối ưu hàng triệu điểm; với nhiều records cần batch delete, giới hạn bộ nhớ, xử lý concurrency và background execution theo SDK/OS. **Xóa model khỏi local store không tự xóa cache/bản backup/cloud**, và không phải bằng chứng secure erasure trên flash. Dùng authoritative service để enforce account/rights và retention xuyên thiết bị.

### 14.4. Background cleanup trên iOS

Có thể dùng `BGTaskScheduler`/`BGProcessingTaskRequest` cho bảo trì khi OS cho phép, nhưng scheduler **không hứa chạy đúng giây hết hạn**. Do đó app cần lọc ngay trong truy vấn/UI, purge khi có cơ hội hợp lệ và backend chịu trách nhiệm cho bản sao server. Đừng chạy timer vô hạn trong SwiftUI View rồi hứa vị trí được xóa kể cả khi app bị suspend.

## 15. Bảo vệ file và khóa trên Android/iOS

### 15.1. Lưu app-private không đồng nghĩa kiểm soát hoàn toàn

| Nền tảng | Lớp bảo vệ có sẵn | Phần app vẫn phải thiết kế |
|---|---|---|
| Android | App sandbox, file-based encryption trên thiết bị hỗ trợ, Android Keystore, OS backup controls. | DB encryption nếu threat model yêu cầu, key lifecycle, backup policy, account isolation, logs, access control. |
| iOS/iPadOS | App sandbox, Data Protection/file protection classes, Keychain, backup controls. | File protection lựa chọn phù hợp, encryption/key management bổ sung nếu cần, account/logout/restore, dữ liệu trong app groups/extension. |
| Server | TLS, disk/database encryption, secret manager, IAM, backup/replica policies. | Row-level authorization, purpose controls, TTL, erasure workflow, third-party retention và audit. |

Không nên đặt một khóa mã hóa cố định trong source code. Android Keystore và iOS Keychain có thể hỗ trợ bảo vệ bí mật/khóa, nhưng **mã hóa không tự thực hiện xóa theo thời hạn**. Crypto-erasure (xóa khóa để khiến bản mã không đọc được) chỉ đáng tin khi **không còn bản sao khóa nào có thể giải mã** và dữ liệu/metadata ngoài phạm vi được xem xét.

### 15.2. Android backup và dữ liệu lịch sử

Xem xét Android Auto Backup, device-to-device transfer và các quy tắc `dataExtractionRules`/backup include/exclude tương ứng OS/target. Một local history chỉ được giữ 24 giờ **không nên tự động chui vào bản sao lưu có thể phục hồi nhiều tháng** mà thiếu policy. Nếu app cần backup một phần hồ sơ nghiệp vụ, tách raw location history khỏi business report data.

### 15.3. iOS file protection và backup

`NSFileProtectionComplete` hoặc lớp file protection phù hợp có thể hạn chế đọc file khi khóa máy, nhưng các lớp khác nhau có tradeoff đối với background operations. Khi chọn `URLResourceKey.isExcludedFromBackupKey` cho dữ liệu có thể tái tạo, xác minh chính sách backup của app. Không nhầm backup exclusion với **việc xóa dữ liệu đã có trong các bản backup cũ**.

### 15.4. Khi người dùng đăng xuất

- Dừng location sessions thuộc account cũ và invalidating callback generation.
- Bỏ credentials/khóa phiên theo policy, không cho account mới đọc local history cũ.
- Xóa hoặc khóa dữ liệu local theo product retention/account switching policy; nếu offline sync còn pending, cần điều phối không để resurrect.
- Không xóa nhầm local-only hồ sơ user cần giữ mà chưa đồng bộ, nếu logout policy/UX chưa cho phép.
- Không dùng “OS location permission vẫn được cấp” để cấp quyền đọc dữ liệu A cho B.

### 15.5. Logs và analytics là một bộ phận storage

Ngay cả khi database được mã hóa, một dòng log như `GET /nearby?lat=...&lon=...` có thể xuất hiện ở gateway, CDN, proxy, crash SDK, request tracing hoặc debug console. Hãy **redact trước khi gửi** và thiết kế endpoint tránh chứa raw tọa độ trong URL khi có thể; payload JSON qua HTTPS cũng cần server log policies. Không bật log network bodies cho endpoint chứa vị trí trong production.

## 16. Backend schema, truy vấn và TTL enforcement

### 16.1. Schema PostgreSQL minh họa

~~~sql
-- Giả định ứng dụng có backend và authorization riêng.
CREATE TABLE raw_track_points (
    id UUID PRIMARY KEY,
    owner_id UUID NOT NULL,
    survey_id UUID NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    policy_id TEXT NOT NULL
);

CREATE INDEX raw_track_owner_expiry
    ON raw_track_points(owner_id, expires_at);
~~~

Schema thiếu nhiều thứ production cần: owner/session foreign keys, unique constraints, valid lat/lon/accuracy bounds, indexes theo truy vấn, encrypted storage/row-level security, policy/consent versions, partitioning và audit. Nó chỉ nhấn mạnh **mỗi row có owner và mốc expiry tường minh**. Không xây bản ghi raw location không có identity/expiry rồi hứa “sẽ dọn sau”.

### 16.2. Lọc scope và TTL ở API

~~~sql
-- server xác thực principal và áp quyền trước.
SELECT id, latitude, longitude, recorded_at
FROM raw_track_points
WHERE owner_id = :authenticated_owner_id
  AND expires_at > NOW()
ORDER BY recorded_at DESC
LIMIT 200;
~~~

**Không tin `owner_id` do client tự gửi**. Server dùng identity đã xác thực và authorization của business workflow. Kể cả DB có row-level security, API vẫn cần kiểm soát permissions, service account scopes, rate limits và các truy vấn thống kê có thể gây lộ hành trình.

### 16.3. Dọn định kỳ với giới hạn tải

~~~sql
-- Giản lược: batch ID đã chọn để tránh khóa quá lớn.
WITH expired AS (
    SELECT id
    FROM raw_track_points
    WHERE expires_at <= NOW()
    ORDER BY expires_at
    LIMIT 1000
)
DELETE FROM raw_track_points
WHERE id IN (SELECT id FROM expired);
~~~

Production dùng scheduler, monitoring, transaction retry, partition expiry hoặc phương pháp batching thích hợp theo database. Điều kiện `expires_at <= now` phải thống nhất với các đường query. Nếu bảng dùng partition theo ngày, drop partition chỉ hợp lệ khi **toàn bộ partition đã hết hạn theo policy/exception**.

### 16.4. Xóa trong database không đủ nếu đã export

Một raw point có thể đã chảy vào:

- Stream processing queue hoặc ETL.
- Object storage files, parquet exports, cached query results.
- Geospatial index/search engine.
- Data warehouse và dashboard snapshots.
- Replicas, backups hoặc disaster recovery snapshots.
- Log ingestion/traces của external processors.

Hệ thống phải có **inventory/data lineage** và deletion flow tới mọi store phù hợp. Với nơi không thể xóa ngay từng row (backup bất biến, legal hold), cần giới hạn truy cập/retention/cửa sổ phục hồi và **re-apply deletion khi restore**, đồng thời nêu rõ giới hạn với người dùng theo chính sách.

### 16.5. Quy tắc không ghi nhận dữ liệu đã hết hạn

Khi server nhận batch offline, tính hợp lệ dựa trên **purpose, recordedAt, session, policy, owner và authoritative time**. Nếu point đã hết TTL, từ chối hoặc xử lý thoáng qua theo policy; không lưu dài hạn với lý do mới nhận. Dùng idempotency IDs để tránh retries tạo bản ghi trùng và kéo dài mốc expiry.

## 17. Privacy API contract: từ consent đến delete

### 17.1. Đề xuất các thao tác

| API logic (ví dụ) | Mục đích | Bảo vệ phải có |
|---|---|---|
| `GET /privacy/location-policy` | Cho user xem dữ liệu nào được giữ, TTL, mục đích. | Không tự lộ policy của workspace khác. |
| `POST /survey-sessions` | User chủ động tạo session recording hợp lệ. | Auth, feature allowlist, policy version. |
| `POST /survey-sessions/{id}/points` | Gửi points trong session/owner hợp lệ. | Authorization, timestamp bounds, rate limit, dedupe, expiry. |
| `GET /me/location-history` | Lấy **chỉ dữ liệu user có quyền và còn hạn**. | Server-side filtering, pagination, no raw logs. |
| `GET /me/location-history/export` | Xuất dữ liệu phù hợp yêu cầu được xác thực. | Xác minh user, phạm vi xuất, file expiry, không để URL công khai. |
| `POST /me/location-history/deletion-requests` | Bắt đầu yêu cầu xóa một scope dữ liệu. | Idempotent request, scope validation, confirmation/reconciliation. |
| `GET /me/location-history/deletion-requests/{id}` | Xem trạng thái yêu cầu xóa. | Không báo hoàn tất khi mới enqueue. |

Các endpoint là **thiết kế minh họa**, không phải tiêu chuẩn REST bắt buộc. Nếu pháp luật/quy định áp dụng có yêu cầu khác về access/export/erasure/retention, điều chỉnh tương ứng.

### 17.2. Consent, OS permission, server authorization và retention là bốn lớp

~~~text
OS Permission:
  app được phép yêu cầu location theo scope.

User intent / permission to record:
  user đã bật tính năng ghi lịch sử cụ thể.

Backend authorization:
  account/team nào được lưu, đọc, sửa, export và delete.

Retention policy:
  dữ liệu nào được giữ trong bao lâu và xóa ở đâu.
~~~

Không được gộp cả bốn thành một Boolean `hasLocationPermission`. Thu hồi quyền OS có thể chặn **thu thêm dữ liệu**, nhưng **không tự xóa mọi điểm đã lưu**. Xóa lịch sử là một hành động dữ liệu riêng, có thể có yêu cầu pháp lý/backup processing.

### 17.3. Yêu cầu xóa nên có một state machine

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating: Xác minh user và scope
    Validating --> Rejected: Không đủ quyền hoặc scope không hợp lệ
    Validating --> BlockingReads: Chặn hiển thị/sync ngay
    BlockingReads --> LocalCleanup: Dọn local cache/outbox
    LocalCleanup --> ServerPurge: DB, search, derived stores
    ServerPurge --> DownstreamCleanup: Export/processors/backup strategy
    DownstreamCleanup --> Verified: Reconcile và kiểm tra
    Verified --> Completed: Trả kết quả đúng phạm vi
    ServerPurge --> RetryPending: Lỗi tạm thời
    RetryPending --> ServerPurge: Retry có giới hạn và giám sát
~~~

**Completed** chỉ khi những bước được cam kết trong hợp đồng/xử lý dữ liệu hoàn tất theo SLA và exceptions đã được ghi rõ. Nếu backup còn lưu theo policy, không tuyên bố “không còn byte nào ở bất kỳ đâu”; phải giải thích backup retention và bảo đảm bản restore **không phục hồi lịch sử đã bị xóa**.

### 17.4. Tối thiểu dữ liệu audit

Để chứng minh một request đã được xử lý, audit có thể lưu **request ID, loại dữ liệu, thời gian, outcome, policy version, actor role** và số bản ghi xóa dạng tổng hợp. Không tự giữ một bản sao đầy đủ những tọa độ vừa xóa trong audit. Một deletion audit cũng có TTL và quyền truy cập riêng.

## 18. Thiết bị offline: không để đồng bộ hồi sinh lịch sử đã xóa

Đây là lỗi quan trọng của ứng dụng mobile offline-first: server đã xóa điểm vị trí nhưng một điện thoại không có mạng vẫn giữ bản cũ trong outbox. Khi mạng trở lại, client gửi lại batch và backend **INSERT** mà không xem deletion state, khiến dữ liệu bị xóa **xuất hiện trở lại**.

### 18.1. Timeline lỗi

~~~text
Ngày 1: Máy A tạo RAW_TRACK_POINT P-17, offline.
Ngày 2: User yêu cầu xóa toàn bộ raw history trên máy B.
         Backend đánh dấu account deletion generation = 8,
         ẩn dữ liệu và thực hiện purge.
Ngày 3: Máy A online, outbox vẫn chứa P-17.
         Nếu server chỉ kiểm tra "point ID chưa tồn tại"
         → INSERT P-17 lại. ĐÂY LÀ BUG PRIVACY.
~~~

Giải pháp phải ở **server và client**. Chỉ gửi notification cho máy A “xin tự xóa” là không đủ, vì A có thể offline rất lâu hoặc đã bị sửa phần mềm.

### 18.2. Tombstone, generation và watermark

Một mô hình:

~~~text
AccountLocationState:
  ownerId = A
  deletionGeneration = 8
  deleteThroughTime = 2026-04-05T10:00:00Z
  policyVersion = raw-track-v1

IncomingPoint:
  ownerId = A
  recordedAt = 2026-04-01T09:00:00Z
  clientObservedGeneration = 7

Decision:
  REJECT old-generation point
  DO NOT resurrect after deletion
~~~

Backend phải bảo vệ `deletionGeneration` như **state có thẩm quyền**, không lấy generation client tự khai làm bằng chứng đủ điều kiện. Khi client reconnect, phải nhận authoritative deletion state và chỉ được gửi những records/session **còn quyền, còn TTL và sau deletion boundary** theo policy.

### 18.3. Vì sao tombstone cũng cần lifecycle?

Không thể cứ lưu chi tiết xóa mãi trong một bảng không hạn định. Nhưng cũng không thể xóa tombstone sau 24 giờ nếu có thiết bị offline 90 ngày, vì old client có thể sync trở lại. Cần chọn một chiến lược:

- Giữ **compact per-account deletion generation/watermark** cho tới khi old-client replay không còn khả năng được chấp nhận.
- Có **minimum supported client version / reauthentication / full resync**: client quá cũ bắt buộc lấy state mới, không được gửi raw outbox mù quáng.
- Dùng **server-side idempotency/version validation**; không cho stale events tạo lại historical state.
- Dọn tombstone sau khi đã thỏa các bảo đảm replay tương ứng và retention policy của deletion metadata.

**Không có một TTL tombstone 7 ngày chung** bảo đảm đúng khi các thiết bị có thể offline vô thời hạn. Không lưu full lat/lon trong deletion marker.

### 18.4. User xóa khi thiết bị không có mạng

Nếu người dùng bấm **Xóa lịch sử** trên thiết bị đang offline:

1. Có thể xóa/ẩn local data ngay và ghi **deletion intent bền vững** (không chứa tọa độ) vào outbox.
2. Tắt recording/đóng session nếu yêu cầu xóa bao gồm ngừng thu mới.
3. Đưa UI trạng thái **“Đã xóa trên thiết bị này; đang chờ đồng bộ yêu cầu xóa trên máy chủ”**, không báo xong toàn bộ.
4. Khi online, gửi delete request trước hoặc đồng bộ theo protocol có precedence **delete-wins**.
5. Server xác minh scope/quyền, áp deletion generation, chặn reads và purge. Các thiết bị khác nhận thay đổi hoặc phải full resync.
6. Nếu backend từ chối/xử lý chậm, UI hiển thị trạng thái thật và có đường retry/support.

Outbox lưu yêu cầu delete cần được bảo vệ và **không bị một cleanup job xóa nhầm trước khi server xác nhận**. Người dùng tắt app có thể khiến dispatch trì hoãn; không hứa server đã xóa khi chưa có acknowledgement.

### 18.5. Delete thắng update cùng thời điểm

~~~mermaid
sequenceDiagram
    participant A as Thiết bị A (offline)
    participant B as Thiết bị B
    participant S as Backend
    B->>S: DELETE history account A scope
    S->>S: Invalidate generation, block reads
    S-->>B: Accepted + deletionRequestId
    S->>S: Purge stores & downstream
    A->>S: Sync điểm cũ (generation thấp)
    S-->>A: Rejected stale; authoritative generation
    A->>A: Xóa local outbox/records đã bị loại
    S-->>B: Completed theo scope/SLA
~~~

Thiết bị A/B ở đây là **thiết bị thử**, không phải tài khoản A/B ở ví dụ khác; owner account đều là A. Khi nhiều tài khoản cùng dùng một thiết bị, database/keys/outbox cần phân vùng đủ để không đồng bộ nhầm.

## 19. Race giữa stop recording, delete, upload và background cleanup

### 19.1. Các tình huống cần bảo vệ

| Race | Dạng lỗi | Điểm chặn |
|---|---|---|
| User bấm Dừng, GPS callback đến muộn. | Lưu thêm điểm sau khi dừng. | Session generation validation ngay trước DB commit. |
| User xóa lịch sử, upload batch đã chạy. | Batch đến server và tái tạo dữ liệu. | Server deletion watermark + request ordering. |
| TTL worker xóa, UI đang render cached polyline. | Map vẫn hiện route cũ. | Observe catalog invalidation, clear overlay cache. |
| Account A logout, B login, callback A hoàn tất. | Gán dữ liệu A vào B. | Immutable operation owner và session ID. |
| Server purge và new track session khởi tạo cùng lúc. | Xóa nhầm điểm phiên mới hoặc giữ lại điểm cũ. | Transaction scope/policy cutoff + monotonically increasing version. |
| Backup restore sau delete. | Bản ghi đã xóa tái xuất hiện. | Reapply deletion watermark/expiry before serving. |
| Client clock lùi. | Old point được coi còn hạn. | Server authority, timestamp sanity/expiry cap. |
| Offline outbox retried nhiều lần. | Duplicate points và sai expiry. | Idempotency key + recordedAt/version immutability. |

### 19.2. Transaction guard phía server

Một phép kiểm tra lúc request vào **trước khi insert** là cần nhưng chưa đủ nếu deletion generation có thể thay đổi giữa check và write. Backend phải bảo đảm việc kiểm tra **và insert** có tính nhất quán/serialization phù hợp (transaction isolation, conditional write, owner state locking hoặc architectural sequencing).

~~~text
BEGIN TRANSACTION
  read authoritative account deletion state
  validate session/owner/recordedAt/expiry/generation
  ensure no delete-wins barrier is crossed
  insert point idempotently only if still allowed
COMMIT
~~~

Đây là **pseudocode transaction**. Không cho client cập nhật `expiresAt` mỗi lần retry hay sửa `recordedAt` để vượt TTL. Khi server dùng queue bất đồng bộ, worker ingest cũng phải kiểm tra deletion state ở thời điểm thực thi, không chỉ tại API enqueue.

### 19.3. Retention job phải theo class, không xóa tràn lan

Khi raw tracks hết TTL, worker chỉ xóa `RAW_TRACK_POINT`. Một `REPORT_PIN` được user gắn vào báo cáo có thể thuộc retention policy khác. Ngược lại, user yêu cầu **xóa toàn bộ dữ liệu vị trí cá nhân** có thể cần kiểm tra cả báo cáo, tệp ảnh và derived stores tùy quyền và quy định áp dụng. Đừng dùng một SQL DELETE không kiểm soát để giải quyết hai mục đích mâu thuẫn.

### 19.4. Deletion khác cancellation

Stop recording = **ngừng thu điểm mới**. Pause sync = **tạm dừng truyền**. Delete history = **không được giữ/phục vụ dữ liệu trong scope yêu cầu**. Logout = **đổi trạng thái xác thực/owner**. Chúng có thể đi cùng nhau nhưng là **bốn hành động riêng**, cần làm rõ trong UI và API.

## 20. Sao lưu, phục hồi và các bản sao gián tiếp

### 20.1. Những nơi thường bị bỏ quên

~~~text
Primary database
  ├── Read replicas
  ├── Point-in-time recovery logs / WAL
  ├── Daily/weekly backups
  ├── Search/geospatial indexes
  ├── ETL/data warehouse extracts
  ├── Admin exports
  ├── Application and CDN caches
  ├── Offline device outboxes
  ├── Diagnostic/error logs
  └── Third-party processors
~~~

Một hệ thống có thể không xóa tức thì từng raw record trong backup bất biến. Khi đó phải:

- Có chính sách **retention và access restriction** cho backup, phù hợp nghĩa vụ hợp đồng/pháp lý.
- Không phục hồi dữ liệu đã bị xóa vào môi trường production như dữ liệu còn hiệu lực.
- Sau restore, **reapply deletion generations và TTL** trước khi mở dịch vụ cho người dùng.
- Không dùng backup để quay lại trạng thái truy cập cũ của một user đã xóa tài khoản.
- Ghi rõ những giới hạn và thời gian xử lý trong privacy notice nếu bắt buộc.

### 20.2. Không hứa những điều hạ tầng không bảo đảm

“Đã xóa khỏi màn hình”, “Đã xóa khỏi database chính”, “Đã hoàn tất tất cả các hệ thống theo phạm vi/SLA” là ba mức khác nhau. Câu **“đã xóa sạch mọi byte không thể phục hồi”** có thể không chứng minh được nếu còn backup, SSD wear-leveling, log pipelines hoặc bên thứ ba.

### 20.3. Data processors và hợp đồng

Nếu gửi location đến dịch vụ maps/geocoding, analytics, crash reporting hoặc data processing, cần biết:

- Nhà cung cấp có nhận raw tọa độ hoặc địa chỉ không?
- Dữ liệu được dùng cho mục đích nào, có bị giữ để cải thiện dịch vụ không?
- Thời gian giữ và điều khoản xóa/đáp ứng data subject requests?
- Log, cache, billing, rate-limit metadata có chứa location không?
- Dữ liệu xử lý ở khu vực/pháp nhân nào và có transfer nghĩa vụ riêng không?

Một thư viện SDK có thể tự phát network requests; chỉ review code first-party là chưa đủ. Cần kiểm tra privacy/permission manifests và hành vi của **SDKs đã tích hợp**.

### 20.4. Export, share và screenshot

Người dùng có thể xuất GeoJSON/GPX/CSV hoặc share ảnh bản đồ. File xuất có thể nằm trong Downloads/Files hoặc được gửi qua app khác **ngoài khả năng xóa trung tâm**. App nên cảnh báo rõ phạm vi chia sẻ, chọn chỉ xuất trường cần thiết, đặt thời hạn file tạm, dọn cached export theo policy; không hứa xóa các bản người dùng/đối tác đã tự lưu bên ngoài.

## 21. Map SDK, tile services và reverse geocoding có thể nhận vị trí

### 21.1. Ngay cả khi không lưu lịch sử trong DB

Màn bản đồ có thể:

- Gửi **viewport/bounding box** để tải map tiles.
- Gửi location để truy vấn nearby places.
- Gửi origin/destination cho directions/route optimization.
- Gửi tọa độ cho reverse geocoding (đổi điểm thành địa chỉ).
- Gửi telemetry map usage hoặc search terms qua SDK.

Điều đó có nghĩa “chúng tôi không lưu location history trong Room” **chưa đủ** chứng minh ứng dụng không chia sẻ dữ liệu vị trí. Phải xem map provider contract và cấu hình SDK, cache/log của cả app lẫn provider.

### 21.2. Giảm dữ liệu gửi đi

| Use case | Lựa chọn giảm lộ dữ liệu |
|---|---|
| Hiển thị base map. | Chỉ truy vấn tiles cần thiết; hạn chế telemetry không cần. |
| Tìm địa điểm gần vị trí hiện tại. | Coarse/vùng user chọn nếu đủ, không gửi nguyên history. |
| Reverse geocode một báo cáo. | Chỉ gửi **điểm user xác nhận** một lần, không gửi mọi raw GPS fix. |
| Tính tuyến đường tới cơ sở. | Gửi origin/destination theo contract, không upload track người dùng chưa cho phép. |
| Hiển thị route history. | Render từ local authorized data còn hạn; clear map overlays khi expire/delete. |
| Thống kê khu vực phục vụ. | Tổng hợp đủ thô, dùng điều kiện nhóm và privacy risk review. |

### 21.3. Map tile cache cũng có metadata thời gian và vùng

Offline map tile packages có thể chứa **phạm vi bản đồ** người dùng quan tâm. Dù không phải GPS chính xác, tile cache/route previews có thể tiết lộ khu vực. Phân vùng theo account nếu private overlays, tuân **license/terms của map provider** về offline caching và retention; không lấy cache expiration của tiles làm TTL của GPS raw points.

### 21.4. Tránh lưu lat/lon trong URL/log

Một request kiểu `GET /geocode?lat=...&lon=...` thường dễ bị capture bởi proxies/access logs. Khi provider hỗ trợ, cân nhắc API contract giảm việc location nằm trong URL (ví dụ body của HTTPS request) và cấu hình redaction trên mọi lớp. **Không** suy rằng dùng POST thay GET tự làm dữ liệu riêng tư: request body cũng có thể bị log bởi middleware.

### 21.5. Hiển thị đúng dữ liệu đã giảm độ chính xác

Khi user chỉ cấp approximate, bản đồ có thể hiển thị một **vùng** hoặc thông báo “vị trí gần đúng”, không ghim ở tọa độ chi tiết như thiết bị đã xác nhận. Đừng gửi precise track tới map provider rồi chỉ làm mờ UI, vì **bên thứ ba vẫn nhận raw data**. Data minimization phải xảy ra **trước lúc truyền**.

## 22. EXIF, ảnh bản đồ và các dữ liệu phụ làm lộ vị trí

Một báo cáo hiện trường có thể đính ảnh camera. Ảnh JPEG/HEIF có thể chứa **EXIF GPS** hoặc vị trí được ghi bằng metadata khác, tùy camera/picker/process pipeline. Dù raw location DB hết hạn, ảnh còn giữ GPS có thể tiết lộ vị trí tương tự.

### 22.1. Tách metadata theo purpose

| Loại dữ liệu | Quy tắc gợi ý |
|---|---|
| Ảnh cần thể hiện nội dung thiết bị, không cần nơi chụp. | Loại GPS metadata khi export/upload nếu phù hợp product contract. |
| Ảnh làm bằng chứng vị trí có user xác nhận. | Giữ metadata **đúng phạm vi** trong report record có retention và access control riêng. |
| Thumbnail công khai/được chia sẻ. | Không tự đính full EXIF, không lộ nội dung sensitive. |
| Screenshot tuyến đường. | Coi như dữ liệu vị trí có thể nhận dạng; áp policy share/export/retention. |
| Crash attachment/image debug. | Tránh raw screenshots hoặc redact khu vực nhạy cảm. |

Không giả định một thao tác convert ảnh luôn giữ hoặc luôn bỏ metadata; kiểm tra API encoder và file đầu ra. Tương tự, ảnh có chữ tên địa điểm hoặc biển báo vẫn có thể tiết lộ vị trí **ngay cả khi đã xóa EXIF**.

### 22.2. Khi người dùng xóa lịch sử

Phải phân biệt **history points** với **business evidence**. Nếu user yêu cầu xóa lịch sử di chuyển, có thể cần xóa overlays và tệp GPX xuất từ history. Nếu user xóa location gắn vào report, có thể cần cập nhật các ảnh/bản đồ snapshot liên quan nếu đó là dữ liệu cùng scope và policy. Không tự giả định xóa GPS metadata từ tất cả ảnh thuộc báo cáo hợp đồng mà không đánh giá quyền/xử lý.

## 23. Bảo vệ thông tin trước những truy vấn suy diễn

### 23.1. Coarse/aggregate không tự động vô danh

Ví dụ một báo cáo nói: “Có một nhân viên đi qua vùng X vào 02:00 ngày Y.” Nếu cả vùng chỉ có một người trong ca đêm, dữ liệu đã làm thô vẫn có thể xác định cá nhân. Tương tự, geohash hoặc rounding 3 chữ số thập phân vẫn có thể đặc trưng một căn nhà ở một khu vực thưa dân.

### 23.2. Các biện pháp giảm rủi ro

- **Spatial coarsening**: chỉ chia khu vực lớn vừa đủ cho business.
- **Temporal coarsening**: dùng ngày/ca làm việc thay timestamp tới giây nếu không cần.
- **Minimum group size/aggregation threshold**: không công bố nhóm quá ít người.
- **Query access control**: ngăn truy vấn lặp để trừ/chênh lệch nhằm nhận ra một cá nhân.
- **Purpose restriction**: chỉ cho phép những phép phân tích đã công bố.
- **Differential privacy hoặc noise** nếu thực sự cần và có chuyên môn đánh giá utility/privacy budget; không đơn giản cộng noise bất kỳ rồi tuyên bố ẩn danh.
- **Retention**: bản aggregate cũng có TTL và lineage, không mặc định “derived nên giữ mãi”.

### 23.3. Tránh rò quyền qua bản đồ công việc

Một người dùng có thể được phép xem **tổng số điểm khảo sát** của team nhưng không được xem **vị trí thời gian thực/đường đi** của từng đồng nghiệp. Backend nên trả aggregate phù hợp scope, không gửi toàn bộ tracks về thiết bị rồi để UI chỉ giấu markers, vì network payload vẫn chứa dữ liệu nhạy cảm.

### 23.4. Biến cố nhạy cảm và sự suy diễn

Kết hợp tọa độ với giờ nghỉ, nhà riêng, địa điểm y tế, địa điểm tôn giáo hoặc nơi thường xuyên ghé thăm có thể phát sinh suy đoán về đời sống cá nhân. Bài không thực hiện suy diễn như vậy; bài dùng các ví dụ **trừu tượng** để nhắc rằng location-history risk cần privacy review ngay từ thiết kế, không chỉ ở khâu bảo mật database.

## 24. UX minh bạch: thu thập, xem lại, tắt và xóa

### 24.1. Màn privacy settings có những thông tin gì?

Một giao diện tốt có thể cho user biết:

- Chức năng nào đang dùng vị trí hiện tại; có đang **ghi lịch sử** hay không.
- Phạm vi: precise/coarse, while-in-use/background, người dùng có thể điều chỉnh nơi nào.
- Loại history lưu, mốc TTL và ví dụ cách tính; dữ liệu nào thuộc báo cáo.
- Có đồng bộ lên máy chủ/thiết bị khác hay không, có map provider thứ ba không.
- Nơi xem, export, xóa một phiên hoặc toàn bộ lịch sử.
- Trạng thái yêu cầu xóa: **chỉ local**, **đang chờ online**, **đang xử lý server**, **đã hoàn tất theo scope/SLA**.
- Các ngoại lệ/backup retention nếu có.

### 24.2. Không nhập nhằng các hành động

| Nút/điều khiển | Phải làm gì? | Không được ngầm hứa |
|---|---|---|
| **Dừng ghi hành trình** | Stop location session và chặn điểm mới. | Đã xóa mọi lịch sử cũ. |
| **Không cho phép vị trí** | Mở Settings theo user action hoặc yêu cầu quyền tương ứng. | Đã xóa lịch sử đã lưu ở server. |
| **Xóa phiên này** | Xóa history trong session được chọn xuyên các stores phù hợp. | Đã xóa mọi report pins không thuộc scope. |
| **Xóa toàn bộ lịch sử** | Khởi tạo deletion flow với scope/owner xác định. | Xóa dữ liệu ở thiết bị offline khác tức thì. |
| **Xóa tài khoản** | Theo account deletion protocol và quy định áp dụng, có thể nhiều loại dữ liệu. | Mọi bản sao thuộc các bên thứ ba đã biến mất trước khi có ACK. |
| **Xuất dữ liệu** | Tạo file có truy cập kiểm soát, thời hạn và nội dung minh bạch. | Các bản đã chia sẻ ngoài app sẽ bị thu hồi tự động. |

### 24.3. Mẫu microcopy

> **Ghi lịch sử khảo sát**: Khi bạn bật, ứng dụng lưu các điểm vị trí trong phiên khảo sát để tính đường đi. Theo chính sách của ví dụ này, điểm GPS thô được giữ tối đa 24 giờ từ lúc ghi; dữ liệu tổng hợp có thời hạn riêng. Bạn có thể dừng ghi bất cứ lúc nào và yêu cầu xóa lịch sử.

> **Yêu cầu xóa đang xử lý**: Điểm lịch sử trên thiết bị này đã được ẩn/xóa. Chúng tôi đang đồng bộ yêu cầu với máy chủ; trạng thái hoàn tất sẽ được cập nhật khi các hệ thống trong phạm vi xử lý đã xác nhận.

Đây là **văn bản ví dụ**, không phải nội dung tuyên bố pháp lý dùng nguyên văn. Nếu backend chưa thực hiện các bảo đảm đó, không đưa chúng lên UI như một lời hứa. Không dùng thông điệp gây áp lực “bật lịch sử để có trải nghiệm tốt nhất” nếu tính năng vẫn có thể chạy mà không cần tracking.

### 24.4. Fallback khi user từ chối

Người dùng từ chối location permission vẫn có thể:

- Chọn điểm trên bản đồ bằng tay.
- Nhập khu vực/địa chỉ.
- Xem báo cáo đã lưu mà họ được quyền truy cập.
- Đọc dữ liệu tổng hợp không cần GPS hiện thời.
- Xuất/xóa lịch sử cũ theo quyền mà **không cần bật lại permission**.

Thao tác **xóa lịch sử** không nên bị chặn bởi yêu cầu “hãy bật location services”, vì việc xóa dữ liệu đã lưu không cần truy cập GPS hiện tại.

### 24.5. Accessibility và nhiều ngôn ngữ

Nhãn nên nói rõ “Đang ghi lịch sử vị trí” thay vì chỉ một chấm đỏ, hỗ trợ TalkBack/VoiceOver, font lớn và nút stop/delete dễ tìm. Khi hiển thị thời hạn, dùng cả mô tả dễ hiểu (“hết hạn sau 24 giờ”) và một mốc thời gian theo timezone user nếu cần, tránh thể hiện chỉ bằng màu trên timeline.

## 25. Giám sát retention mà không thu thêm lịch sử vị trí

### 25.1. Những metrics hữu ích

| Chỉ số | Mục tiêu | Cần tránh |
|---|---|---|
| `expired_visible_rows` | Bằng 0 trong các API/queries chính; báo lỗi nếu khác 0. | Gửi raw tọa độ trong metric label. |
| `purge_lag_seconds` | Đo khoảng từ `expiresAt` đến lúc bản sao được xóa theo SLA. | Log row payload để chứng minh dọn. |
| `retention_cleanup_failure_rate` | Theo dõi lỗi DB/cache/object store. | Retry vô hạn mà không có cảnh báo. |
| `stale_sync_rejection_count` | Phát hiện old clients cố gửi dữ liệu đã xóa/hết TTL. | Log device identifiers/account IDs tùy tiện. |
| `deletion_request_pending_age` | Theo dõi yêu cầu xóa còn đang xử lý. | Nói Completed khi mới enqueue. |
| `backup_restore_reapply_failures` | Bắt lỗi hồi sinh dữ liệu sau restore. | Tự lấy bản backup chứa GPS đưa vào monitoring. |
| `raw_history_storage_bytes` | Quan sát dung lượng theo class/account bucket. | Gửi danh sách file names/routes đầy đủ. |
| `third_party_deletion_ack_latency` | Đánh giá processor đã xác nhận. | Giả định gửi request là đã xóa. |

Đặt **ngưỡng vận hành** theo quy trình thực: ví dụ purging không hoàn tất trong một khoảng đã cam kết thì alert, có người phụ trách và incident process. Một KPI thấp không tự chứng minh tuân thủ luật; cần quy trình, bằng chứng và kiểm thử.

### 25.2. Event log được giảm thông tin

~~~text
event_type,data_class,result,platform,policy_version
retention_purge,RAW_TRACK_POINT,success,android,raw-track-v1
sync_rejected,RAW_TRACK_POINT,expired,ios,raw-track-v1
deletion_request,LOCATION_HISTORY,pending,server,deletion-v2
map_cache_invalidation,ROUTE_OVERLAY,success,android,overlay-v1
~~~

Các dòng **giả lập**, không phải log đo thật. Nếu cần correlation giữa các bước, sử dụng opaque request ID có TTL/role restrictions; không tự gắn raw location, home/work inference, full IP/session identity hay URL chứa lat/lon vào event.

### 25.3. Lưu audit cũng phải có policy

Audit retention có thể khác raw history nhưng vẫn cần lý do, TTL, access control và data minimization. Không giữ raw tọa độ trong audit chỉ để chứng minh đã xóa raw tọa độ. Nếu tổ chức có nghĩa vụ điều tra/legal hold, phạm vi giữ dữ liệu phải được kiểm soát và không tùy tiện khóa toàn bộ lịch sử vĩnh viễn.

### 25.4. Điều tra sự cố privacy

Khi phát hiện một bản ghi hết TTL vẫn hiển thị hoặc dữ liệu bị hồi sinh sau xóa:

1. Ngừng đường phát dữ liệu ra ngoài và chặn reads/sync theo policy nếu khả thi.
2. Xác định **data classes, accounts, versions và stores** bị ảnh hưởng, không copy raw location vào chat/ticket phổ thông.
3. Áp fix query/retention protocol và dọn/reconcile mọi bản sao trong scope.
4. Đánh giá notification/response nghĩa vụ theo pháp luật/hợp đồng đang áp dụng, không mặc định mọi sự cố có cùng thủ tục.
5. Bổ sung regression tests có clock/offline replay/backup restore.

## 26. Chính sách nền tảng và luật: ranh giới cần kiểm tra

### 26.1. Google Play/Android

Google Play xem device location là dữ liệu nhạy cảm; quyền foreground/background cần phù hợp mục đích sản phẩm, tối thiểu hóa và disclosure. Background location đặc biệt bị giới hạn cho core functionality và có yêu cầu khai báo/review tùy trường hợp. Không xin location chỉ cho quảng cáo/analytics hoặc tiếp tục đọc location sau khi tính năng không cần. <https://support.google.com/googleplay/android-developer/answer/9799150>

Trong kiểm thử Android, chú ý **OS version + target SDK** vì approximate location, one-time grant, background permission dialogs và foreground service restrictions thay đổi theo nền tảng. Tính năng chỉ định tâm bản đồ **không** cần quyền background.

### 26.2. Apple/iOS

Apple yêu cầu lý do sử dụng location rõ ràng khi xin authorization; Core Location khuyến nghị chỉ bật khi user thực sự cần, dừng khi hoàn tất và bảo vệ dữ liệu đã lưu/truyền. App Review Guidelines yêu cầu privacy policy mô tả dữ liệu thu thập, mục đích, chia sẻ và retention/deletion policies, cùng cách thu hồi đồng ý/yêu cầu xóa theo trường hợp áp dụng. <https://developer.apple.com/app-store/review/guidelines/>

Info.plist purpose strings, `NSLocationDefaultAccuracyReduced`, When In Use/Always, background modes và các API hiện đại cần được xác minh với deployment target. **Mô tả permission không thay privacy policy hay deletion UX**.

### 26.3. Quy định bảo vệ dữ liệu theo jurisdiction

Tùy nơi triển khai, dữ liệu vị trí có thể chịu các nguyên tắc hoặc quyền về:

- Mục đích và cơ sở xử lý hợp lệ.
- Minh bạch/giới hạn lưu trữ, bảo mật và trách nhiệm của bên xử lý.
- Quyền truy cập, chỉnh sửa, xuất, xóa hoặc phản đối trong phạm vi luật áp dụng.
- Xử lý dữ liệu nhân viên, trẻ em, thông tin y tế/địa điểm nhạy cảm.
- Chuyển dữ liệu quốc tế, lưu hồ sơ, xử lý sự cố và legal hold.

**Không có quy định chung rằng mọi location history phải bị xóa sau đúng 24 giờ, 7 ngày hoặc 30 ngày.** Các con số này chỉ là chính sách giả định để người học luyện thiết kế và tính toán. Trước phát hành phải đối chiếu luật hiện hành theo khu vực, hợp đồng và chính sách app store; phần này không thay tư vấn pháp lý chuyên môn.

### 26.4. Chính sách không được che bởi nút “đồng ý”

Một checkbox “Tôi đồng ý” không tự biến việc thu thập/giữ vô hạn thành hợp lệ. UX nên **giải thích cụ thể** dữ liệu và mục đích; người dùng có đường tắt và xóa tương ứng, và app không thu thập quá mức chỉ vì đã xin một lần.

## 27. Ma trận kiểm thử bảo vệ lịch sử vị trí

### 27.1. Thu thập đúng mục đích và permission

| Mã | Điều kiện thử | Kết quả bắt buộc |
|---|---|---|
| **T01** | User chỉ mở bản đồ định tâm, không bật ghi lịch sử. | Có current fix nếu permission hợp lệ nhưng **không chèn row RAW_TRACK_POINT**. |
| **T02** | Android chỉ cấp coarse/approximate. | Không ép fine, hiển thị gần đúng; retention không đổi chỉ vì accuracy thấp. |
| **T03** | iOS `reducedAccuracy`, user chỉ muốn khu vực. | Không đòi full accuracy hoặc Always tự động. |
| **T04** | User từ chối permission. | Cho chọn điểm/địa chỉ tay; vẫn có thể xóa lịch sử cũ. |
| **T05** | User bấm Stop khảo sát, location callback đến muộn. | Callback bị loại, không tạo row mới. |
| **T06** | Account A logout, B login trước GPS callback. | Không ghi point của A vào B, không hiển thị lịch sử A. |
| **T07** | App background trong use case chỉ foreground. | Stop updates đúng API/owner, không ghi lịch sử lén. |
| **T08** | Cached fix có timestamp quá cũ. | Không tự ghi là người dùng ở đó lúc callback hiện tại. |

### 27.2. TTL và truy vấn

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T09** | `now < expiresAt` đúng một giây. | Bản ghi có thể hiển thị nếu owner/policy hợp lệ. |
| **T10** | `now == expiresAt`. | Bản ghi **hết hạn**, query/UI không trả. |
| **T11** | `now > expiresAt`, cleanup worker chưa chạy. | API vẫn không trả dữ liệu hết TTL. |
| **T12** | Timezone đổi khi user đi công tác. | TTL theo UTC instant không đổi. |
| **T13** | Dữ liệu có `recordedAt` trước offline hai ngày nhưng mới `receivedAt` hôm nay. | Không reset TTL theo receivedAt; reject/expire theo policy và kiểm tra clock skew. |
| **T14** | Client clock chạy nhanh/chậm bất thường. | Server kiểm tra bounds; không cho gia hạn dữ liệu bằng timestamp giả. |
| **T15** | Policy giảm TTL 30 ngày xuống 7 ngày. | Có migration/reconciliation được review; không để legacy records tồn tại mãi. |
| **T16** | Raw points hết TTL nhưng user-confirmed report pin còn policy khác. | Chỉ xóa đúng data class; không làm hỏng report pin hợp lệ. |
| **T17** | `NULL expiresAt` do migration cũ. | Không tự coi là giữ vô thời hạn; có chiến lược migrate/quarantine. |

### 27.3. Xóa và offline synchronization

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T18** | User yêu cầu xóa khi online. | Reads bị chặn ngay, deletion workflow tới server/derivatives và trạng thái ACK đúng. |
| **T19** | User yêu cầu xóa khi offline. | Local hide/delete + deletion intent bền, UI nói server pending. |
| **T20** | Máy A offline giữ point cũ, server đã xóa history trên B. | Server **từ chối stale replay**, không hồi sinh data. |
| **T21** | Delete và upload cùng chạy, data check trước transaction. | Conditional insert/transaction bảo vệ delete-wins. |
| **T22** | Hai lần gửi cùng deletion request id. | Idempotent; không tạo vòng đời xóa mâu thuẫn. |
| **T23** | App bị kill sau local hide, trước khi delete request sync. | Yêu cầu xóa còn bền trong outbox; không hiện data lại sau cold start. |
| **T24** | Backup được restore có points đã xóa/hết TTL. | Reapply deletion state/expiry trước phục vụ reads. |
| **T25** | Đã xóa DB nhưng còn map polyline cache. | Cache invalidated, không vẽ route cũ. |
| **T26** | Có point ở cloud/search/warehouse/third-party processor. | Workflow theo dõi từng store/processor và không báo completed sớm. |

### 27.4. Storage, security và privacy

| Mã | Điều kiện | Kết quả |
|---|---|---|
| **T27** | User account B thử gọi history API với owner A. | Server từ chối/không trả dữ liệu A dù request tự khai owner A. |
| **T28** | Mobile logs/network traces bật ở production. | Không ghi raw tọa độ, reverse geocode URL, route path hoặc token. |
| **T29** | Ảnh upload có EXIF GPS. | Policy EXIF được áp dụng và kiểm tra file đầu ra; không lộ metadata ngoài scope. |
| **T30** | Map SDK request route/nearby. | Chỉ truyền phạm vi cần thiết, third-party retention/disclosure đã review. |
| **T31** | Storage hết dung lượng khi ghi location outbox. | Không báo point đã lưu/sync; có failure state, cleanup an toàn. |
| **T32** | SQLite WAL/backup còn data sau row DELETE. | Không tự tuyên bố secure physical erasure; backup/process strategy rõ. |
| **T33** | Có export GPX/CSV chứa lịch sử. | Export private, expiry/cleanup, cảnh báo share ngoài app. |
| **T34** | Aggregate chỉ còn 1 user trong một cell. | Không công bố như “ẩn danh”; áp ngưỡng nhóm/privacy rule. |
| **T35** | Worker purge bị OS trì hoãn 24 giờ. | Queries vẫn lọc TTL; metrics cảnh báo purge lag, không phát raw history. |

### 27.5. Test tầng nào?

| Tầng | Có thể kiểm tra tốt | Chưa tự chứng minh |
|---|---|---|
| Pure unit | Policy clock/TTL, state machine, generation, privacy mapping. | OS permission/thực tế hardware. |
| Local DB integration | Room/SwiftData filter, migration, delete, WAL/cache reconciliation. | Đã xóa mọi backup/processor. |
| Backend integration | Authorization, conditional insert, deletion generation, idempotency. | Thiết bị offline dài hạn đã kết nối lại. |
| Multi-device E2E | Offline queue, account switching, delayed upload, restore. | Mọi dữ liệu third-party đã được dọn theo hợp đồng. |
| Security/privacy review | SDK data flows, logging, key/backup, reidentification risk. | Một kết quả test UI là đủ tuân thủ luật. |

### 27.6. Không tạo test bằng cách theo dõi người thật

Tạo tọa độ **giả lập**, timestamps cố định và mock APIs cho unit/integration tests. Không cần quay tuyến đường thật của nhân viên hoặc đăng vị trí cá nhân lên production để chứng minh TTL. Với device tests cần OS behavior, chỉ thu dữ liệu thử tối thiểu, xóa sau test và bảo vệ test accounts; không log raw coordinates.

## 28. Bài thực hành: TTL, lịch sử và yêu cầu xóa trên hai thiết bị

### 28.1. Dữ kiện chung

Ứng dụng demo có **tài khoản A**, **tài khoản B**, và hai thiết bị thử `D1`, `D2`. Tất cả timestamps dưới đây là **UTC**, không dùng timezone thiết bị để tính TTL.

**Mốc đánh giá chung của các ca tính thời hạn:** 2026-04-08T10:00:00Z.

| Data class | Retention basis | TTL giả định |
|---|---|---|
| `RAW_TRACK_POINT` | Thời điểm ghi point `recordedAt`. | **24 giờ**. |
| `SESSION_SUMMARY` | Thời điểm phiên kết thúc `sessionEndedAt`. | **7 × 24 giờ**. |
| `COARSE_AGGREGATE` | Kết thúc kỳ tổng hợp `periodEndedAt`. | **30 × 24 giờ**. |
| `REPORT_PIN` | Chính sách vòng đời báo cáo riêng. | Không áp ba TTL trên. |

Quy ước **`expired ⇔ now >= expiresAt`**. Backend cần chống client clock giả/độ lệch bằng policy riêng. Mỗi ca **C1–C15 là độc lập**, không cộng điểm, tài khoản, quyền và kết quả từ ca trước.

### 28.2. Các ca cần phân tích

| Ca | Dữ kiện riêng | Người học cần trả lời |
|---|---|---|
| **C1** | RAW point P1, `recordedAt = 2026-04-07T09:00:00Z`. | Hết hạn chưa tại mốc đánh giá? Tại thời điểm nào? |
| **C2** | RAW point P2, `recordedAt = 2026-04-07T11:00:00Z`. | Còn hạn không? Còn bao lâu? |
| **C3** | RAW point P3, `recordedAt = 2026-04-07T10:00:00Z`. | Tại đúng deadline có được hiển thị không? |
| **C4** | SESSION_SUMMARY S1, `sessionEndedAt = 2026-04-01T09:00:00Z`. | Hết hạn chưa? |
| **C5** | SESSION_SUMMARY S2, `sessionEndedAt = 2026-04-01T11:00:00Z`. | Còn hạn và bao nhiêu thời gian? |
| **C6** | COARSE_AGGREGATE G1, `periodEndedAt = 2026-03-09T09:00:00Z`. | Còn hạn không? |
| **C7** | COARSE_AGGREGATE G2, `periodEndedAt = 2026-03-10T10:00:00Z`. | Còn hạn bao nhiêu thời gian? |
| **C8** | Point P8 `recordedAt = 2026-04-06T09:00:00Z`, D1 offline; server nhận vào mốc đánh giá. | Có lưu RAW point thêm 24 giờ kể từ receivedAt không? |
| **C9** | D1 offline giữ outbox RAW point của A, D2 online đã xóa history A; server deletion generation tăng từ 3 lên 4. | D1 reconnect, được insert point cũ không? |
| **C10** | D1 offline, user A nhấn “Xóa lịch sử”, chưa có kết nối server. | UI được báo “đã xóa toàn bộ” chưa? Outbox giữ gì? |
| **C11** | B login trên D1 khi callback GPS của session account A về trễ. | Có được lưu point dưới B hoặc report B không? |
| **C12** | App backup từ ngày cũ được restore, chứa RAW points hết TTL và lịch sử đã bị xóa. | Khi nào filter/reconcile? |
| **C13** | User chỉ cho approximate location trên Android/iOS và muốn ghim **khu vực**. | Có cần xin precise/background không? Có thể tránh tạo RAW history không? |
| **C14** | Báo cáo có `REPORT_PIN` đã user xác nhận, trong khi RAW points của cùng ngày hết TTL. | Có xóa ghim theo TTL raw không? |
| **C15** | Thống kê theo vùng/ngày chỉ có **một** user, chứa dữ liệu vị trí đã làm thô. | Có thể công bố là vô danh chỉ vì dùng coarse aggregate không? |

### 28.3. Nhiệm vụ cần nộp

1. Điền bảng **C1–C7** gồm `expiresAt`, expired true/false và cách xử lý UI.
2. Với C8, so sánh `recordedAt` và `receivedAt`; mô tả logic server xử lý old offline point.
3. Với C9–C12, vẽ sơ đồ **delete-wins/owner guard/restore** bảo đảm không hồi sinh history.
4. Với C13–C15, giải thích **minimization, policy separation và privacy risk**.
5. Đề xuất schema/pseudocode với `ownerId, dataClass, policyId, recordedAt, expiresAt, deletionGeneration`; tách API đọc và API xóa.
6. Lập ít nhất **6 tests độc lập**, có đúng-deadline, offline replay, account switch, backup restore và cache overlay.
7. Viết hai microcopy: một cho **đang ghi lịch sử**, một cho **xóa local nhưng server pending**.
8. Nêu ba chỉ số giám sát retention **không dùng GPS/route trong logs**.

### 28.4. Giới hạn dữ kiện

Đây là **bài tập thiết kế và tính toán**, không phải dữ liệu vị trí thật. Không suy ra `REPORT_PIN` phải giữ 7 ngày hoặc vĩnh viễn: chính sách báo cáo **không được cung cấp số ngày**, nên đáp án chỉ xác nhận nó độc lập với raw TTL và cần policy riêng. Không kết luận yêu cầu xóa đã hoàn tất trên server nếu C10 vẫn offline.

## 29. Hướng giải và bảng đối chiếu bài thực hành

### 29.1. Kết quả C1–C7

| Ca | Công thức/mốc hết hạn UTC | Trạng thái tại `2026-04-08T10:00:00Z` | Giải thích |
|---|---|---|---|
| **C1 / P1** | 2026-04-07 09:00 + 24h = **2026-04-08 09:00**. | **Expired**. | Đã quá hạn **1 giờ**. |
| **C2 / P2** | 2026-04-07 11:00 + 24h = **2026-04-08 11:00**. | **Valid**. | Còn **1 giờ**; point đã tồn tại 23h. |
| **C3 / P3** | 2026-04-07 10:00 + 24h = **2026-04-08 10:00**. | **Expired**. | Chính xác bằng deadline: `now >= expiresAt`. |
| **C4 / S1** | 2026-04-01 09:00 + 7d = **2026-04-08 09:00**. | **Expired**. | Đã quá hạn **1 giờ**. |
| **C5 / S2** | 2026-04-01 11:00 + 7d = **2026-04-08 11:00**. | **Valid**. | Còn **1 giờ**. |
| **C6 / G1** | 2026-03-09 09:00 + 30d = **2026-04-08 09:00**. | **Expired**. | Đã quá hạn **1 giờ**. |
| **C7 / G2** | 2026-03-10 10:00 + 30d = **2026-04-09 10:00**. | **Valid**. | Còn **24 giờ**. |

Tất cả thời gian trong bảng là **UTC**; phép tính dùng duration 24h/7 × 24h/30 × 24h, không dùng “hết ngày trong timezone”. UI/API phải loại các bản ghi **Expired ngay khi query**, bất kể job purge đã chạy chưa.

### 29.2. C8: offline upload đến muộn

P8 được ghi `2026-04-06T09:00:00Z`. TTL 24 giờ nên `expiresAt = 2026-04-07T09:00:00Z`. Khi server nhận lúc `2026-04-08T10:00:00Z`, point có tuổi:

\[
48\text{ giờ}+1\text{ giờ}=49\text{ giờ}.
\]

P8 **đã hết hạn 25 giờ trước**. Backend **không** được viết `expiresAt = receivedAt + 24h` để giữ thêm ngày. Nên reject/quarantine theo policy và không đưa vào lịch sử đang phục vụ. Nếu cần derived result, phải có cơ sở/mục đích và xử lý thoáng qua được phép, không dùng đó làm lỗ hổng để giữ raw lâu hơn.

### 29.3. C9: stale sync phải bị từ chối

~~~text
Server:
  account = A
  authoritativeDeletionGeneration = 4

D1 offline:
  raw points created under generation = 3

D1 reconnect:
  server validates owner, session, TTL, generation
  generation 3 < 4 → REJECT / require re-sync

D1:
  nhận authoritative deletion state
  clear local stale history/outbox
  không tự tạo lại các points đã xóa
~~~

Không đủ chỉ xóa dữ liệu từ D2 rồi chờ D1 tự xóa: server phải enforce. Một client có thể cũ, mất mạng dài hoặc dữ liệu outbox bị sửa. Độ bền của deletion generation/watermark phải phù hợp bảo đảm anti-replay.

### 29.4. C10: xóa offline và thông điệp đúng

- Local repository ẩn/xóa records trong scope user chọn.
- Persist một deletion intent nhỏ, có request ID/scope/account/session generation, **không chứa raw GPS**.
- Không tiếp tục recording nếu user muốn đồng thời dừng thu.
- UI thông báo **“Đã xóa trên thiết bị này; đang chờ kết nối để hoàn tất yêu cầu trên máy chủ”**.
- Khi online, sync request, backend block reads/purge và trả kết quả; chỉ sau đó mới nói completed theo phạm vi xác nhận.

### 29.5. C11: đổi account

Session của A có owner/generation riêng. Khi B login, invalidating owner A và đóng source; callback cũ không được persist dưới B. OS permission có thể vẫn granted cho ứng dụng, **không** suy ra B có quyền với report/track của A.

### 29.6. C12: restore không hồi sinh

App hoặc backend đọc **authoritative deletion generation, expiry và policy** trước khi hiển thị/sync. Bản ghi đã hết TTL không được phục vụ; bản ghi trước delete watermark bị loại; cache overlays/xuất cũng phải được invalidated. Không đợi background cleanup để chặn UI.

### 29.7. C13–C15: scope và tái nhận dạng

| Ca | Hướng giải |
|---|---|
| **C13** | Chấp nhận approximate/reduced khi chỉ cần khu vực; user có thể chọn điểm bằng tay, không xin Always/background không cần thiết, không tự tạo raw track. |
| **C14** | `REPORT_PIN` có retention riêng; không tự xóa cùng TTL 24h của RAW, cũng không coi pin được phép giữ mãi. Nếu yêu cầu xóa toàn bộ vị trí, cần xác định scope/hợp đồng/quy định. |
| **C15** | Nhóm chỉ có một user **không vô danh** chỉ vì tọa độ được làm thô; cân nhắc không công bố, gộp vùng/kỳ, ngưỡng nhóm và kiểm soát truy vấn. |

### 29.8. Unit test minh họa tính TTL

~~~kotlin
import java.time.Instant

data class RetentionRecord(
    val id: String,
    val expiresAt: Instant
)

fun isVisible(
    record: RetentionRecord,
    now: Instant
): Boolean = now.isBefore(record.expiresAt)

// Inputs cố định của bài, expected assertions:
val now = Instant.parse("2026-04-08T10:00:00Z")

val p1 = RetentionRecord(
    "P1",
    Instant.parse("2026-04-08T09:00:00Z")
)
val p2 = RetentionRecord(
    "P2",
    Instant.parse("2026-04-08T11:00:00Z")
)
val p3 = RetentionRecord(
    "P3",
    Instant.parse("2026-04-08T10:00:00Z")
)

check(!isVisible(p1, now))
check(isVisible(p2, now))
check(!isVisible(p3, now))
~~~

Đây là logic thuần; test thực cần đảm bảo **query filter và API** có cùng boundary semantics, Clock injectable, timezone UTC và không dùng `now` khác nhau bất nhất trong một transaction. Không khẳng định ba assertions trên đã được chạy bằng Android build của dự án.

### 29.9. Sáu tests ưu tiên

**T10** đúng deadline, **T11** cleanup chậm, **T20** stale offline replay, **T21** delete/update race, **T24** backup restore, **T27** account-level authorization. Nên thêm **T25** cache overlay, **T29** EXIF và **T35** purge job bị trì hoãn để phát hiện những bản sao không nằm trong bảng raw points.

## 30. Những sai lầm dễ gặp

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| Bật tracking GPS mặc định khi user mở bản đồ. | Tạo history dù chỉ cần một current fix. | One-shot/foreground, không persist nếu không có ý định. |
| Permission OS granted thì lưu mọi location callback. | Vượt mục đích và retention. | Gắn purpose/session owner và policy trước persist. |
| Xin precise/Always để chỉ đặt một ghim. | Thu quá mức, tăng rủi ro chính sách store. | Coarse/When In Use hoặc chọn tay nếu đủ. |
| Lưu dữ liệu vô thời hạn vì “sau này có thể dùng AI”. | Không có mục đích/TTL rõ. | Chứng minh nhu cầu thật, giảm raw, xác định TTL. |
| Cắt lat/lon còn 3 chữ số rồi tuyên bố vô danh. | Vẫn có thể suy nơi ở/lịch trình. | Risk review tái nhận dạng, coarsening + aggregation controls. |
| Lưu raw 24h nhưng derived history chi tiết 5 năm. | Dữ liệu suy diễn vẫn nhạy cảm. | Inventory/TTL cho mọi derived data. |
| TTL lấy từ `receivedAt` khi offline replay. | Giữ dữ liệu cũ lâu hơn yêu cầu. | Retention basis rõ, server kiểm tra. |
| Tin tuyệt đối timestamp thiết bị. | Client clock skew giả hạn sử dụng. | Server authoritative time và sanity checks. |
| Dùng ngày local/DST để biểu diễn 24h. | Deadline sai trong một số timezone. | UTC instants/durations; lịch địa phương nếu thật yêu cầu. |
| `expiresAt == now` vẫn hiện trên UI. | Sai off-by-one. | `expiresAt > now` cho read, `<= now` cho purge. |
| Chỉ xóa bằng worker chạy mỗi đêm. | Đã hết TTL nhưng vẫn truy cập được. | Filter ở query/API ngay; worker cleanup về sau. |
| Chỉ xóa bảng Room/SwiftData. | WAL, cache, file, server, backup vẫn tồn tại. | Data lineage và toàn bộ deletion workflow. |
| Coi Room/SwiftData mặc định đã mã hóa ứng dụng. | Rủi ro storage/backup bị hiểu sai. | Threat model, OS protection, encryption bổ sung khi cần. |
| Giữ khóa mã hóa trong source code. | Không bảo vệ bí mật thật. | Keystore/Keychain/key management/rotation. |
| Đặt location history trong logs để debug. | Log retention có thể dài hơn DB TTL. | Structured event codes, redact trước khi gửi. |
| Đặt tọa độ trong map/geocoding URL rồi quên access logs. | Proxy/CDN/SDK log vị trí. | Data flow review và redaction mọi lớp. |
| Xóa GPS nhưng để EXIF GPS trong ảnh xuất. | Tọa độ vẫn có thể lộ. | Xét EXIF/export policy và xác minh output. |
| Dùng map tile cache như bộ nhớ lịch sử chính. | Cache không có owner/TTL đúng dữ liệu. | Tách tile TTL khỏi raw point TTL. |
| User logout A nhưng B vẫn xem được history local A. | Rò dữ liệu tài khoản. | Per-account isolation + khóa/dọn đúng policy. |
| Callback GPS cũ ghi vào session B. | Nhầm owner/tài khoản. | Generation/owner guard trước commit. |
| Server xóa nhưng offline outbox upload lại. | Hồi sinh dữ liệu đã xóa. | Deletion watermark/tombstone + server reject. |
| Tombstone chỉ giữ 24h, client có thể offline 90 ngày. | Old data được accept sau khi tombstone mất. | Replay protocol, durable generation, forced resync. |
| Delete API chỉ enqueue rồi trả “đã xóa hoàn toàn”. | Người dùng bị thông báo sai. | State tracking, ACK và phạm vi/SLA minh bạch. |
| Restore backup mà không reapply deletion. | Lịch sử xóa xuất hiện lại. | Restore gate trước khi phục vụ query. |
| Xóa hết mọi report pins cùng raw track TTL. | Mất bản ghi nghiệp vụ cần giữ. | Data classes và purpose-scoped policies. |
| Dùng report-retention làm lý do giữ tất cả GPS raw. | Thu thập quá mức. | Chỉ giữ user-confirmed pin trong report. |
| Cho team reviewer đọc toàn bộ track thô. | Quá quyền, lộ di chuyển cá nhân. | Backend authorization theo mục đích và vai trò. |
| Chia sẻ full route với map provider để chỉ tìm điểm gần. | Gửi quá nhiều dữ liệu bên thứ ba. | Gửi một vùng/điểm cần thiết. |
| Tổng hợp nhóm một người rồi gọi anonymous. | Có thể tái nhận dạng. | Ngưỡng nhóm, truy vấn có kiểm soát, privacy review. |
| Không xem account deletion có thể bị legal hold. | Xóa sai hoặc giữ sai nghĩa vụ. | Review exceptions, scope, notice và audit. |
| Test chỉ nhìn màn không còn marker. | Backend/cache vẫn giữ history. | Multi-layer unit/integration/E2E tests. |

## 31. Checklist thiết kế và phát hành

### 31.1. Mục đích và thu thập

- [ ] Mỗi feature có purpose riêng, có bảng data inventory và lý do từng field.
- [ ] Current location không tự động trở thành raw history.
- [ ] Coarse/approximate/When In Use là mặc định khi đủ nhu cầu.
- [ ] Background tracking chỉ có khi core feature thực sự cần và theo policy OS/store.
- [ ] Dùng one-shot khi chỉ cần một fix; tracking có nút bật/tắt rõ.
- [ ] Có user-intent/session owner guard khi callback đến muộn/logout.
- [ ] Sampling/distance/accuracy được chọn theo nghiệp vụ, tránh giữ mọi fix.
- [ ] Địa điểm user xác nhận trong báo cáo được phân loại khác raw trace.

### 31.2. Retention và thời gian

- [ ] Mỗi class có `retentionBasis, ttlSeconds, policyId, expiresAt`.
- [ ] TTL có owner và nguyên tắc migration khi policy đổi.
- [ ] Dùng UTC instants để tính thời hạn theo giây.
- [ ] Read/API chặn `expiresAt <= now` ngay cả trước cleanup.
- [ ] Không reset TTL theo thời gian nhận batch offline.
- [ ] Client clock skew/session bounds được backend kiểm tra.
- [ ] Derived data, aggregates, caches và logs có policy riêng.
- [ ] Legal holds/exceptions được review và khoanh đúng scope, không giữ vô hạn mặc định.

### 31.3. Android

- [ ] Quyền location coarse/fine/background theo OS/target và use case.
- [ ] User deny có fallback chọn vị trí bằng tay.
- [ ] `LocationCallback` được remove khi session dừng, callbacks cũ không persist.
- [ ] Room query có `ownerId` và `expiresAt > now`, cleanup `<= now`.
- [ ] Migrations không bỏ lại rows `NULL expiresAt` vô hạn.
- [ ] WorkManager cleanup hỗ trợ, không là nguồn đảm bảo đúng-deadline.
- [ ] App-private storage, encrypted-data/Keystore nếu threat model cần.
- [ ] Android backup/dataExtractionRules được review cho raw history.
- [ ] Không log network body chứa tọa độ; kiểm tra map SDK data flows.

### 31.4. iOS/iPadOS

- [ ] Core Location authorization/time scope + accuracy được tách đúng.
- [ ] `requestLocation()` cho một fix, `stopUpdatingLocation()` cho continuous session đúng trường hợp.
- [ ] Reduced accuracy được chấp nhận khi đủ, không xin Always mặc định.
- [ ] SwiftData/Core Data query lọc expiry; local cleanup không nhầm với server erasure.
- [ ] File Protection/Keychain/backup exclusion được chọn theo threat model.
- [ ] `BGTaskScheduler` chỉ là cơ chế hỗ trợ purge, không đảm bảo đến giờ.
- [ ] Scene/session/background handling ngăn tự ghi lịch sử khi user dừng.
- [ ] Có guard trên stale callbacks và account switch.

### 31.5. Backend, offline và xóa

- [ ] Server authorization đọc owner từ authenticated principal, không từ client tùy ý.
- [ ] Ingest kiểm tra session, purpose, recordedAt, expiry, deletion generation và dedupe.
- [ ] Delete-wins được bảo vệ transactionally hoặc bằng sequence/conditional writes.
- [ ] Offline outbox có deletion intent bền, old data không thể replay sau xóa.
- [ ] Tombstone/watermark đủ bền với old devices hoặc bắt buộc full resync.
- [ ] Backup restore reapply TTL + deletion trước khi mở reads.
- [ ] Database, replicas, search, data warehouse, caches, exports và processors được inventory.
- [ ] User thấy trạng thái delete pending/completed đúng phạm vi đã xác minh.
- [ ] Audit không giữ raw tọa độ vừa xóa; bản thân audit có retention.
- [ ] Key management và support/admin access được giới hạn và giám sát.

### 31.6. QA và privacy review

- [ ] Unit tests đúng-thời-điểm `now == expiresAt` và UTC/timezone.
- [ ] Test two-device delete/offline replay, logout/account switch và cold start.
- [ ] Test backup restore, stale overlays, EXIF/export và third-party data paths.
- [ ] Test purge job trì hoãn, DB/queue lỗi và retry bounded.
- [ ] Kiểm tra logs/crash SDK/proxy có tọa độ trong URL/body không.
- [ ] Kiểm tra privacy notice, store disclosure, quyền xóa và legal exceptions theo jurisdiction.
- [ ] Test data giả không chứa vị trí thật không cần thiết.
- [ ] Có người/đội chịu trách nhiệm chính sách retention và theo dõi deletion SLA.

## 32. Câu hỏi tự kiểm tra và đáp án gợi ý

### 32.1. Câu hỏi

**Câu 1.** Vì sao một lịch sử GPS có dấu thời gian thường nhạy cảm hơn một chấm vị trí hiện thời?

**Câu 2.** Có thể suy rằng một tuyến đường không có tên người dùng đã được ẩn danh hoàn toàn không?

**Câu 3.** Khi app chỉ cần định tâm bản đồ, có nên tạo `RAW_TRACK_POINT` trong DB không?

**Câu 4.** OS location permission, user intent ghi lịch sử, backend authorization và retention policy khác nhau thế nào?

**Câu 5.** Vì sao một điểm user chọn trên bản đồ để gắn báo cáo có thể có TTL khác raw GPS trace?

**Câu 6.** Nêu ít nhất năm nơi dữ liệu vị trí có thể còn lưu ngoài bảng lịch sử chính.

**Câu 7.** Khi nào Android nên ưu tiên `ACCESS_COARSE_LOCATION` thay vì `ACCESS_FINE_LOCATION`?

**Câu 8.** iOS `authorizedWhenInUse` có đồng nghĩa được ghi GPS liên tục ở nền và giữ lịch sử vô hạn không?

**Câu 9.** Android/iOS location authorization giảm độ chính xác có thể ảnh hưởng UX gì? App nên làm gì?

**Câu 10.** Một location callback đến sau khi user nhấn Stop khảo sát. Có được persist point không?

**Câu 11.** Vì sao callback của account A không được lưu dưới account B dù OS permission vẫn cấp cho app?

**Câu 12.** Trong bài, `RAW_TRACK_POINT` được giữ 24 giờ từ `recordedAt`. Point được ghi 09:00 hôm qua có còn hiện lúc 09:00 hôm nay không?

**Câu 13.** Tại sao query cần lọc `expiresAt > now` thay vì chỉ chờ WorkManager/BGTask xóa?

**Câu 14.** Một offline point đã 49 giờ tuổi được sync lên server, TTL raw 24 giờ. Có nên giữ tiếp 24 giờ từ `receivedAt` không?

**Câu 15.** Vì sao timestamp từ thiết bị có thể không đáng tin? Server nên có bước kiểm tra nào?

**Câu 16.** TTL 24 giờ có giống “đến hết ngày địa phương” trong mọi timezone không?

**Câu 17.** Khi policy đổi từ 30 ngày xuống 7 ngày, những việc nào cần xử lý ngoài sửa hằng số code?

**Câu 18.** Room hay SwiftData có tự mã hóa mọi dữ liệu vị trí và xóa an toàn khỏi SSD khi gọi `delete` không?

**Câu 19.** SQL `DELETE` xóa một row có đồng nghĩa backup, WAL, analytics, thumbnails đã xóa không?

**Câu 20.** Nếu user chỉ tắt permission location, dữ liệu đã lưu trên server có tự biến mất không?

**Câu 21.** User nhấn “Xóa lịch sử” khi offline. App nên báo trạng thái nào?

**Câu 22.** Vì sao server phải kiểm tra deletion generation/watermark khi nhận một batch từ thiết bị offline cũ?

**Câu 23.** Một tombstone chỉ được giữ 7 ngày trong khi thiết bị có thể offline 90 ngày. Điều gì có thể xảy ra?

**Câu 24.** Nếu delete request và point upload cùng chạy, chỉ kiểm tra generation trước khi queue có đủ không?

**Câu 25.** Sau restore backup cũ, phải làm gì trước khi lịch sử được hiển thị?

**Câu 26.** Vì sao xóa history phải xem cả map overlays, tile caches, EXIF GPS và các file xuất?

**Câu 27.** Map SDK có thể biết điều gì về người dùng ngay cả khi app không persist GPS vào DB?

**Câu 28.** Coarse location/geohash có tự động biến thống kê một người thành dữ liệu vô danh không?

**Câu 29.** Nêu một khác biệt giữa `stop recording`, `delete history` và `delete account`.

**Câu 30.** Đề xuất ba metrics giúp theo dõi privacy retention mà không ghi raw tọa độ.

### 32.2. Gợi ý đáp án

1. Chuỗi GPS + thời gian có thể tái dựng lịch trình, các điểm thường đến và hành vi, tăng khả năng liên kết một người.
2. **Không**. Tuyến đường và thời điểm có thể đủ để tái nhận dạng ngay cả khi user ID được hash hoặc bỏ đi.
3. Không nếu chức năng chỉ cần một current fix. Giữ trong RAM, dừng nguồn khi đủ và bỏ fix sau khi dùng.
4. OS permission cho khả năng truy cập theo scope; user intent xác định có ghi lịch sử hay không; backend auth xác định ai được xử lý/đọc; retention quyết định giữ bao lâu/xóa đâu.
5. Ghim là dữ liệu user xác nhận phục vụ hồ sơ công việc; raw trace là dữ liệu trung gian có mục đích ngắn hơn. Hai class phải có policies riêng.
6. Ví dụ offline outbox, server database, WAL/replica, backup, map overlay cache, EXIF/screenshot, analytics/logs, export, search index và third-party SDK.
7. Khi chỉ cần khu vực/vị trí gần đúng; chọn mức tối thiểu đáp ứng user goal, có fallback chọn điểm thủ công.
8. Không. When In Use, Always, background behaviors, retention và user intent là các điều kiện khác nhau; không suy ra permission lưu vô hạn.
9. Tọa độ có thể gần đúng; app hiển thị vùng/label approximate, chấp nhận khi đủ và không ép nâng full accuracy.
10. Không. Session đã invalidated, callback stale phải bị bỏ dù giá trị tọa độ có vẻ hợp lệ.
11. Quyền location cấp cho ứng dụng, không cấp quyền business cho B; phải kiểm tra account/session generation và owner trước commit.
12. Không. Tại đúng thời điểm expiry, `now >= expiresAt` là expired.
13. Scheduler có thể bị OS trì hoãn; query filter giúp ngừng phục vụ dữ liệu ngay khi hết hạn, cleanup vật lý sau.
14. Không. Không reset retention basis vì upload đến muộn; server validate TTL/timestamp và reject hoặc xử lý theo policy.
15. Đồng hồ người dùng sai hoặc bị thay, cached fix quá cũ, retry trễ; server cần authoritative time, session bounds, skew/age checks.
16. Không. 24 giờ là duration UTC; ngày lịch địa phương có thể có DST và quy tắc khác.
17. Review retroactivity/legal exceptions, migration/recompute expiry, reapply trên local/server/backups, UX notice và tests.
18. Không. Cần threat model, OS protection/key management hoặc encryption được đánh giá; delete logical không đảm bảo physical erasure mọi copy.
19. Không. WAL/free pages, backup, caches, ETL và processor có cơ chế retention/cleanup riêng.
20. Không. Tắt quyền thường chỉ chặn lấy dữ liệu mới; yêu cầu xóa history phải được thực hiện qua delete flow riêng.
21. Nói “đã xóa/ẩn trên thiết bị này, chờ đồng bộ lên server” nếu đúng; không tuyên bố server completed chưa có ACK.
22. Để từ chối stale replay của dữ liệu đã xóa/hết TTL, dù local client vẫn giữ outbox.
23. Old device có thể upload lại dữ liệu khi server đã quên deletion; cần durable generation, anti-replay hoặc forced resync.
24. Chưa. Worker queue/transaction insert phải đánh giá deletion state tại thời điểm commit, có ordering/atomicity thích hợp.
25. Reapply authoritative deletion state và TTL, invalidate cache/outbox, rồi mới phục vụ history queries.
26. Chúng có thể mang đường đi/tọa độ dù bảng raw history đã xóa; mỗi bản sao có scope, retention và deletion handling.
27. Viewport/tiles, search query, origin/destination, reverse geocoding coordinates và telemetry có thể tiết lộ khu vực quan tâm.
28. Không. Một nhóm chỉ có một cá nhân hoặc nhiều điểm coarse vẫn có thể suy diễn; cần privacy risk review.
29. Stop = ngừng thu mới; delete history = loại những dữ liệu trong scope; delete account = quy trình rộng hơn, có quyền và exceptions riêng.
30. Ví dụ `expired_visible_rows`, `purge_lag_seconds`, `stale_sync_rejection_count` hoặc `deletion_request_pending_age` với data minimization và retention phù hợp.

## 33. Tài liệu tham khảo, giới hạn và kết luận

### 33.1. Android: quyền, location API và privacy

- [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions) — foreground/background, coarse/fine và precision theo phiên bản.
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting) — one-time grant, user denial và permission changes.
- [Android Developers — Get current location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current) — current fix và giới hạn trong các kịch bản.
- [Android Developers — FusedLocationProviderClient](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient) — current location, updates và hủy callback.
- [Android Developers — Access location in the background](https://developer.android.com/develop/sensors-and-location/location/background) — background behavior và các giới hạn hệ điều hành.
- [Android Developers — Privacy checklist](https://developer.android.com/privacy-and-security/about) — giảm quyền và giảm thu thập vị trí.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room) — SQLite abstraction, DAO, truy vấn và migration; không có TTL/DB encryption tự động.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — scheduling, retries và giới hạn background work.
- [Android Developers — Backup and restore](https://developer.android.com/identity/data/backup) — backup/data extraction settings và dữ liệu ứng dụng.

### 33.2. Apple: location, storage và privacy

- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation) — location events, authorization và precision.
- [Apple Developer — Requesting authorization to use location services](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services) — thời điểm xin quyền và scope.
- [Apple Developer — Getting the current location of a device](https://developer.apple.com/documentation/corelocation/getting-the-current-location-of-a-device) — một location fix, energy và chọn accuracy phù hợp.
- [Apple Developer — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager) — requestLocation, start/stop updates, authorization/delegate.
- [Apple Developer — CLAccuracyAuthorization](https://developer.apple.com/documentation/corelocation/claccuracyauthorization) — reduced/full accuracy.
- [Apple Developer — NSLocationDefaultAccuracyReduced](https://developer.apple.com/documentation/bundleresources/information-property-list/nslocationdefaultaccuracyreduced) — yêu cầu reduced accuracy mặc định khi phù hợp.
- [Apple Developer — Configuring your app to use location services](https://developer.apple.com/documentation/corelocation/configuring-your-app-to-use-location-services) — giảm dữ liệu, authorization và bảo vệ location data.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata) — model/fetch/delete và quyền quản lý persistence của ứng dụng.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — background maintenance scheduling theo OS.
- [Apple Developer — Protecting data using on-disk encryption](https://developer.apple.com/documentation/security/protecting_data_using_on-disk_encryption) — file protection, data at rest.
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services) — quản lý secrets và keys.

### 33.3. Store policies, dữ liệu và an toàn

- [Google Play — Understanding location in the background permissions](https://support.google.com/googleplay/android-developer/answer/9799150) — trường hợp background location và yêu cầu xét duyệt.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — vị trí là dữ liệu nhạy cảm, disclosure và quy tắc sử dụng/bảo vệ.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) — mục privacy, policy liên quan retention/deletion và consent.
- [Apple — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/) — disclosure về dữ liệu thu thập/chia sẻ.
- [OWASP — MASVS](https://mas.owasp.org/MASVS/) — mô hình yêu cầu bảo mật mobile, storage và privacy-adjacent controls.
- [NIST — Privacy Framework](https://www.nist.gov/privacy-framework) — quản trị rủi ro riêng tư ở mức tổ chức.

### 33.4. Phạm vi và giới hạn thực hành

- Các đoạn Kotlin/Swift/Room/SwiftData/SQL là **ví dụ từng lớp**, chưa phải app/backend build hoàn chỉnh. Chúng có thể thiếu imports, DI, phiên bản dependencies, background service configuration, encryption/key lifecycle, authentication, query index/partition, async concurrency control, xử lý exceptions và accessibility.
- `RAW_TRACK_POINT = 24h`, `SESSION_SUMMARY = 7d`, `COARSE_AGGREGATE = 30d`, giới hạn test 120 giây và các mốc tháng 3–4 năm 2026 đều là **giả định đào tạo**. Không suy thành retention bắt buộc của luật hoặc hệ điều hành.
- Core Location, Android permission/background policies, SDK maps, backup và quyền người dùng thay đổi theo OS, target SDK, policy store và jurisdiction. Trước phát hành phải kiểm tra tài liệu chính thức hiện hành, chính sách doanh nghiệp và quy định áp dụng.
- “Xóa” có thể là logical block, primary DB deletion, downstream purge và backup retirement ở các thời điểm khác nhau. Bài khuyến nghị **trung thực về phạm vi và tiến độ**, không giả vờ mọi bản sao đã biến mất ngay.
- Không sử dụng tọa độ người thật trong bài tập. Mọi account/point IDs và timestamps là mô phỏng; việc chạy device test hay kiểm chứng backend phải có môi trường kiểm soát phù hợp.
- Tài liệu này thực hiện **STEP 4 — viết bài kiến thức**; chưa chạy Content QA/refactor chuyên môn STEP 6, chưa biên dịch mã minh họa và chưa thử nghiệm trên thiết bị thật.

### 33.5. Sáu nguyên tắc cần nhớ

1. **Không thu nếu không cần:** một current fix để hiển thị không đòi hỏi lịch sử; một report pin khác raw track.
2. **Thu nhỏ ở nguồn:** ưu tiên location ít chính xác, trong phiên phù hợp, tần suất tối thiểu và không chia sẻ quá nhiều cho map/analytics SDK.
3. **TTL rõ theo từng data class:** biết `retentionBasis`, `expiresAt`, policy version và scope bản sao; không reset TTL vì upload trễ.
4. **Chặn trước, purge sau:** khi hết hạn/xóa, API và UI không được tiếp tục trả dữ liệu, dù worker/backup cleanup mất thêm thời gian.
5. **Delete-wins xuyên thiết bị:** dùng authoritative generation/watermark và transactional checks để offline outbox không hồi sinh history.
6. **Quyền và trách nhiệm kéo dài sau lưu:** account authorization, mã hóa/khóa, EXIF, caches, logs, backups, processors và lời hứa UX đều là một phần của bảo vệ dữ liệu.

**Kết luận:** bảo vệ lịch sử vị trí không đơn giản là bật mã hóa SQLite hay xin quyền GPS đúng lúc. Một hệ thống Android/iOS đáng tin cậy phải phân biệt **vị trí hiện tại, đường đi thô, dữ liệu tổng hợp và địa điểm người dùng xác nhận**, giới hạn độ chính xác và thời gian thu thập theo mục đích, đồng thời lưu `expiresAt` có căn cứ. Khi dữ liệu hết hạn, phải **chặn truy cập ngay** rồi dọn các bản sao local, server, cache, logs và backups theo chính sách. Khi người dùng xóa lịch sử, đặc biệt trên hệ thống offline-first, backend phải ngăn **stale upload và backup restore** làm dữ liệu cũ xuất hiện trở lại. Với UX cho phép xem/tắt/xóa/export minh bạch, permission scope hợp lý và kiểm thử cả xung đột tài khoản, callback đến muộn, TTL boundary và delete-wins, ứng dụng vị trí có thể hỗ trợ công việc thực tế mà không biến mỗi thao tác bản đồ thành một hồ sơ di chuyển kéo dài không kiểm soát.
