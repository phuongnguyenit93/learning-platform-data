# Chọn phạm vi phát hành từng phần khi cập nhật ứng dụng

Một bản cập nhật Android đã qua unit test, kiểm thử Compose và kiểm tra Room migration trên emulator vẫn có thể gặp lỗi khi tới tay người dùng thật: thiết bị có ít bộ nhớ, mạng yếu kéo dài, dữ liệu lưu nhiều năm, phiên đăng nhập cũ, hoặc WorkManager đang xử lý hàng đợi đồng bộ đúng lúc ứng dụng được nâng cấp. Nếu phát hành ngay cho toàn bộ người dùng Google Play, tác động của một lỗi nghiêm trọng có thể rất lớn trước khi nhóm kịp phát hiện.

**Phát hành từng phần (staged rollout)** là cách mở một bản cập nhật sản xuất cho **một tỷ lệ người dùng đủ điều kiện**, theo phạm vi và điều kiện mà Google Play hỗ trợ, sau đó quan sát tín hiệu thực tế để tăng dần. Một con số như `5%` **không có nghĩa chắc chắn 5% tất cả tài khoản sẽ cài bản mới trong ngày đầu**, cũng không thay thế kiểm thử, feature flags hay khả năng xử lý sự cố. Cần quyết định tỷ lệ, thị trường, thời điểm và **ngưỡng dừng/mở rộng** dựa trên rủi ro của phiên bản.

Bài này thuộc chương **Phát hành Google Play** của chương trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta xét ứng dụng sổ tay xây bằng **Kotlin, Jetpack Compose, ViewModel/Flow, Room và WorkManager**, có lưu dữ liệu ngoại tuyến và đồng bộ khi có mạng. Nội dung tập trung vào **chọn phạm vi phát hành từng phần khi cập nhật ứng dụng**, tính đúng khả năng cập nhật và bảo toàn dữ liệu, cách theo dõi Android vitals cùng metric nghiệp vụ, cách dừng/tiếp tục rollout, và quyết định ứng phó nếu lỗi xảy ra. Các tên nút, hạn mức, điều kiện và chính sách Play Console có thể thay đổi; khi thao tác thật phải xác minh trên Console của **chính ứng dụng và track** đang phát hành.

## 1. Mục tiêu, bối cảnh và các giả định

### 1.1. Sau bài học, bạn làm được gì?

1. Phân biệt **internal testing, closed testing, open testing và production** với **staged rollout của bản cập nhật production**.
2. Hiểu **phần trăm rollout, thị trường/đất nước, tính đủ điều kiện của thiết bị, track, thời điểm có bản cập nhật và tỷ lệ cài đặt thực tế** là những biến khác nhau.
3. Đặt mục tiêu giới hạn tác động (blast radius) khi cập nhật app có Room migration và WorkManager offline sync.
4. Xây **kế hoạch mở rộng phạm vi theo giai đoạn** (ví dụ 1% → 5% → 20% → 50% → 100%) với điều kiện dừng rõ; không xem các mức ví dụ là quy định cố định của Play.
5. Chọn monitoring phù hợp: crash, ANR, startup, sync failures, tỉ lệ note bị mất, backend incompatibility, hỗ trợ khách hàng và độ trễ tín hiệu.
6. Phân biệt **halt/pause rollout**, **giữ nguyên trạng thái đã cài**, **phát hành bản sửa có versionCode cao hơn** và **server-side kill switch**.
7. Kiểm tra **tương thích v200/v201 cùng hoạt động với backend**, đặc biệt khi một phần người dùng vẫn chạy app cũ.
8. Dùng release manifest, CI evidence và dashboard để ra quyết định GO/HOLD/HALT có thể truy nguyên.
9. Tính quy mô tác động từ **tập người dùng đủ điều kiện giả định** mà không đánh đồng với lượt cài hay người dùng hoạt động.
10. Hoàn thành runbook kiểm thử và bài toán chọn tỷ lệ rollout với các tình huống độc lập.

### 1.2. Ứng dụng minh họa

Ứng dụng có ID giả định `com.example.notes`, đang phát hành **versionCode 200**, chuẩn bị bản cập nhật **201**:

| Thành phần | Bản 200 | Bản 201 |
| --- | --- | --- |
| Giao diện | Compose danh sách và Editor | Cải thiện trạng thái “Đã lưu/Chờ đồng bộ” |
| ViewModel | StateFlow theo account | Thêm biểu diễn conflict rõ ràng |
| Room | Database schema v7 | Migration **v7 → v8**, bổ sung index cho outbox |
| WorkManager | Retry operation đồng bộ | Điều chỉnh backoff và xử lý 401/409 |
| Backend | API contract tương thích v200 | Cần tiếp tục phục vụ **cả v200 và v201** |
| Google Play | Bản đã phát hành | AAB mới, ký upload key hợp lệ, phân phối qua Play App Signing |

**Fixture độc lập cho học tập:** giả sử có **120.000 người dùng đủ điều kiện cập nhật** thuộc các khu vực app đang phân phối tại thời điểm lập kế hoạch; trong đó nhóm thị trường A có **72.000**, thị trường B có **30.000**, thị trường C có **18.000**. Đây là **số giả để luyện phép tính**, không phải dữ liệu thật của Play Console. Không suy rằng tỷ lệ rollout áp dụng chính xác cho số active users, tài khoản, thiết bị hay số lượt download trong một ngày.

### 1.3. Rủi ro chính cần ngăn

Ứng dụng offline-first có một ghi chú `note-42` của tài khoản giả `acct-A`, với `localRevision=8`, `acknowledgedRevision=7` và một operation `op-008` trong outbox còn chờ server. Khi cập nhật từ v200 sang v201:

- Room phải **giữ bản ghi và outbox chưa ACK**.
- WorkManager không gửi lặp vô hạn hoặc dùng token của account khác.
- Backend tiếp nhận request từ **hai phiên bản** theo cùng hợp đồng dữ liệu.
- UI Compose không hiển thị nhầm `SYNCED` trước khi revision 8 được ACK.

Nếu có lỗi làm mất outbox khi migration, đây là **sự cố dữ liệu có mức nghiêm trọng cao**, không thể chờ đủ số mẫu crash trước khi dừng rollout. Quy mô phần trăm nhỏ làm giảm số người có thể bị ảnh hưởng tiếp theo nhưng **không cứu được dữ liệu đã mất trên thiết bị đã nâng cấp**.

## 2. Hiểu đúng các phạm vi của Google Play

### 2.1. Testing track khác production staged rollout

| Kênh/phương thức | Đối tượng chính | Vai trò | Không nên hiểu là |
| --- | --- | --- | --- |
| **Internal testing** | Người kiểm thử được chỉ định theo điều kiện Play | Smoke test AAB, ký, cài đặt, đăng nhập, migration | Đại diện ngẫu nhiên cho toàn bộ người dùng production. |
| **Closed testing** | Nhóm thử nghiệm được quản lý | Canary theo nhóm đã biết, kiểm thử thiết bị/tính năng | Một phần trăm production được chọn ngẫu nhiên. |
| **Open testing** | Nhóm tham gia chương trình thử nghiệm công khai nếu khả dụng | Thu tín hiệu trước sản xuất | Cam kết rằng mọi người dùng production sẽ thấy cùng phiên bản. |
| **Production staged rollout** | Tỷ lệ người dùng production đủ điều kiện trong phạm vi phát hành | Giới hạn tác động trong lúc cập nhật | Cơ chế chỉ định thủ công chính xác user ID hoặc account nào nhận bản. |
| **Production full rollout** | Phân phối cho mọi người dùng đủ điều kiện theo quy tắc Play | Hoàn tất phát hành version trên phạm vi đã chọn | Tất cả thiết bị sẽ tải/cài v201 ngay lập tức. |

**Không sử dụng staged rollout để thay thế testing tracks.** Cần internal/closed testing trước, rồi mới production rollout theo quyền, điều kiện công bố và chính sách của Play. Tình huống **phát hành ứng dụng lần đầu** có thể không sử dụng staged rollout như cập nhật một app đã có người dùng; bài học này chỉ xem xét **cập nhật v200 → v201**.

### 2.2. “Tỷ lệ 5%” đang lấy 5% của tập nào?

Điều cần phân biệt:

```text
Tất cả người từng cài app
   │
   ├── không còn cài / không đủ điều kiện / thiết bị không tương thích
   └── Người dùng đủ điều kiện Play xét cho bản cập nhật
          │
          ├── ngoài phạm vi quốc gia/track release
          └── trong phạm vi staged rollout
                 │
                 ├── tập được Play chọn ở mức % đã cấu hình
                 │      ├── chưa kiểm Play / chưa tải / chưa cài
                 │      └── đã cài v201
                 └── chưa được chọn (tạm ở bản cũ)
```

**Tỷ lệ rollout là tham số phân phối**, không phải kết quả đếm “đã cài mới” hoặc “đang dùng phiên bản mới”. Những người được chọn có thể chưa mở Play Store, bị giới hạn kết nối, không tự động cập nhật, hoặc chưa sử dụng app sau khi cài. Ngoài ra khả năng đủ điều kiện tùy device targeting, minSdk, track, quốc gia và những quy tắc phân phối khác.

Khi thiết lập tỷ lệ, **không coi mẫu được chọn là danh sách tài khoản mà nhà phát triển có thể tự chọn**. Nếu cần thử chính xác tài khoản A/B hoặc thiết bị chuyên biệt, dùng testing track, test cohort/feature flag theo quyền hợp lệ, không cố ép hệ thống staged rollout phân tới một người dùng cụ thể.

### 2.3. Country targeting không phải feature flag

Giả sử app được phân phối ở ba thị trường A/B/C. **Phạm vi quốc gia** xác định nơi bản phát hành có thể đến theo cấu hình Play hỗ trợ. **Tỷ lệ staged rollout** quyết định mức mở rộng trong phạm vi đó. **Feature flag** lại quyết định hành vi bên trong app khi đã cài một version.

Ba công cụ không thay thế nhau:

- Chọn **country scope** để điều chỉnh thị trường/khía cạnh tuân thủ khi Play cho phép.
- Chọn **staged %** để giảm số người dùng production được đưa vào bản cập nhật.
- Chọn **server-side feature flag** để bật/tắt logic mới, ví dụ tính năng “đồng bộ nhanh”, sau khi binary v201 đã được cài.

Không dựa vào country targeting để đảm bảo server chỉ nhận payload schema mới từ một quốc gia: người dùng đi lại, có account ở nhiều nơi, backend xử lý đa vùng và người đã cài binary không biến mất khi thay đổi scope.

### 2.4. Track precedence, device eligibility và một phần trăm chưa chắc có thể quan sát ngay

Một người có thể tham gia chương trình test track có versionCode khác với production; Google Play có quy tắc chọn phiên bản đủ điều kiện theo track/version và thiết bị. Không dùng số % production để khẳng định tester trên closed track chắc chắn sẽ nhận v201. Khi có nhiều ABI, minSdk, form factor hoặc thiết bị không tương thích, **tập đủ điều kiện thực** còn thay đổi.

Hãy kiểm tra:

1. **Phiên bản hiện hành và track** của nhóm muốn quan sát.
2. **Các quốc gia/vùng đủ điều kiện** ở mục release cụ thể.
3. **Device catalog** và các hạn chế do `minSdk`, feature requirements, ABI hoặc Play policy.
4. Thời điểm Play đã **tiếp nhận/phê duyệt và thực sự bắt đầu phân phối** release.
5. Tình trạng ứng dụng được thiết bị tải/cài, không chỉ đã “chọn 5%”.

Các giới hạn của Console (mức %, tùy chọn quốc gia, lịch review/activation) có thể đổi. Trong tài liệu vận hành, ghi đúng thao tác và kết quả **mà Console của app cho phép**, không dựng quy trình giả dựa trên ảnh màn hình cũ.

## 3. Quy tắc chọn phạm vi: trước hết đặt mức độ rủi ro

### 3.1. Tạo release risk profile

Không nên chọn 20% chỉ vì “bản này nhìn nhỏ”. Một thay đổi nhỏ ở retry/backoff của WorkManager có thể gây hàng nghìn duplicate requests; một index mới trong Room có thể làm database migration chậm trên máy gần đầy ổ cứng; một thay đổi giao diện thuần màu sắc có thể có nguy cơ thấp hơn.

| Trục rủi ro | Câu hỏi cần trả lời | Ví dụ của v201 |
| --- | --- | --- |
| **Data safety** | Có đổi schema, xóa/migrate dữ liệu, thay logic outbox không? | Room v7→v8, outbox retry. |
| **Backward compatibility** | Backend có phục vụ v200/v201 cùng lúc không? | Cùng API, khả năng nhận operation cũ. |
| **Security/account isolation** | Có nguy cơ nhầm account hoặc token không? | Worker retry sau logout/login. |
| **Device/performance** | Có tăng startup/memory/I/O trên máy yếu không? | Tạo index khi database lớn. |
| **User-facing UX** | Lỗi có thể làm user tưởng đã sync và mất tin tưởng không? | Badge “Đã lưu/Chờ đồng bộ”. |
| **Observability** | Có đo được lỗi trước khi tăng tỷ lệ? | Android vitals + metrics domain. |
| **Mitigation** | Dừng từ server được không, hay phải phát hành hotfix? | Feature flag chỉ cho một phần logic. |
| **Test coverage** | Có test nâng cấp từ dữ liệu thật dạng giả không? | v200→v201 với outbox pending. |

**Nguyên tắc:** với rủi ro dữ liệu cao, chọn **tỷ lệ mở đầu nhỏ, quan sát kỹ, mở rộng chậm** và phải có phương án dừng/forward-fix. Nhưng không có con số phổ quát như “mọi release Room phải bắt đầu ở 1%”. Mức phù hợp còn phụ thuộc quy mô app, khả năng phát hiện, vùng phát hành và chi phí một sự cố.

### 3.2. Gán mức hậu quả, không chỉ xác suất

Một bảng đánh giá minh họa:

| Loại lỗi | Hậu quả | Ảnh hưởng tới rollout |
| --- | --- | --- |
| Icon hiển thị sai nhẹ | Thấp | Có thể dùng giai đoạn ngắn hơn nếu test và support đáp ứng. |
| Scroll list jank trên máy yếu | Trung bình | Cần quan sát Android vitals/performance theo thiết bị trước khi tăng. |
| Login thất bại cho một nhóm người dùng | Cao | Dừng mở rộng, điều tra phân khúc và backend. |
| Crash/ANR tăng rõ trong phiên bản mới | Cao | So baseline, xác nhận tín hiệu, halt nếu ngưỡng nguy hiểm. |
| Mất ghi chú offline/chuyển note sang account khác | **Tối nghiêm trọng** | **Dừng ngay** khi có bằng chứng đáng tin, không chờ “đủ tỷ lệ thống kê”. |
| Lỗ hổng bảo mật hoặc lộ token | **Tối nghiêm trọng** | Kích hoạt incident response, hạn chế phát hành và giảm thiểu bên server. |

**Không đánh đổi tính toàn vẹn dữ liệu để đạt mục tiêu KPI phát hành 100%.** Mẫu crash/ANR chưa đủ lớn không có nghĩa migration an toàn, vì người dùng offline lâu ngày có thể gặp đường lỗi rất hiếm nhưng phá hủy dữ liệu.

### 3.3. Ghi tiêu chí GO/HOLD/HALT *trước khi nhìn số liệu*

Một release plan đủ dùng nên có:

- VersionCode, Git SHA, AAB checksum, app signing/upload identity và release track.
- Phạm vi country/eligibility hiện có, tỷ lệ mở đầu và lịch **xem lại**.
- Tín hiệu bắt buộc: crash/ANR, app startup, login, đồng bộ, Room migration, dữ liệu bị mất.
- **Ngưỡng hoặc quy tắc quyết định**, chủ sở hữu/backup và kênh escalations.
- Điều kiện tối thiểu về **thời gian quan sát và lượng mẫu thực**, không chỉ “mở 24 giờ là tăng”.
- Phương án halt, feature kill switch, dừng backend feature, hotfix versionCode cao hơn.
- Người có quyền thao tác Play Console và người phê duyệt.

Nếu không có telemetry đủ để thấy lỗi của v201, “rollout 1%” có thể giảm tác động nhưng **không cho đội biết lúc nào an toàn để tăng**. Trước khi chọn tỷ lệ, phải bảo đảm có đường quan sát.

## 4. Chọn phần trăm và tính quy mô ảnh hưởng đúng cách

### 4.1. Phần trăm × tập đủ điều kiện chỉ là một ước lượng

Giả sử để luyện kế hoạch, tập đủ điều kiện ổn định và Play xét một tỷ lệ `p` trong tập `N`:

\[
N_{\text{trong phạm vi dự kiến}} = N \times \frac{p}{100}
\]

Với dữ liệu giả `N=120.000`:

| Mức rollout giả định | Ước tính quy mô được chọn nếu tập đủ điều kiện đúng 120.000 | Không thể suy ra |
| --- | ---: | --- |
| 1% | 1.200 | 1.200 người đã cài/mở v201. |
| 5% | 6.000 | 6.000 người đã chạy Room migration. |
| 10% | 12.000 | 12.000 active users có gửi request v201. |
| 20% | 24.000 | 24.000 tài khoản đã đồng bộ thành công. |
| 50% | 60.000 | Chính xác 60.000 lượt tải vào một ngày. |
| 100% | Phạm vi đủ điều kiện đầy đủ | Mọi thiết bị đã tự cập nhật ngay. |

**Con số là phép nhân minh họa, không phải dữ liệu Play Console.** Phân phối thực có thể khác vì đủ điều kiện, nhóm thử nghiệm, quốc gia, thiết bị, trạng thái duyệt bản, lịch cập nhật tự động và người dùng chưa kết nối mạng. Cũng không được giả định phân phối thật được chia đều chính xác theo account, nhà mạng, dòng máy hoặc tầng thuê bao.

### 4.2. Tỷ lệ và country scope cùng quyết định độ phủ

Nếu chỉ mở ở **thị trường A** với `72.000` người đủ điều kiện giả định:

| Tỷ lệ trong phạm vi A | Ước tính thuộc nhóm được chọn | Ước tính nếu mở cùng tỷ lệ trên cả A+B+C |
| --- | ---: | ---: |
| 1% | 720 | 1.200 |
| 5% | 3.600 | 6.000 |
| 20% | 14.400 | 24.000 |
| 50% | 36.000 | 60.000 |

Do đó **“5% ở A” và “5% toàn bộ thị trường” không cùng phạm vi tuyệt đối**. Khi ghi release plan, không được viết duy nhất “rollout 5%” mà thiếu **track, các quốc gia và tập ước tính đủ điều kiện**.

Không được chọn một quốc gia chỉ vì muốn giảm số lượng nếu app có yêu cầu tuân thủ, language, chính sách lưu dữ liệu hoặc backend khác nhau. Country rollout cần cân nhắc **độ đại diện cho nguy cơ**: nếu lỗi xảy ra chủ yếu khi máy yếu/mạng chập chờn, chọn thị trường có toàn thiết bị mạnh không đủ kiểm tra.

### 4.3. Không dùng phần trăm như thiết bị đo số lượt cài

Giả sử Play cho phép 5% của tập đủ điều kiện theo chính sách tương ứng. Trong 24 giờ đầu, metrics app ghi nhận **2.100 phiên v201**. Không được viết:

> “5% = 6.000, còn 2.100, vậy thiếu 3.900 user chắc chắn lỗi cập nhật.”

Từ `2.100 phiên`, ta không biết:

- Bao nhiêu người đã được Play chọn nhưng **chưa cài**.
- Bao nhiêu người đã cài nhưng **chưa mở** app.
- Bao nhiêu người có nhiều thiết bị hoặc hoạt động theo một account.
- Event sessions đã bị **sampling, opt-out hoặc mất mạng** hay chưa.
- Dashboard đã có đủ thời gian nhận dữ liệu hay chưa.

Phải đối chiếu số liệu trong Play Console và backend/telemetry được phép, với định nghĩa và độ trễ rõ, không suy từ phép nhân phần trăm thành count chính xác.

### 4.4. Mở rộng không đồng nghĩa cộng thêm phần trăm đơn giản

Khi tăng rollout từ **5% lên 20%**, mục tiêu thông thường là mở **phạm vi tổng lên 20%**, không phải 5% + 20% = 25%. Lượng người tiềm năng mới được thêm theo mô hình đơn giản là:

\[
\Delta N \approx N\times(20\%-5\%) = N\times15\%.
\]

Với `N=120.000`, **ước tính tăng thêm ~18.000** người có thể nằm trong phạm vi chọn mới, **nếu** tập đủ điều kiện không đổi. Đây không phải dự báo chính xác 18.000 lượt cài vào ngày tăng tỷ lệ. Nếu hai giai đoạn đổi country scope hoặc thay device targeting, không thể dùng một hiệu số phần trăm giản đơn để dự báo.

### 4.5. Đừng cố “làm tròn ngược” số người dùng

Giả sử app chỉ có 80 người dùng đủ điều kiện trong một cohort test, 1% tương ứng **0,8 người theo số học**. Play không thể phân phối cho 0,8 người. Kết quả trên tập nhỏ có thể không đủ mẫu có ý nghĩa, nên một mức 1% nhỏ **không phù hợp để chứng minh** một bug hiếm đã biến mất. Thay vào đó, dùng testing tracks có nhóm kiểm thử được chỉ định và test tái hiện có kiểm soát.

### 4.6. Kết hợp giới hạn tác động và khả năng phát hiện

Một mức rollout ban đầu nên đủ nhỏ để **giới hạn hậu quả** nhưng có cơ hội quan sát rủi ro đã biết. Nếu critical bug chỉ xảy ra với **1 trên 5.000 thiết bị** theo một giả thuyết chưa chắc chắn, việc 1% của 120.000 là ~1.200 người được chọn **không bảo đảm** bạn sẽ thấy một lần xảy ra; hơn nữa không phải ai được chọn cũng cài và sử dụng chức năng liên quan.

Nếu lỗi tác động dữ liệu ở nhóm thiết bị Android thấp hiếm gặp, thử nghiệm **targeted qua testing tracks và fixture** trước có ích hơn chỉ đợi staged rollout tự chọn trúng. Không dùng staged rollout như một thử nghiệm đạo đức để xem bao nhiêu người dùng thật mất ghi chú trước khi quyết định sửa.

## 5. Lập lịch mở rộng theo bằng chứng, không theo thói quen

### 5.1. Một kế hoạch ví dụ cho release có migration

Với v201 có thay đổi Room/outbox, đội lập kế hoạch **minh họa** như sau:

| Giai đoạn | Phạm vi mục tiêu | Thời gian xem lại sớm nhất* | Điều kiện để tăng |
| --- | --- | --- | --- |
| P0 | Internal/closed test | Trước production | Test upgrade, offline sync, auth, rollback runbook đạt. |
| P1 | Production 1% | Sau đủ cửa sổ đo được thỏa thuận | Không có incident nghiêm trọng; crash/ANR và sync ổn, số liệu đủ tin cậy. |
| P2 | Production 5% | Sau thêm một cửa sổ quan sát | Không xuất hiện regression theo API/device/account, support volume trong budget. |
| P3 | Production 20% | Sau khi đánh giá P2 | SLO, data-safety counters, backend capacity và sự cố mở đạt. |
| P4 | Production 50% | Sau khi đánh giá P3 | Xác nhận đủ tín hiệu ở máy yếu/mạng xấu, không có blocker. |
| P5 | Production 100% | Khi đủ điều kiện cuối | GO được phê duyệt; vẫn tiếp tục theo dõi sau full rollout. |

*Không có thời gian cố định nào như 24 giờ được Google Play bảo đảm là “đủ an toàn”. Thời gian đánh giá phải xét độ trễ dữ liệu vitals, chu kỳ app usage, người dùng offline dài ngày, cuối tuần, quy mô mẫu và giờ làm việc của người có thể xử lý incident. **Ví dụ trên không phải lịch bắt buộc hoặc hạn mức Play**.

Đừng tăng mức tự động chỉ vì “đến lịch”: nếu những metric bắt buộc còn thiếu/độ tin cậy thấp, trạng thái là **HOLD/INCONCLUSIVE**, không là GO. Có thể để một giai đoạn lâu hơn khi người dùng chỉ mở ứng dụng một lần mỗi vài ngày.

### 5.2. Định nghĩa ba quyết định rõ

| Quyết định | Khi nào dùng | Hành động |
| --- | --- | --- |
| **GO** | Đã đạt cửa sổ quan sát/mẫu hợp lệ, không có sự cố chặn, các guardrails đạt. | Tăng staged % hoặc tới giai đoạn kế tiếp theo kế hoạch. |
| **HOLD** | Chưa đủ dữ liệu, có tín hiệu đáng ngờ nhưng chưa xác minh, hoặc chưa có người chịu trách nhiệm trực. | Giữ phạm vi hiện tại, không tăng; điều tra/đo thêm. |
| **HALT** | Lỗi nghiêm trọng có bằng chứng, mất dữ liệu, leak, crash/ANR regression vượt ngưỡng đã đặt hoặc sự cố cần ngừng phân phối. | Dừng staged rollout trên Play theo thao tác khả dụng; kích hoạt incident/mitigation. |

**HOLD không tự có nghĩa Play đã “pause” phân phối ở một công tắc riêng**. Nếu giữ rollout hiện tại, nhóm người dùng trong phạm vi đã chọn vẫn có thể tiếp tục nhận bản nếu họ chưa cập nhật. Nếu mục tiêu là **ngăn tiếp tục phân phối bản lỗi**, cần thao tác **halt** đúng trên Play và xác nhận hiệu lực trên Console. Tên và hành vi UI có thể đổi, không dùng hai từ này thay thế nhau trong incident log.

### 5.3. Phân công người có quyền và người quan sát

Một release owner có thể đề xuất tăng % nhưng người kiểm duyệt dữ liệu/sự cố có quyền veto khi metric data loss bất thường. Một cơ chế đủ thực dụng:

```text
Release engineer: chuẩn bị release, artifact, Play Console
Android owner: Room migration / Compose / WorkManager regression
Backend owner: API compatibility, retry load, account safety
QA owner: device matrix, upgrade tests, test gaps
On-call/SRE: Android vitals + telemetry + incident response
Approver: quyết định GO/HOLD/HALT theo guardrails
```

Đừng để một release phụ thuộc duy nhất vào người vừa đăng bản và đang nghỉ ngoài giờ. Nếu phải mở 20% vào cuối ngày, cần xác nhận **người trực, khả năng dừng, dashboard đang chạy và quyền Play Console**.

### 5.4. Chọn giai đoạn theo mức phơi nhiễm, không theo cảm giác

Nếu một thay đổi chỉ làm UI đổi màu, bạn có thể cân nhắc ít giai đoạn hơn sau khi test đầy đủ. Nếu thay Room schema hoặc đồng bộ nhiều account, nên có nhiều bước đánh giá và test riêng cho người dùng lâu không mở app. **Một rollout 50% nhưng chưa qua kiểm thử offline/outbox trên dữ liệu cũ không “an toàn hơn” chỉ vì đã chạy 1% một ngày**.

### 5.5. Tránh “mở rộng vào giờ không thể cứu hộ”

Trong bản kế hoạch ghi rõ múi giờ, ví dụ `Asia/Ho_Chi_Minh` cho nhóm vận hành, nhưng Play và dashboards có thể dùng **UTC** hoặc múi giờ khác. Khi so mốc mở rộng với spike crash, chuyển timestamps về cùng múi giờ và đánh dấu chính xác thời điểm “release became available”, không chỉ thời điểm upload AAB.

Nếu metric chậm 24–48 giờ, tăng 1%→20% sau vài giờ có thể diễn ra **trước khi dữ liệu từ 1% xuất hiện**. Không nhầm “dashboard chưa có lỗi” với “đã chứng minh không có lỗi”.

## 6. Chuẩn bị bản cập nhật trước khi chọn nút rollout

### 6.1. Bằng chứng CI và signing cần có

Một staged rollout an toàn vẫn là release production:

1. Build Android App Bundle (AAB) từ **trusted commit** và release variant đúng.
2. VersionCode tăng hợp lệ so với bản đang dùng, không trùng bản đã tải lên theo quy tắc Play.
3. AAB ký bằng **upload key** Play đang chấp nhận; Play ký APK phân phối bằng **app signing key** theo cấu hình.
4. Ghi AAB SHA-256, Git SHA, CI run/attempt, Gradle/AGP version và bản test report.
5. Test JVM unit, Android instrumentation, Compose UI, Room migration, WorkManager retry và backend contract theo release plan.
6. Kiểm tra app ID, minSdk/target SDK, thiết bị bị loại trừ/được hỗ trợ và yêu cầu Play chính sách hiện hành.
7. Chuẩn bị release notes và support path phù hợp.

**Upload thành công không đồng nghĩa quality gate đã đạt**. Cần phân biệt build artifact có sẵn, Google Play đã chấp nhận, sản phẩm đang review, và một staged release đã thực sự được phân phối.

### 6.2. Test nâng cấp tại chỗ từ v200 lên v201

Với fixture:

```text
Trước upgrade (v200)
  Account: acct-A
  Room schema: v7
  Note: note-42
  localRevision=8, acknowledgedRevision=7
  Outbox: op-008, PENDING
  Network: OFFLINE
  UI: "Đã lưu trên thiết bị" + "Chờ đồng bộ"
            │
            ▼
Cập nhật tại chỗ qua Play internal/closed test
  APK v201, app ID & signing hợp lệ, KHÔNG uninstall
            │
            ▼
Sau upgrade (v201)
  Room schema: v8
  localRevision=8, acknowledgedRevision=7
  Outbox: op-008 vẫn PENDING
  Không có fake ACK, không chuyển nhầm account
            │
            ▼
Bật mạng, backend fake/controlled test ACK rev8
            │
            ▼
ACK persisted trong Room
  localRevision=8, acknowledgedRevision=8
  Outbox op-008 đã ACK theo thiết kế, UI SYNCED
```

Chỉ khi test **giữ dữ liệu chưa gửi, không tạo duplicate operation và không gửi bằng token tài khoản khác** đạt, mới đủ một phần cơ sở để cân nhắc production. Thử nghiệm trên database trống không kiểm được đường lỗi migration có dữ liệu cũ. Tương tự, `ActivityScenario.recreate()` không phải kiểm thử process death thật.

### 6.3. Device matrix liên quan tới staged rollout

| Nhóm thiết bị | Rủi ro đặc biệt | Cách thử trước production |
| --- | --- | --- |
| Android API tại minSdk | SQLite/WorkManager/permission behavior cũ | Upgrade Room, app startup, network retry. |
| Android mới | Background/task restrictions, notifications, target behavior | UI test, auth, WorkManager constraints. |
| Máy RAM/disk thấp | Index migration/DB full/OOM | Migration với dữ liệu lớn, thiếu disk có kiểm soát. |
| Tablet/foldable | Compose layout/window size | Navigation, state restoration, list/editor. |
| Ngôn ngữ/region khác | Formatting, timezone, right-to-left, locale | Fixture test locale, timestamps, feature visibility. |
| Mạng kém/offline lâu | Retry, idempotency, xung đột revision | Fake network/offline transition và process restart. |

Không chọn staged % dựa trên hy vọng Play sẽ “chọn đều mỗi model”. Nếu một rủi ro chỉ xuất hiện ở Android API cũ, cần **kiểm thử có mục tiêu** trên thiết bị API đó trước, vì cohort 1% ngẫu nhiên có thể chứa quá ít thiết bị cần quan sát.

### 6.4. Tương thích hai phiên bản trong khoảng rollout

Trong staged rollout, **v200 và v201 cùng hiện diện**. Bởi vậy backend phải:

- Nhận request hợp lệ từ cả hai app versions trong giai đoạn chuyển tiếp.
- Không bắt buộc v201 payload trước khi v200 đủ thời gian update/không còn được hỗ trợ theo policy.
- Duy trì idempotency và conflict handling, kể cả khi client cũ gửi operation schema cũ.
- Không tự xóa dữ liệu/đổi contract theo assumption rằng 100% user đã update.
- Có telemetry theo **app version** và **request schema version** nếu phù hợp.
- Tách **server feature switch** khỏi việc Play có phân phối AAB hay chưa.

Nếu backend chuyển API sang dạng chỉ v201 đọc được khi production mới 5%, **95% cohort còn lại có thể bị lỗi** dù bản 201 hoàn toàn không crash. Release plan phải có **compatibility window và deprecation policy** cho ứng dụng cũ.

## 7. Quy trình thao tác staged rollout trên Google Play Console

### 7.1. Các bước chuẩn bị trong Console

Tên trang/nút có thể thay đổi theo giao diện, trạng thái ứng dụng và quyền của tài khoản. Một **quy trình logic** có thể áp dụng:

1. Mở đúng ứng dụng trên **Google Play Console**, kiểm tra `applicationId` và quyền release.
2. Xem **Testing tracks** đã qua: internal/closed test, báo cáo lỗi, danh sách blocker còn mở.
3. Mở khu vực **Production** và tạo bản cập nhật mới, chọn AAB **versionCode 201**.
4. Xác nhận metadata của bundle, upload key hợp lệ, release notes và các thông báo/chính sách Play cần xử lý.
5. Kiểm tra **country/region availability**, device catalog và những điều kiện Play thực tế cho release.
6. Chọn phương án **staged rollout** với tỷ lệ mở đầu được phê duyệt thay vì full rollout, khi Console cho phép trong loại release đó.
7. Gửi bản cập nhật tới bước review/activation phù hợp. **Review xong và release bắt đầu phân phối** là hai mốc cần ghi riêng.
8. Khi trạng thái rollout thực sự active, ghi lại **thời điểm, % thực, phạm vi và owner**.
9. Theo dõi metrics với release/version filters; chỉ tăng phạm vi sau khi GO gate đạt.

Không coi mô tả trên là chỉ dẫn từng nút có thứ tự bất biến của Play Console. Khi UI không hiển thị staged rollout, kiểm tra **loại release, app lần đầu hay cập nhật, track, quyền và chính sách đang áp dụng**, không tạo bản phát hành khác chỉ để ép xuất hiện một nút.

### 7.2. Release manifest: không phát hành bằng trí nhớ

Một bản ghi có thể có cấu trúc:

```yaml
# Runbook minh họa; không phải file bắt buộc của Play.
releaseId: notes-201
applicationId: com.example.notes
versionCode: 201
previousVersionCode: 200
sourceCommit: "<Git SHA của CI thật>"
aabSha256: "<checksum của artifact thật>"
playTrack: production
countryScope: "A+B+C (ký hiệu thị trường giả)"
rolloutPlan: [1, 5, 20, 50, 100]
firstPercent: 1
status: "PLANNED"
qualityGates:
  roomMigrationV7ToV8: REQUIRED_PASS
  offlineOutboxUpgrade: REQUIRED_PASS
  backendV200V201Compatibility: REQUIRED_PASS
  composeUiTests: REQUIRED_PASS
monitors:
  - userPerceivedCrashRate
  - userPerceivedAnrRate
  - syncFailureRate
  - migrationFailureCount
  - accountScopeViolationCount
  - supportIncidents
approvalRoles:
  - AndroidOwner
  - ReleaseOwner
  - OnCall
```

Trong runbook thật, các dấu `"<...>"` phải thay bằng **định danh kiểm chứng được**, không dùng các giá trị minh họa để upload. Không đính kèm AAB private signing key, access token hay danh sách account người dùng. Với country scope, ghi **tên quốc gia thực của Console** chứ không nhập “A+B+C” như trên vào giao diện.

Một file runbook không tự chứng minh bản phát hành đã tới production: cần đối chiếu **trạng thái Play Console, lịch sử thay đổi và tín hiệu từ người dùng**.

### 7.3. Ghi mốc thời gian và sự thay đổi tỷ lệ

```text
T0: Play review/activation completed
T1: release v201 staged at 1% (country scope A+B+C)
T2: telemetry đủ quan sát + GO gate → increase to 5%
T3: phát hiện regression → HOLD, chưa tăng
T4: xác nhận lỗi mất dữ liệu → HALT
T5: phát hành bản sửa v202 sau khi test/approval
```

**Đây là timeline giả, không phải một lần phát hành đã diễn ra.** Timestamps thật cần rõ UTC/offset/múi giờ, % trước/sau, actor và lý do quyết định. Khi điều tra spike, so thời điểm **bản bắt đầu được phân phối** với thời gian người dùng **thực cài**, đừng quy mọi lỗi trước T1 cho v201.

### 7.4. Tăng tỷ lệ và dừng phát hành không nên là thao tác không audit

Trước khi thay 5%→20%:

- Ghi người đề xuất và người phê duyệt, xác nhận on-call đang sẵn sàng.
- Chụp **trạng thái metrics ở thời điểm ra quyết định** bằng báo cáo/ghi nhận đã loại bỏ PII.
- Kiểm release target còn là versionCode 201, đúng production track/country scope.
- Kiểm trạng thái review/rollout trên Console; không thao tác nhầm bản v202 ở testing track.
- Ghi ticket quyết định cùng giá trị ngưỡng GO/HOLD/HALT.

Nếu phát hiện lỗi nghiêm trọng, thực hiện **halt theo quyền và UI Play Console hiện hành**, xác nhận trạng thái sau thao tác và ghi incident timeline. Không cố “đổi lại 0%” bằng cách nhập một giá trị UI không được hỗ trợ rồi tuyên bố đã halt.

### 7.5. Không nhầm console staging với cài đặt trên thiết bị

Play có thể báo “20% staged” trong khi một thiết bị cụ thể chưa nhận/cài v201. Muốn thử **đúng nhánh v201**, dùng test track, kiểm tra versionCode và chữ ký của APK đang chạy:

```kotlin
// Ví dụ đọc versionCode installed của app đang chạy.
import android.os.Build
import android.content.Context

fun installedVersionCode(context: Context): Long {
    val info = context.packageManager.getPackageInfo(
        context.packageName, 0
    )
    return if (Build.VERSION.SDK_INT >= 28) {
        info.longVersionCode
    } else {
        @Suppress("DEPRECATION")
        info.versionCode.toLong()
    }
}
```

Mã này đọc **versionCode của package đang cài**, không cho biết người dùng có nằm trong danh sách được Play chọn trước đó hay không. Với test qua Play App Signing, nếu cần chứng minh đường phân phối, còn phải đối chiếu source/track và signer phù hợp. Đừng gắn mã này vào logging người dùng thật kèm account ID/email để đo rollout.

## 8. Quan sát Android vitals và metric nghiệp vụ trước khi tăng %

### 8.1. Mỗi metric trả lời một câu hỏi khác nhau

| Metric / tín hiệu | Câu hỏi | Giới hạn |
| --- | --- | --- |
| **User-perceived crash rate** trong Android vitals | Người dùng v201 có gặp crash nghiêm trọng nhiều hơn không? | Định nghĩa/denominator và độ trễ theo Play, không phải mọi crash đều được thu tức thời. |
| **User-perceived ANR rate** | UI v201 có bị treo người dùng cảm nhận không? | Phân tích theo thiết bị/Android version và thời điểm. |
| **Startup/vitals performance** | Bản v201 khởi động chậm trên một số máy không? | Có thể nhiễu bởi cold/warm và migration đầu lần mở. |
| **Crash reporting của app** | Stack trace/crash groups theo app version | Cấu hình telemetry/consent/PII khác với Play vitals. |
| **Room migration failure** | Có database v7 không nâng lên v8 được? | Phải instrument an toàn; không dump database/thông tin ghi chú. |
| **Sync retry/failure** | Outbox bị kẹt, HTTP 401/409/503 tăng? | Phải phân loại retryable/auth/conflict; không coi mọi retry là bug. |
| **Duplicate operation / idempotency conflict** | Backend có tạo ghi chú trùng sau timeout? | Cần đối chiếu idempotency trên server, không log body. |
| **Account scope mismatch** | Worker có định dùng token B gửi dữ liệu A không? | Sự kiện nghiêm trọng; không lấy email/token vào báo cáo. |
| **Support tickets/feedback** | Người dùng phản ánh mất note, login, crash? | Tín hiệu thiên lệch, nhưng quan trọng với lỗi hiếm/không có telemetry. |

**Không dùng một biểu đồ crash để chứng minh note không bị mất**. Data loss có thể xảy ra mà app không crash; UI thậm chí có thể hiển thị bình thường với database đã bị thay thế sai. Vì vậy release v201 cần metric nghiệp vụ cùng test nâng cấp thực.

### 8.2. Mã hóa event kỹ thuật bằng enum, không log nội dung ghi chú

Một gói telemetry tối thiểu có thể gồm:

```kotlin
package com.example.notes.release

enum class ReleaseEvent {
    DATABASE_OPEN_OK,
    DATABASE_MIGRATION_FAILED,
    OUTBOX_RECOVERY_OK,
    OUTBOX_RECOVERY_FAILED,
    WORK_RETRYABLE_ERROR,
    WORK_WAITING_AUTH,
    SYNC_ACK_COMMITTED,
    ACCOUNT_SCOPE_MISMATCH,
    EDITOR_SAVED_LOCALLY
}

enum class ErrorFamily {
    NONE, SQLITE, STORAGE_FULL, NETWORK,
    UNAUTHORIZED, CONFLICT, SERVER, UNKNOWN
}

data class SafeReleaseSignal(
    val appVersionCode: Long,
    val event: ReleaseEvent,
    val errorFamily: ErrorFamily = ErrorFamily.NONE,
    val androidApi: Int,
    val elapsedBucketMs: String? = null
)
```

Đây là **schema ví dụ**, không phải SDK telemetry có sẵn. Chỉ nên xuất các trường đã được review, với quyền thu thập/phạm vi retention phù hợp. **Không thêm** `noteTitle`, `noteBody`, raw noteId/accountId, bearer token, SQL args hoặc `Throwable.message` vào record chỉ để support đọc dễ hơn. Nếu cần phân tích một note trong test nhân tạo, dùng ID/slot test trong fixture đã bảo vệ thay vì ID của người dùng thật.

**Điểm quan trọng:** một event `SYNC_ACK_COMMITTED` phải được phát **sau khi Room transaction cập nhật ACK thành công**, không phát khi network adapter mới nhận HTTP 200. Một event `DATABASE_MIGRATION_FAILED` phải được phân loại từ lỗi có cơ sở, không suy chỉ từ spinner “Đang tải”.

### 8.3. Phân tích theo app version và cohort thiết bị

Để so v200 và v201:

1. Lọc metrics theo **versionCode/phiên bản thực**, không chỉ theo ngày.
2. Giữ định nghĩa denominator nhất quán: **users, sessions, devices, API calls** là các đại lượng khác nhau.
3. Phân đoạn theo Android API, model/tier thiết bị, country khi có đủ dữ liệu và hợp lệ về quyền riêng tư.
4. Phân biệt thời điểm **first launch after upgrade** với sử dụng thông thường; migration chỉ chạy khi mở database.
5. Ghi số mẫu và độ trễ telemetry; không kết luận từ 1 lỗi trên 2 sessions.
6. Kiểm tra tác động của backend deploy, outage mạng, ngày lễ, traffic campaign và bug cũ trước khi quy mọi spike cho v201.

Trong trường hợp sample nhỏ, **HOLD** có thể phù hợp hơn GO hoặc HALT nếu chưa có tín hiệu nghiêm trọng. Ngược lại chỉ **một báo cáo mất dữ liệu đáng tin đã xác minh** có thể đủ kích hoạt HALT dù tổng crash rate vẫn 0%.

### 8.4. Đặt guardrails nội bộ bằng số đo minh họa

Giả sử đội thống nhất trước khi release:

| Guardrail | Giá trị giả định dùng trong bài | Quyết định |
| --- | --- | --- |
| Crash-session rate v201 | Không vượt baseline có ý nghĩa quá **0,20 điểm phần trăm** với mẫu đủ lớn | Nếu vượt, HOLD/HALT theo độ tin cậy và severity. |
| ANR metric v201 | Không tăng vượt **ngưỡng nội bộ đã phê duyệt** | So Android vitals đúng định nghĩa. |
| Room migration confirmed data loss | **0 sự cố được xác minh** | Có 1 sự cố đáng tin → HALT/incident. |
| Account scope violation | **0 sự cố được xác minh** | Có 1 sự cố → HALT/incident bảo mật. |
| Sync permanent failure | Không tăng vượt budget domain theo cohort | Phân biệt 401 cần auth, conflict và 5xx retry. |
| Crash/ANR/device distributions | Có đủ dữ liệu ở nhóm thiết bị rủi ro | Nếu thiếu → HOLD, không tự GO. |

Ngưỡng **0,20 điểm phần trăm** là **quy ước giả để luyện bài**, không phải chuẩn Android vitals hay giới hạn Google Play. Crash-session rate từ SDK app cũng **không tự tương đương** user-perceived crash rate của Play. Khi dùng metric thật, chọn đúng đơn vị và baseline; không lấy 0,20 **phần trăm tương đối** thay cho 0,20 **điểm phần trăm**.

### 8.5. Ví dụ tính chênh lệch đúng đơn vị

Giả sử trong **cùng định nghĩa** “sessions có crash / tổng sessions”, số liệu test giả:

| Phiên bản | Sessions | Sessions có crash | Tỷ lệ |
| --- | ---: | ---: | ---: |
| v200 baseline | 10.000 | 20 | **0,20%** |
| v201 rollout | 6.000 | 30 | **0,50%** |

Chênh lệch tuyệt đối = `0,50% − 0,20% = 0,30 điểm phần trăm`. Tăng tương đối = `(0,50 − 0,20)/0,20 = 150%`. Nếu guardrail đặt **không tăng quá 0,20 điểm phần trăm**, ví dụ này **vượt ngưỡng**; nhóm phải HOLD hoặc HALT theo mức độ và xác minh nguyên nhân. Không được nói “tăng 0,30% người dùng” nếu denominator đang là sessions.

Hai tập sample có thể khác device mix và thời gian; bảng tỷ lệ không tự chứng minh causality. Với lỗi nghiêm trọng cần điều tra crash group, device cohorts và release timeline, không chỉ dựa vào chênh lệch thô. Trong production, dùng phương pháp phân tích phù hợp và xem uncertainty khi quyết định mở rộng.

## 9. Feature flags và kill switch không phải staged rollout

### 9.1. Ba tầng điều khiển độc lập

```text
GOOGLE PLAY staged rollout
  Ai có thể NHẬN V201 binary?
        │
        ▼
APP FEATURE CONFIG / remote flags
  Người đã cài v201 được BẬT logic nào?
        │
        ▼
BACKEND capability/contract
  Server chấp nhận và xử lý request nào?
```

Đội phát triển có thể phát hành v201 cho 5% nhưng **tắt** tính năng giao diện sync mới bằng remote flag. Ngược lại khi staged rollout 100%, feature flag vẫn có thể chỉ bật cho 10% nhóm được chọn có kiểm soát. Hai tập **không phải một tỷ lệ duy nhất**, và người có v200 sẽ không thể chạy code mới chỉ vì server trả flag true.

### 9.2. Thiết kế flag theo khả năng đảo ngược

Ví dụ:

| Tính năng | Có thể tắt từ server? | Lưu ý |
| --- | --- | --- |
| Hiển thị badge sync kiểu mới | Có thể, nếu v201 chứa cả hai đường UI và fallback | Cần test Compose/state mapping khi đổi flag. |
| Retry policy mới của Worker | Có thể nếu code có hỗ trợ fallback an toàn và app nhận config | Worker offline dài ngày không nhận config ngay. |
| Room migration v7→v8 đã chạy trên máy | **Không thể “tắt ngược” để hoàn tác** chỉ bằng flag | Schema/data đã biến đổi; cần forward migration/data recovery. |
| Payload backend schema mới | Có thể dừng server feature nếu hỗ trợ v200/v201 | Không phá clients cũ, cần idempotency. |
| Security fix bắt buộc ở binary | Không nên tắt tùy tiện | Ưu tiên hotfix/mitigation theo severity. |

**Kill switch không phải phép đảo thời gian**. Nếu người dùng đã cài v201 và migration làm mất outbox, tắt feature mới sau đó không tự phục hồi op-008. Với thay đổi khó đảo ngược, cần test kỹ và quy trình giảm thiểu riêng trước production.

### 9.3. Một chính sách bật feature an toàn

```kotlin
package com.example.notes.release

data class RemoteCapability(
    val minVersionCode: Long,
    val featureEnabled: Boolean
)

fun canUseFastSync(
    installedVersionCode: Long,
    capability: RemoteCapability,
    accountAuthorized: Boolean,
    localOutboxSchemaSupported: Boolean
): Boolean =
    installedVersionCode >= capability.minVersionCode &&
    capability.featureEnabled &&
    accountAuthorized &&
    localOutboxSchemaSupported
```

Mã này chỉ là **predicate minh họa**. Quyết định backend xử lý dữ liệu vẫn phải được **kiểm tra quyền trên server**, không chỉ tin client báo `accountAuthorized=true`. Với dữ liệu offline, remote config có thể stale; fallback khi thiếu mạng phải an toàn và không làm mất dữ liệu. Đừng để flag quyết định xóa bản nháp/outbox mà không có transaction và idempotency domain.

### 9.4. Điều khiển phiên bản qua server cần backward compatibility

Một API server có thể kiểm tra header client version để tương thích, nhưng không dùng client-reported version như bằng chứng quyền truy cập. Trong khoảng rollout, backend có thể:

```text
v200 → request schema v1 → server hỗ trợ, ACK theo v1
v201 → request schema v1/v2 → server hỗ trợ, ACK theo version
v201 + fastSync=false → dùng đường retry cũ an toàn
v201 + fastSync=true  → chỉ dùng khi capability/authorization phù hợp
```

Nếu server deploy xóa schema v1 khi Play rollout mới 20%, phần lớn người dùng còn v200 có thể gặp lỗi ngay lập tức. **Một staged rollout tốt luôn phải có kế hoạch backend đa phiên bản** trong thời gian cập nhật, kể cả khi định full rollout “ngày mai”.

## 10. Khi phát hiện lỗi: HALT, giảm thiểu, forward-fix và tiếp tục

### 10.1. Điều gì xảy ra khi halt staged rollout?

Khi dùng hành động **halt** đúng chức năng của Play cho một staged rollout, mục tiêu là **ngăn việc phát hành tiếp cho người dùng chưa nằm trong phạm vi đã nhận bản theo cơ chế Play**. Tuy nhiên cần nhớ:

- Những người **đã cài v201 vẫn có v201** trên thiết bị.
- Halting không tự downgrade APK về v200, không xóa code v201, không hoàn tác migration Room.
- Một số thay đổi về tính đủ điều kiện/khả năng cập nhật có độ trễ tùy Google Play, thiết bị và lịch Play Store; phải kiểm tra **trạng thái thực**.
- Nếu người dùng đã thuộc cohort được Play chọn nhưng chưa cài, tác động chính xác của halt tùy cơ chế phân phối ở thời điểm đó. **Không hứa** rằng mọi máy chưa cài đều sẽ bị ngăn tức thời nếu chưa xác minh bằng tài liệu/hệ thống thực.
- Không xóa release notes hoặc lịch sử sự cố để “làm như chưa phát hành”.

**Halt = hạn chế mở rộng tác động trong tương lai; không phải rollback người đã cập nhật.** Với bản ghi chú offline của người dùng, cần giải pháp forward-fix và data recovery nếu lỗi đã làm thay đổi dữ liệu.

### 10.2. HOLD và HALT có hậu quả khác nhau

Giả sử production v201 đang ở 5% và nhóm thấy các phản hồi “màn sync chậm” nhưng chưa xác nhận:

- **HOLD:** không tăng 5%→20%; mức 5% đang hoạt động có thể vẫn tiếp tục phân phối trong phạm vi Play chọn. Phù hợp khi thiếu dữ liệu, chưa xác nhận sự cố cao.
- **HALT:** kích hoạt chức năng dừng staged rollout khi nghiêm trọng/vượt guardrail; giảm khả năng người mới tiếp nhận release lỗi theo cơ chế Play.

Nếu test xác nhận **mất op-008 sau Room migration**, cần **HALT ngay theo runbook**, không dùng HOLD thụ động rồi đợi thêm một ngày. Song song phải thông báo on-call/security/data owner và xem khả năng ngăn các thao tác gây hại ở backend.

### 10.3. Quy trình incident của v201

```text
Phát hiện tín hiệu lỗi (Play vitals / support / backend)
                    │
                    ▼
Phân loại severity: data loss, account leak, crash/ANR, UX
                    │
                    ├── Nghi lỗi nghiêm trọng có bằng chứng đáng tin
                    │         │
                    │         ▼
                    │    HALT staged rollout v201
                    │    + xác nhận console state
                    │    + mở incident/timeline
                    │         │
                    │         ▼
                    │    Bật mitigation server/feature flag nếu an toàn
                    │    + cô lập backend path nguy hiểm
                    │         │
                    │         ▼
                    │    Test recovery và phát hành v202 (versionCode mới)
                    │
                    └── Tín hiệu không nghiêm trọng, chưa đủ mẫu
                              │
                              ▼
                         HOLD ở mức hiện tại
                         + thêm bằng chứng/đo đúng cohort
                              │
                              ▼
                          GO hoặc HALT khi có kết luận
```

Mọi thao tác phải có người được cấp quyền. Khi backend mitigation có nguy cơ làm mất outbox hoặc gửi sai account, **không bật thử trên người dùng thật**; dùng fixture test và người phụ trách domain trước. Không cố “sửa nhanh” bằng cách xóa database local khi xảy ra migration lỗi.

### 10.4. Tại sao không đơn giản phát hành lại v200?

Android/Google Play có quy tắc nâng cấp gói và **versionCode**. Một ứng dụng đang cài v201 thông thường không tự được Play “hạ” về v200 bằng một release cũ có versionCode thấp hơn. Do đó:

1. Halt v201 để hạn chế tác động mới.
2. Giảm thiểu qua server/flags nếu có đường an toàn.
3. Sửa bug trong source, tăng versionCode lên **202** (ví dụ).
4. Test v200→v202 **và** v201→v202, kể cả database v8 đã được tạo, outbox đã xử lý một phần.
5. Upload và staged/triển khai hotfix theo policy, đo lại vitals/domain signals.
6. Đánh giá cần data repair/khôi phục từ server hoặc từ bản local còn bảo toàn, không giả định note mất có thể tự khôi phục.

**Forward-fix v202 không đồng nghĩa rollback schema về v7**. Nếu v201 đã migrate database sang v8, code v202 phải hiểu dữ liệu v8, không chỉ sửa từ source v200 và bỏ migration chain. Tránh bật `fallbackToDestructiveMigration()` chỉ để app khởi chạy.

### 10.5. Dừng bằng server không xóa binary đã cài

Nếu v201 có một feature flag an toàn như `fastSyncEnabled`, server có thể tắt tính năng cho những v201 **còn kết nối**. Nhưng với note offline:

- Thiết bị có thể không nhận được flag mới trước khi Worker chạy.
- Một transaction Room đã commit/migrate không tự undo.
- Người dùng có thể đã gửi request không idempotent; phải reconcile backend.
- Backend shutdown sai có thể gây retry storm và làm backlog tệ hơn.

Vì vậy cần **mặc định an toàn khi config stale/missing** nếu tính năng gây rủi ro; thiết kế kill switch và rollback domain **trước** release, không viết một remote flag khi sự cố đã lan rộng rồi giả định nó cứu được mọi người dùng.

### 10.6. Khi nào được tiếp tục release đã halt?

Tùy trạng thái và lựa chọn Play Console hiện hành, có thể có thao tác **resume/tiếp tục staged rollout** hoặc tạo một release khác. Không áp dụng máy móc “sửa backend xong thì resume” nếu binary v201 vẫn có lỗi có thể tái hiện offline. Cần:

- Xác minh root cause, affected versions/countries/devices và đã ngăn tái diễn chưa.
- Có bằng chứng test cho đường lỗi v201 trên dữ liệu cũ.
- Quyết định resume v201 hay phát hành v202 với owner/approver.
- Xác nhận Play Console thực sự cho phép action dự kiến trong trạng thái hiện tại.
- Theo dõi cohorts đã cài v201 và hậu quả dữ liệu ngay cả khi release mới đã mở.

**Không phát hành lại một binary lỗi chỉ vì metric crash trung bình trở về baseline** trong khi bug mất dữ liệu chưa được sửa.

## 11. Ra quyết định bằng dữ liệu có cấu trúc

Đội không cần viết phần mềm tự động bấm GO/HALT để dùng một **decision rule** minh bạch. Một hàm pure Kotlin có thể giúp kiểm unit tests cho quy tắc nội bộ; người được cấp quyền vẫn xác nhận số liệu và thao tác Play Console.

### 11.1. Định nghĩa số đo và trạng thái

```kotlin
// com.example.notes.release.RolloutDecision.kt
package com.example.notes.release

data class CountedSessionMetric(
    val sessions: Int,
    val sessionsWithCrash: Int
) {
    init {
        require(sessions > 0)
        require(sessionsWithCrash in 0..sessions)
    }

    val rate: Double
        get() = sessionsWithCrash.toDouble() / sessions
}

data class RolloutEvidence(
    val baseline: CountedSessionMetric,
    val candidate: CountedSessionMetric,
    val confirmedDataLoss: Boolean,
    val confirmedAccountScopeViolation: Boolean,
    val observationWindowComplete: Boolean,
    val samplesAcceptable: Boolean,
    val deviceCoverageAcceptable: Boolean,
    val onCallReady: Boolean,
    val unresolvedBlockingIncident: Boolean
)

enum class RolloutDecision { GO, HOLD, HALT }

// 0.002 của tỷ lệ = 0,20 điểm phần trăm.
private const val MAX_ABSOLUTE_CRASH_RATE_INCREASE = 0.002

fun decideRollout(e: RolloutEvidence): RolloutDecision {
    if (e.confirmedDataLoss || e.confirmedAccountScopeViolation) {
        return RolloutDecision.HALT
    }
    if (e.unresolvedBlockingIncident) {
        return RolloutDecision.HALT
    }
    if (!e.observationWindowComplete ||
        !e.samplesAcceptable ||
        !e.deviceCoverageAcceptable ||
        !e.onCallReady
    ) {
        return RolloutDecision.HOLD
    }

    val increase = e.candidate.rate - e.baseline.rate
    return if (increase > MAX_ABSOLUTE_CRASH_RATE_INCREASE) {
        RolloutDecision.HOLD
    } else {
        RolloutDecision.GO
    }
}
```

**Ranh giới của ví dụ:** đây là **quy tắc bài tập**, không phải code điều khiển Play API, không tự tính confidence interval, không biết metric Android vitals có trễ hay không và không thay incident judgment. Một spike crash có bằng chứng nghiêm trọng cũng có thể cần HALT dù function đang trả HOLD do rule đơn giản. Để dùng thực tế cần phân biệt severity của crash, chỉ số ANR, phân khúc thiết bị, support tickets và quyền phê duyệt. Không truyền count không đáng tin vào hàm rồi coi kết quả là quyết định tự động.

### 11.2. Unit test cho ranh giới GO/HOLD/HALT

```kotlin
// src/test/.../RolloutDecisionTest.kt
package com.example.notes.release

import org.junit.Assert.assertEquals
import org.junit.Test

class RolloutDecisionTest {
    private fun evidence(
        dataLoss: Boolean = false,
        windowReady: Boolean = true,
        coverageReady: Boolean = true
    ) = RolloutEvidence(
        baseline = CountedSessionMetric(10_000, 20),
        candidate = CountedSessionMetric(6_000, 30),
        confirmedDataLoss = dataLoss,
        confirmedAccountScopeViolation = false,
        observationWindowComplete = windowReady,
        samplesAcceptable = true,
        deviceCoverageAcceptable = coverageReady,
        onCallReady = true,
        unresolvedBlockingIncident = false
    )

    @Test fun crashIncreaseHoldsAtCurrentPercentage() {
        assertEquals(
            RolloutDecision.HOLD,
            decideRollout(evidence())
        )
    }

    @Test fun confirmedDataLossHaltsWithoutWaitingForWindow() {
        assertEquals(
            RolloutDecision.HALT,
            decideRollout(evidence(
                dataLoss = true,
                windowReady = false
            ))
        )
    }

    @Test fun missingDeviceCoverageHolds() {
        assertEquals(
            RolloutDecision.HOLD,
            decideRollout(evidence(coverageReady = false))
        )
    }

    @Test fun safeSignalsCanGo() {
        val safe = evidence().copy(
            candidate = CountedSessionMetric(6_000, 18)
        )
        assertEquals(
            RolloutDecision.GO,
            decideRollout(safe)
        )
    }
}
```

Đây là **JVM test thuần Kotlin/JUnit** cho chính sách giả định. Test `safeSignalsCanGo` so rate v201=18/6.000=0,30% với v200=20/10.000=0,20%, chênh **0,10 điểm phần trăm**, dưới guardrail ví dụ. Kết quả GO chỉ hợp lệ vì các booleans đầu vào được đặt true trong fixture, **không chứng minh** sản phẩm thật đã có đủ device coverage hoặc room migration safety.

### 11.3. Không áp dụng metric crash sai denominator

Hàm dùng **crash sessions / sessions**, còn Google Play Android vitals có metrics dựa vào **người dùng** theo định nghĩa riêng. Khi dùng số liệu thật:

- Không đưa “user-perceived crash rate 0,5%” vào trường `sessionsWithCrash` trừ khi đã có counts đúng loại.
- Không trộn 30 failures trên 6.000 API calls với 30 crashed sessions.
- Ghi các metric/guardrail riêng nếu denominator khác nhau.
- Đo đủ samples để so sánh; không tin 0/2 samples nghĩa crash rate 0% đáng tin.

Một bản release có thể GO theo một metric nhưng **HOLD** vì tỷ lệ sync failures; quyết định cuối phải kết hợp các gate, không “lấy trung bình” những metric khác đơn vị.

### 11.4. Bản ghi quyết định làm cho release có thể truy nguyên

```text
Release: com.example.notes v201
Track: production staged, selected countries: A+B+C
Prior: 5%; Proposed: 20%
Observation window: <UTC start/end>
Baseline crash-session rate: <source, count, definition>
V201 crash-session rate: <source, count, definition>
Android vitals: <link/version filter/lag>
Room migration: <confirmed incidents + coverage>
Outbox/account safety: <status>
Android API/device cohort coverage: <pass/partial>
Open incidents: <tickets>
Decision: GO / HOLD / HALT
Owner + approver + execution timestamp: <identifiers>
Play state after action: <confirmed value>
```

Không gửi dữ liệu nhạy cảm của note hoặc token trong record này. Thay các dấu `<...>` bằng giá trị có nguồn **khi triển khai**, và lưu ở kho có quyền phù hợp. Chỉ ghi `Decision=GO` **không chứng minh** nút Play thực sự đã được bấm hoặc release active; phải đối soát Console sau khi thao tác.

## 12. Thiết kế giám sát để phát hiện lỗi hiếm của app offline-first

### 12.1. Chia migration và đồng bộ thành từng mốc kỹ thuật

Đối với v201:

```text
v200 Room schema 7
    │
    ▼
V201_FIRST_LAUNCH (versionCode=201)
    │
    ▼
ROOM_MIGRATION_7_TO_8_STARTED
    │
    ├── ERROR: DATABASE_MIGRATION_FAILED
    │        → chặn mở rộng, xác định loại lỗi mà không dump DB
    │
    └── ROOM_MIGRATION_7_TO_8_COMMITTED
              │
              ▼
         OUTBOX_RECOVERY_CHECKED
              │
              ├── pending op-008 còn → WAITING_NETWORK
              │
              └── operation missing bất thường
                         → DATA_SAFETY_INCIDENT
```

Trong app thật **không nên log raw noteId/opId**. Nếu cần đối soát trên test fixture, mã op-008 là dữ liệu giả. Với telemetry người dùng, log event code, schema version, bucket của pending count và outcome; việc chứng minh một note thực bị mất cần quy trình bảo mật và hỗ trợ riêng.

**Dữ liệu telemetry không đầy đủ không có nghĩa không mất dữ liệu.** Một app bị crash trước khi upload event migration sẽ thiếu log. Cần dùng test fixture v200→v201, crash grouping, support và dữ liệu server hợp lệ để xác minh.

### 12.2. Điều gì có thể bị che bởi chỉ số tổng trung bình?

Giả sử ở 5% rollout:

| Nhóm | Sessions v201 giả | Crash sessions | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Android API mới | 5.800 | 12 | ~0,21% |
| Android API cũ | 200 | 18 | **9,00%** |
| **Tổng** | **6.000** | **30** | **0,50%** |

Nhìn tổng 0,50% mà không phân đoạn có thể bỏ lỡ lỗi cực nặng **chỉ ở Android API cũ**. Nhưng nhóm API cũ có 200 sessions, cần đối chiếu số mẫu/trend và crash stack để kết luận. Nếu stack cho thấy migration crash trên API thấp, **không tăng rollout** chỉ vì tổng của app vẫn dưới một threshold rộng.

### 12.3. Tần suất dùng app và người dùng lâu ngày mới mở lại

Một app ghi chú có người dùng:

- Mở mỗi ngày và nhận update nhanh.
- Chỉ mở vài lần mỗi tháng; Room migration chạy **muộn** sau khi bản v201 đã nằm trên máy lâu.
- Offline nhiều ngày, WorkManager retry chỉ khi có mạng.
- Dùng thiết bị cũ có dung lượng gần đầy.

Do đó ngay cả 5% rollout sau vài ngày **không bảo đảm đã quan sát đủ đường migration của database hiếm**, đặc biệt người dùng ít hoạt động chưa mở app mới. Khi release có thay đổi gây mất dữ liệu không đảo được, nên tăng độ phủ **bằng test fixtures đa dạng trước production**, không chờ rollout diện rộng tìm lỗi hiếm.

### 12.4. Backend queue health khi v200/v201 cùng chạy

Chỉ số server có thể theo:

- Retry rate phân theo request schema/client app version (không tin version để cấp quyền).
- Tỷ lệ HTTP 401 cần re-auth, 409 conflict, 429 rate limit, 5xx transient.
- Số operation idempotency replay hợp lệ so với duplicate commit bất thường.
- Độ trễ từ lần client báo save đến server ACK và Room lưu ACK (khi có telemetry hợp lệ).
- Số queue bị dừng vì WAITING_AUTH/WAITING_EDIT để phân biệt lỗi người dùng cần xử lý với lỗi mạng.
- Phân bố requests theo app version, country/API cohort khi dữ liệu đủ lớn và phù hợp privacy.

Nếu mới 1% v201 nhưng retry storm làm backend tăng 10 lần request và gây 5xx cho v200, **blast radius thực tế lớn hơn 1%** vì tài nguyên server dùng chung. Phạm vi staged rollout giới hạn **binary distribution**, không tự giới hạn mọi hậu quả ở backend.

### 12.5. Không dùng tỷ lệ rollout để suy ra tỷ lệ được expose feature

Nếu 20% người dùng đủ điều kiện có thể nhận v201, feature `fastSyncEnabled` mở cho 25% **trong nhóm v201 đã cài**, tỷ lệ tổng giả định của cả tập có thể khoảng `20% × 25% = 5%` chỉ **khi** có những điều kiện độc lập/phân bố cụ thể và tất cả đã cài. Trong đời thực hai phân bố có thể có điều kiện/lựa chọn khác, nên **5% không phải số đo**. Dùng số liệu feature exposure thực, không báo “chắc chắn 5% đang dùng fast sync”.

## 13. Ma trận kiểm thử và bằng chứng trước mỗi lần mở rộng

Một giai đoạn rollout không nên được đánh dấu GO chỉ vì app cài được trên máy release engineer. Cần kết hợp **kiểm thử tất định trong môi trường giả** với **telemetry thực** theo nhiều phiên bản, thiết bị và tình huống mạng.

### 13.1. Ma trận 30 ca

| ID | Thiết lập | Kết quả bắt buộc / cách diễn giải |
| --- | --- | --- |
| R01 | AAB v201 tạo từ trusted commit | SHA, versionCode, signing/Play upload đúng bản phát hành. |
| R02 | v201 đã upload nhưng còn review | **Chưa** đếm đó là “active rollout”; phân biệt review vs distribution. |
| R03 | Internal testing v201 trước production | Cài từ Play test track, kiểm đúng signer/ID/test data. |
| R04 | Room v7→v8 trên DB có 50.000 note giả | Giữ nguyên note/attachments/outbox, không destructive fallback. |
| R05 | v200 offline, op-008 pending; nâng v201 | Outbox tồn tại, localRev8/ackRev7 giữ nguyên. |
| R06 | v201 bật mạng, backend ACK revision 8 | Room ACK commit đúng, UI SYNCED sau commit. |
| R07 | HTTP timeout sau server commit | Retry idempotent, không tạo duplicate note. |
| R08 | HTTP 401 khi token hết hạn | Không retry vô hạn bằng token cũ; WAITING_AUTH đúng. |
| R09 | User logout A/login B khi O1 thuộc A | Không gửi O1 bằng token B; account scope được giữ. |
| R10 | HTTP 409 conflict | Giữ local edits, chờ resolution, không silently overwrite. |
| R11 | Android minSdk, database gần đầy | Migration lỗi phải bảo toàn DB cũ/không tự xóa. |
| R12 | Device API mới, background restrictions | WorkManager constraints và user-visible state đúng. |
| R13 | Tablet/foldable/orientation change | Compose state/dialog/nav không lẫn phiên, không mất draft. |
| R14 | Người dùng lâu ngày chưa mở app, rồi mở v201 | Migration/first-run được thử với dữ liệu có tuổi thọ lớn. |
| R15 | Backend đồng thời nhận v200/v201 | Cả hai contract hoạt động, server không bắt buộc schema v201 sớm. |
| R16 | Production staged 1% | Xác nhận track/countries/% đúng, không nhầm closed test. |
| R17 | Production staged 5% | Phân biệt 5% eligible selection với % sessions đã cài. |
| R18 | Country scope chỉ A | Không suy A+B+C cùng nhận v201; ghi rõ phạm vi Console thực. |
| R19 | API cũ ít mẫu nhưng crash nhiều | Không dùng tỷ lệ trung bình che lỗi nhóm nhỏ. |
| R20 | Telemetry mới có 2 sessions, 0 crashes | **INCONCLUSIVE**, không coi 0% là an toàn. |
| R21 | Dashboard vitals bị trễ | HOLD cho tới khi đủ cửa sổ/mẫu, nếu chưa có sự cố khẩn cấp. |
| R22 | Baseline v200 20/10.000, v201 30/6.000 crash sessions | Chênh 0,30 điểm %, vượt guardrail ví dụ 0,20. |
| R23 | Có một mất outbox sau upgrade được xác minh | **HALT** và incident ngay, không chờ tổng crash rate. |
| R24 | Có một account-scope violation | **HALT** và incident bảo mật ngay. |
| R25 | Giữ mức 5% vì thiếu dữ liệu | HOLD **không** tự ngăn người đã thuộc cohort nhận app. |
| R26 | Halt v201 khi 5% active | Không có auto-downgrade; tiếp tục hỗ trợ người đã cài. |
| R27 | Server tắt fastSync flag | Không khôi phục tự động Room transaction/migration đã chạy. |
| R28 | Phát hành hotfix v202 | Test cả đường v200→v202 và v201→v202. |
| R29 | v201 đã đủ điều kiện 100% trên Console | Không tuyên bố mọi máy đã cài/mở v201. |
| R30 | Telemetry có title/body/token trong event | **FAIL privacy**, ngăn chia sẻ; dùng enum/status an toàn. |

**Các phép thử độc lập khi cần tái lập dữ liệu**: ví dụ R05 và R06 có thể nối thành một kịch bản end-to-end có thứ tự, nhưng khi kiểm riêng phải khởi tạo lại fixture đã định. R23/R24 không phải phép thử cố tình gây sự cố với người dùng production; dùng môi trường giả và incident response theo quy trình nếu có báo cáo thật.

### 13.2. Test nâng cấp từ hai nhánh trạng thái

Một hotfix v202 phải thử **hai đường khác nhau**:

```text
Nhánh 1: v200 DB v7 + op-008 PENDING
     └── update trực tiếp v202
             └── Room migration path hợp lệ, op-008 còn

Nhánh 2: v200 → v201 DB v8 + op-008 PENDING/partially ACK
     └── update v202
             └── Không làm mất dữ liệu hoặc ACK trùng
```

Nếu chỉ thử v200→v202, có thể bỏ qua database **đã bị v201 biến đổi**. Nếu chỉ thử clean install v202, không kiểm được cả hai đường. Với lỗi migration làm mất dữ liệu từ trước, hotfix không thể hứa phục hồi tất cả note; cần nêu rõ trường hợp dữ liệu có/không có bản bền trên server.

### 13.3. Bằng chứng CI/release cần giữ

| Evidence | Cần để làm gì? | Rủi ro nếu thiếu |
| --- | --- | --- |
| AAB SHA-256 + versionCode + Git SHA | Xác nhận đúng binary v201. | Debug bằng binary khác. |
| JUnit/Compose test reports | Biết test pass/fail, assertion nào lỗi. | “Build xanh” che bỏ qua suite. |
| Room migration test report | Bảo toàn dữ liệu giữa schema v7/v8. | Migration silent data loss. |
| WorkManager/offline test report | Retry, account, idempotency. | Không biết outbox có hồi phục. |
| Play release history | % và country scope ở từng mốc. | Không phân biệt mức 5% và 20%. |
| Android vitals theo app version | Crash/ANR và device clusters. | Quyết định từ metric tổng sai. |
| Domain monitoring an toàn | Mất dữ liệu, sync failures, retries. | Lỗi nghiêm trọng không có crash bị bỏ qua. |
| Decision record GO/HOLD/HALT | Trách nhiệm và lý do tăng phạm vi. | Không thể audit vì sao mở rộng. |

Không đưa raw `notes.db`, ảnh ghi chú thật, logcat toàn bộ hay signing secrets vào release evidence chỉ để có cảm giác “đã lưu đủ”. Bằng chứng phải liên hệ tới run/attempt/versionCode, có quyền truy cập và retention phù hợp.

### 13.4. Kiểm tra metrics bằng bài thử chủ động

Trước khi vào staged production, chạy một **synthetic incident** trong môi trường test:

1. Fake backend trả HTTP 503 cho một operation thử.
2. WorkManager retry đúng policy; telemetry nhận mã `WORK_RETRYABLE_ERROR` mà **không chứa body**.
3. Fake Room migration ném lỗi có kiểm soát; test xác nhận không xóa DB và event `DATABASE_MIGRATION_FAILED` xuất hiện khi có thể ghi.
4. Gửi một fake incident tới kênh on-call (không phải incident production), đo đường escalation.
5. Thử thao tác quyền đọc Play release/dashboard bằng tài khoản có quyền phù hợp, **không halt một bản production thật chỉ để diễn tập**.

Nếu telemetry không thể phân biệt “chưa upload event vì offline” với “không có lỗi”, kế hoạch mở rộng chưa có bằng chứng đầy đủ. Đừng làm một staged rollout thật chỉ để thử monitoring chưa hoạt động.

### 13.5. Kiểm thử country/device coverage không phải “chọn tay user”

Country scope trên Play không đảm bảo tỷ lệ lựa chọn đồng đều theo thiết bị. Để đánh giá rủi ro thiết bị yếu:

- Tạo **device test matrix** có minSdk, API hiện hành, máy ít RAM/disk, nhiều kích thước màn.
- Chạy tests trước production và thu JUnit/benchmark an toàn.
- Sau production, quan sát Android vitals theo device/model/OS khi đủ mẫu.
- Không dùng “v201 đã được chọn 5%” để suy v201 đã chạy trên mọi nhóm API.
- Khi cần thử chính xác một hãng máy, dùng test lab/track được phép hoặc feature rollout riêng phù hợp, không cố gán người dùng cụ thể bằng staged %.

### 13.6. Bằng chứng nào mới đủ kết luận “không mất dữ liệu”?

Không thể chứng minh tuyệt đối **mọi dữ liệu của mọi người dùng** an toàn bằng một ngày không có crash. Cần kết hợp:

- Test migration với fixture đa phiên bản, có note chưa ACK và attachments.
- Transaction assertions trước/sau nâng cấp theo cùng note/account fake.
- Domain metrics phát hiện bất thường khi recover outbox.
- Khả năng khôi phục theo kiến trúc server backup/reconciliation.
- Báo cáo hỗ trợ đã xác minh, không thu nội dung riêng tư theo mặc định.

Khi xảy ra **một** trường hợp mất dữ liệu đã được xác minh, nên xử lý theo severity mà không đợi tỷ lệ thống kê đạt một ngưỡng tùy ý.

## 14. Sai lầm phổ biến khi chọn phạm vi phát hành từng phần

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Tuyên bố “5% = 5% tổng số tài khoản đã đăng ký”. | Tập Play đủ điều kiện không trùng toàn bộ account, active users hay devices. | Xác định eligibility/track/country, coi phép nhân là ước lượng. |
| Báo 6.000 người **đã cài** vì 5% × 120.000. | Được chọn có thể chưa tải, chưa cài, chưa mở. | Đo installs/active by version từ nguồn định nghĩa rõ. |
| Chọn tỷ lệ nhưng quên ghi country scope. | 5% của 72.000 khác 5% của 120.000. | Ghi country + track + version + % trong runbook. |
| Thử first-time app launch bằng production staged rollout như update. | Cơ chế staged cập nhật có điều kiện; app lần đầu có quy tắc khác. | Kiểm app eligibility/Play rules hiện hành. |
| Nhầm closed testing với 5% production. | Cohort test do danh sách/điều kiện tham gia xác định, không phải random production sample. | Dùng đúng track cho từng mục tiêu. |
| Nghĩ staged rollout gán chính xác user A vào v201. | Play chọn theo cơ chế của nó, không phải control per-account do app quyết. | Dùng testing track hoặc feature flag có phân quyền phù hợp. |
| Tin 1% chọn đều tất cả nhóm thiết bị. | Độ phủ thiết bị/country/người dùng không bảo đảm đồng nhất. | Test matrix và metric segmentation. |
| Dùng 1% ngắn hạn để chứng minh không có bug hiếm. | Mẫu nhỏ/ít active, độ trễ lớn. | Kiểm thử hướng đích, cửa sổ đủ, tính nghiêm trọng. |
| Lấy Android vitals tổng làm bằng chứng mọi nhóm API ổn. | Một nhóm API nhỏ có thể gặp crash 9%. | Lọc theo version/model/API, xem stack và sample. |
| So crash sessions của app với user-perceived rate của Play như cùng mẫu. | Denominator/collection khác. | Giữ đúng metric/nguồn và định nghĩa. |
| Nhầm 0,20 điểm phần trăm với tăng tương đối 0,20%. | Ngưỡng bị diễn giải sai 100 lần hoặc nhiều hơn. | Ghi cả tỷ lệ dạng fraction và điểm %. |
| Không ghi sample count, chỉ ghi 0% crash. | 0/2 sessions không có ý nghĩa đảm bảo. | Báo numerator/denominator và uncertainty. |
| Tăng % vì “không thấy lỗi sau 2 giờ”. | Metrics có thể trễ, migration chỉ xảy ra khi user mở app. | Đặt observation window và mẫu tối thiểu. |
| Tăng vào lúc không có on-call/owner. | Không có ai halt hoặc điều tra khi crash tăng. | Phân ca trực và quyền Play trước khi GO. |
| Đổi 5→20 nhưng ghi “cộng thêm 20%”. | Nhầm tỷ lệ tổng và tỷ lệ tăng thêm. | Mục tiêu **tổng** 20%, tăng dự kiến 15 điểm %. |
| Đồng thời đổi country scope và % rồi gán mọi thay đổi cho % | Đã đổi denominator/thiết bị/bối cảnh. | Ghi từng biến, so đúng cohort và thời điểm. |
| Nhầm HOLD với HALT. | Giữ 5% vẫn có thể tiếp tục phân phối trong cohort. | Dùng HALT khi cần ngăn mở rộng phân phối. |
| Tuyên bố halt đã gỡ v201 khỏi máy. | Người đã update vẫn cài v201. | Server mitigation/hotfix, theo dõi cohort đã cài. |
| Coi bản v200 được Play downgrade lên máy v201. | VersionCode/update rules không tự cho phép. | Phát hành forward-fix v202, test đường v201→v202. |
| Test v200→v202 mà quên v201→v202. | DB v8/state v201 có thể khác v200. | Test cả hai migration/update paths. |
| Nghĩ feature flag tắt sẽ rollback Room migration. | Schema đã thay đổi on-device; flag không undo. | Migration an toàn/forward repair theo domain. |
| Server chỉ giữ contract mới ngay ở 5%. | Người v200 còn nhiều có thể không sync. | Backend hỗ trợ song song v200/v201. |
| Nghĩ 1% app mới sẽ chỉ gây tải 1% backend. | Retry storm/cơ sở dùng chung ảnh hưởng người dùng cũ. | Monitor backend toàn hệ thống, thiết kế circuit breaker. |
| Tăng % khi sync failure tăng nhưng crash bình thường. | App có thể mất dữ liệu/trễ ACK mà không crash. | Domain signals về outbox/ACK/auth/conflict. |
| Log nội dung note/SQL args để đo data safety. | Làm lộ dữ liệu riêng tư trong telemetry. | Mã sự kiện, revision/count bucket, test fixture. |
| Dùng raw user ID cố định để ghép mọi report. | Liên kết hành vi lâu dài, tăng rủi ro PII. | Data minimization, báo cáo được phép, slot tạm nếu cần. |
| Thấy Play upload AAB thành công liền ghi rollout active. | Có thể còn review/đợi activation. | Kiểm trạng thái Play thực tế và thời gian mở phân phối. |
| App internal test ổn nên full production ngay dù có DB migration. | Nhóm test không bao phủ tất cả dữ liệu/thiết bị. | Staged plan/guardrails cùng targeted migration tests. |
| Bỏ `accountId` từ query/Worker để đồng bộ nhanh. | Có thể gửi note của tài khoản khác. | Bảo vệ account scope, HALT khi vi phạm. |
| Dùng `fallbackToDestructiveMigration()` để chữa lỗi nâng cấp. | Mất ghi chú chưa sync. | Migration có test dữ liệu cũ, không xóa DB. |
| Dùng một test Compose screenshot để chứng minh ACK bền. | UI có thể hiển thị sai dù backend/Room chưa commit. | Test Room+outbox+backend+UI theo từng tầng. |
| Khi halt, xóa release notes/metrics cho đỡ báo động. | Mất khả năng audit/điều tra. | Giữ incident timeline, provenance và evidence an toàn. |
| Mở full rollout rồi thôi theo dõi. | Người dùng ít mở app có thể gặp bug nhiều ngày sau. | Tiếp tục monitor theo version, device và hỗ trợ. |

### 14.1. Cây quyết định trước khi tăng staged %

```text
Release owner muốn tăng từ P hiện tại → P mục tiêu
       │
       ▼
Có data loss / account leak / security incident đã xác minh?
       │
       ├── CÓ → HALT + incident/mitigation
       └── KHÔNG
              │
              ▼
Các quality gates (Room, WorkManager, CI, backend) PASS?
       │
       ├── KHÔNG → HOLD/không phát hành, sửa hoặc test thêm
       └── CÓ
              │
              ▼
Đủ thời gian + samples + device/country coverage + telemetry?
       │
       ├── KHÔNG → HOLD, không tự coi chưa thấy lỗi là GO
       └── CÓ
              │
              ▼
Crash/ANR, sync/domain metrics trong budget?
       │
       ├── KHÔNG → HOLD/HALT theo severity và bằng chứng
       └── CÓ
              │
              ▼
On-call + quyền Play + approval sẵn sàng?
       │
       ├── KHÔNG → HOLD
       └── CÓ → GO; tăng %, xác nhận Console state, theo dõi
```

**Đây là sơ đồ nội bộ**, không phải thuật toán Google Play. Một trường hợp data loss hoặc scope violation đã được xác minh có thể cần dừng ngay trước khi mọi dashboard kịp cập nhật. Ngược lại dashboard có vài điểm bất thường chưa phân loại có thể yêu cầu HOLD và điều tra trước khi HALT.

### 14.2. Release hotfix vẫn phải có quality gate

Trong incident nghiêm trọng, tốc độ là quan trọng, nhưng không được loại bỏ hoàn toàn kiểm thử của bản v202:

- Xây fixture **đã bị v201 migrate** để test recovery.
- Xác minh contract backend, idempotency và account scope.
- Kiểm chứng AAB/Play signing/versionCode, không upload một APK debug.
- Có bước review tối thiểu bởi Android owner và release/on-call owner.
- Chọn phạm vi phát hành hotfix theo mức độ khẩn cấp, điều kiện Play và **bằng chứng sửa lỗi**; không mặc định hotfix nào cũng nên 100% hoặc 1%.
- Theo dõi dữ liệu bị ảnh hưởng **sau** hotfix và thông báo support khi cần.

**Nếu binary v201 đã làm mất note cục bộ không tồn tại trên server**, một hotfix có thể ngăn mất thêm dữ liệu nhưng không tự dựng lại nội dung đã mất. Tài liệu thông báo sự cố phải trung thực, không hứa khôi phục dữ liệu không còn bản sao.

### 14.3. Mẫu kết luận của một lần đánh giá

| Tình trạng | Viết kết luận phù hợp |
| --- | --- |
| Tỷ lệ crash v201 cao nhưng mới 2 sessions | “Chưa đủ dữ liệu; HOLD, tiếp tục test/quan sát.” |
| Mất outbox được tái hiện trên DB v7 | “Data-safety incident, HALT, sửa migration.” |
| 5% rollout, vitals ổn nhưng backend 5xx tăng cả v200 | “HOLD/HALT tùy mức nghiêm trọng; kiểm retry storm/backend.” |
| Tests pass, metrics đủ, on-call trực, không blocker | “GO có điều kiện tăng từ 5% lên 20%, xác nhận Console.” |
| Đã bấm halt nhưng v201 còn trên máy | “Phân phối mới được hạn chế; người đã cài cần mitigation/hotfix.” |
| V201 100% eligible, một số máy vẫn v200 | “Full rollout **không** đồng nghĩa tất cả đã cài v201.” |

## 15. Bài thực hành: chọn tỷ lệ và quyết định GO/HOLD/HALT cho v201

**Đề bài.** Bạn là release owner của ứng dụng sổ tay Android `com.example.notes`. Đội đang cập nhật production **versionCode 200 → 201** qua Google Play. Bản mới có Room migration v7→v8, thay policy retry WorkManager và trạng thái đồng bộ trên Compose. Backend cần phục vụ đồng thời v200/v201. Nhiệm vụ là **chọn phạm vi staged rollout và quyết định có nên mở rộng**, không chỉ trả lời tính phần trăm.

### 15.1. Dữ kiện chung của đề

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Tập người dùng **đủ điều kiện ước tính** | **120.000** |
| Thị trường A | **72.000** đủ điều kiện |
| Thị trường B | **30.000** đủ điều kiện |
| Thị trường C | **18.000** đủ điều kiện |
| Track sẽ thực hiện staged rollout | Production, bản **201** |
| Bản production cũ | VersionCode **200**, Room schema **v7** |
| Bản mới | VersionCode **201**, Room schema **v8** |
| Feature mới | UI trạng thái sync và WorkManager retry |
| Sample baseline crash sessions v200 | **20/10.000** sessions = **0,20%** |
| Ngưỡng crash nội bộ để xem xét HOLD | Tăng tuyệt đối **trên 0,20 điểm phần trăm** |
| Data loss/account-scope violation | **0 sự cố đã xác minh** là điều kiện bắt buộc để GO |
| Tài khoản/note fake để kiểm thử | `acct-A/note-42` |
| Trước upgrade | `localRevision=8`, `acknowledgedRevision=7`, `op-008=PENDING` |

**Các ca A–H là độc lập.** Trước mỗi ca, dùng lại dữ kiện chung, không mang trạng thái HALT/GO hoặc dữ liệu sau migration của ca trước sang ca sau nếu đề không nói rõ. Mọi con số là **fixture để học**, không phải số liệu Google Play thực tế. Các phép nhân % chỉ ước lượng quy mô **trong tập đủ điều kiện đã giả định**, không dự báo chính xác installs, active users hoặc crash incidents.

### 15.2. Ca A — Từ 1% lên 5% toàn bộ thị trường

Release v201 đã qua internal testing, không có blocker. Đội lên kế hoạch bước P1 ở **1%** production tại A+B+C, sau một cửa sổ đo hợp lệ sẽ đề xuất **5%** với **cùng country scope** và tập đủ điều kiện giả định chưa đổi.

**Câu hỏi:**

1. Tại 1%, quy mô người dùng thuộc tập được chọn **ước tính** là bao nhiêu?
2. Tại 5%, quy mô ước tính là bao nhiêu?
3. Mức tăng thêm từ 1%→5% là **bao nhiêu điểm phần trăm** và tương ứng khoảng bao nhiêu người?
4. Có thể khẳng định số người đã cài v201 tăng đúng bằng kết quả câu 3 không?
5. Ngoài không có crash, cần ít nhất ba điều kiện nào để phê duyệt 5%?
6. Ai cần có quyền/xác nhận khi thao tác tăng tỷ lệ trên Play?

### 15.3. Ca B — Chỉ mở thị trường A

Độc lập với A: đội quyết định v201 chỉ nhắm **thị trường A**, với tập đủ điều kiện ước tính **72.000**. Bản đầu 5%, sau đó muốn tăng lên **20%** cũng chỉ ở A.

**Câu hỏi:**

1. Ước tính quy mô ở A khi 5%?
2. Ước tính quy mô ở A khi 20%?
3. Ước tính số người **tăng thêm về phạm vi chọn** từ 5%→20%?
4. Nếu 20% áp dụng trên cả A+B+C thay vì chỉ A, quy mô ước tính là bao nhiêu?
5. Vì sao không được so 20% ở A với 5% toàn bộ mà không ghi scope?
6. Nếu bug chủ yếu xảy ra ở máy cũ thuộc thị trường C, chỉ thử A có đủ bằng chứng an toàn không?

### 15.4. Ca C — Crash tăng vượt ngưỡng nội bộ

Độc lập với A/B: sau một giai đoạn v201 ở **5% toàn bộ A+B+C**, app telemetry có số liệu cùng định nghĩa crash sessions:

```text
v200 baseline: 10.000 sessions, 20 sessions có crash
v201 staged:   6.000 sessions, 30 sessions có crash
Guardrail nội bộ: tăng tuyệt đối tối đa 0,20 điểm %
Không có data loss/account violation được xác minh trong ca.
Observation window: đã đủ, các kênh đo hoạt động.
```

**Câu hỏi:**

1. Crash-session rate của v200 và v201 là bao nhiêu?
2. Tăng tuyệt đối **bao nhiêu điểm phần trăm**?
3. Tăng tương đối bao nhiêu phần trăm so với v200?
4. Có đạt guardrail 0,20 điểm phần trăm không?
5. Quyết định phù hợp để tăng 5%→20% ngay là GO, HOLD hay HALT? Khi nào cần HALT?
6. Tại sao không được gọi hai tỷ lệ trên là user-perceived crash rate của Android vitals?

### 15.5. Ca D — Một nhóm thiết bị gặp lỗi nặng

Độc lập với A–C: trong 6.000 sessions v201 có 30 sessions crash, nhưng phân bố như sau:

| Nhóm | Sessions | Sessions crash |
| --- | ---: | ---: |
| Android API mới | **5.800** | **12** |
| Android API cũ | **200** | **18** |

**Câu hỏi:**

1. Tỷ lệ crash mỗi nhóm và tổng là bao nhiêu?
2. Vì sao nhìn tổng 0,50% chưa đủ để ra quyết định?
3. Có thể tuyên bố 9,00% là tác động nhân quả chắc chắn từ v201 không? Còn cần kiểm gì?
4. Khi chưa có coverage đủ cho API cũ, quyết định GO/HOLD/HALT nên cân nhắc thế nào?
5. Cần test cụ thể những rủi ro nào liên quan Room/WorkManager ở thiết bị API cũ?

### 15.6. Ca E — Room migration làm mất outbox

Độc lập với A–D: v201 ở 1% A+B+C. Một report của test support được **tái hiện có kiểm soát**: người dùng đã lưu offline `note-42`, trước update Room có `localRevision=8, ackRev=7, op-008=PENDING`. Sau update v201, `note-42` còn nhưng **op-008 biến mất**, không có backend ACK. Vitals crash vẫn bình thường.

**Câu hỏi:**

1. Có nên chờ đến 20% rollout để xem lỗi có phổ biến không?
2. Quyết định khẩn cấp với v201 là gì?
3. Tại sao 0% crash không có nghĩa bản này an toàn?
4. Halt có khôi phục op-008 cho người đã cài v201 không?
5. Nêu các nhóm bằng chứng cần giữ mà không thu nội dung ghi chú thật.
6. Cần sửa Room migration/test nào trước khi phát hành hotfix?

### 15.7. Ca F — Halt 5% và chuẩn bị hotfix v202

Độc lập với A–E: v201 đã **HALT** sau lỗi nghiêm trọng. Một phần người dùng đã cài v201 và đã có Room schema v8. Team sửa lỗi và chuẩn bị versionCode **202**.

**Câu hỏi:**

1. Sau HALT, mọi thiết bị đã cài v201 có tự trở lại v200 không?
2. Có nên tải lên lại AAB v200 với versionCode 200 để “đè” v201 không?
3. Cần kiểm **hai đường upgrade** nào trước hotfix?
4. Nếu v201 đã làm mất một note không có trên server, có thể hứa v202 luôn khôi phục được không?
5. Một kill switch `fastSyncEnabled=false` giúp gì, và không giúp gì?
6. Có thể coi rollout hotfix hoàn tất ngay sau khi Play chấp nhận AAB v202 không?

### 15.8. Ca G — Backend không tương thích với người dùng v200

Độc lập với A–F: production rollout v201 mới ở **5%**. Backend vừa cập nhật bắt buộc request schema v2, từ chối mọi payload schema v1 mà app v200 vẫn gửi. Dashboard cho thấy 5xx và lỗi đồng bộ tăng cả trên v200 lẫn v201.

**Câu hỏi:**

1. Vì sao blast radius có thể lớn hơn 5% dù chỉ 5% được phân phối v201?
2. Tối ưu phía client bằng WorkManager retry liên tục có sửa được backend contract không?
3. Phải khôi phục khả năng xử lý version nào và những đặc tính nào (auth/idempotency)?
4. Quyết định GO/HOLD/HALT của rollout v201 phụ thuộc điều gì, ngoài crash của v201?
5. Vì sao cần giữ compatibility window ngay cả khi mục tiêu 100% rollout trong tương lai?

### 15.9. Ca H — Phân biệt binary rollout và feature exposure

Độc lập với A–G: trong tập đủ điều kiện giả định 120.000, Play đã được đặt staged rollout **20%** cho v201. Một remote feature flag bật `fastSyncEnabled` cho **25% trong số người đã cài v201**. Một người báo “20% × 25% = 5%, nên chắc chắn 6.000 người đang dùng fast sync”.

**Câu hỏi:**

1. Theo phép nhân **thuần số học**, 20%×25%=bao nhiêu phần trăm?
2. Nếu mọi người được chọn đều cài v201 và feature sampling khớp giả định, quy mô **ước lượng lý tưởng** là bao nhiêu?
3. Vì sao khẳng định chắc chắn 6.000 người thực đang dùng fast sync là sai?
4. Nếu remote flag được tắt sau một lỗi, người dùng đang offline có nhận được ngay không?
5. Có thể dùng flag để hoàn tác migration Room v7→v8 không?
6. Những tầng backend/security nào vẫn phải kiểm tra dù client flag trả true?

### 15.10. Đáp án tự đối chiếu

| Ca | Kết luận mong đợi |
| --- | --- |
| A — 1% | `120.000×0,01 = 1.200` người **ước tính thuộc phạm vi chọn**, không phải installs. |
| A — 5% | `120.000×0,05 = 6.000`, tăng **4 điểm phần trăm** tương đương khoảng **4.800** người được chọn thêm trong mô hình ổn định. |
| A — GO | Chỉ tăng nếu quality gates, observation window/samples, crash/ANR, Room/outbox, backend/on-call và approval đều đạt. |
| B — A/5% | `72.000×0,05 = 3.600`. |
| B — A/20% | `72.000×0,20 = 14.400`; tăng **10.800** so với 5% ở A. |
| B — All/20% | `120.000×0,20 = 24.000`; country scope khác thì denominator khác. |
| B — Độ đại diện | Không chỉ thử A nếu risk có thể tập trung ở C/máy cũ; cần test có mục tiêu. |
| C — Rates | v200=`20/10.000=0,20%`; v201=`30/6.000=0,50%`. |
| C — Chênh lệch | `0,50−0,20=0,30 điểm %`; tăng tương đối `(0,50−0,20)/0,20=150%`. |
| C — Quyết định | Vượt guardrail 0,20 điểm %, **không GO lên 20%**; HOLD và điều tra, HALT nếu severity/nhóm ảnh hưởng đủ nghiêm trọng. |
| C — Đơn vị | Đây là crash **sessions**, không tự tương đương user-perceived crash rate của Play. |
| D — API mới | `12/5.800≈0,207%` (~0,21%). |
| D — API cũ | `18/200=9,00%`, tổng `30/6.000=0,50%`. |
| D — Quyết định | Không mở rộng khi API cũ có tín hiệu cao; điều tra stack/fixture/country sampling. Tỷ lệ thô không tự chứng minh causality. |
| E — Lỗi outbox | **HALT ngay** nếu đã xác minh data-safety incident, không đợi dashboard crash hay mở 20%. |
| E — Halt | Chỉ hạn chế phân phối mới; **không** tự khôi phục op-008 đã mất. |
| E — Sửa | Migration giữ outbox, test v7→v8 với pending op, Room transaction/ACK semantics; thu event/revision metadata an toàn. |
| F — Cài đặt | HALT **không downgrade** người đã cài v201. |
| F — Hotfix | VersionCode **202**, test cả **v200→v202** và **v201→v202** với DB v8 và outbox. |
| F — Phục hồi | Không hứa khôi phục dữ liệu không có bản sao; flag không undo Room migration; Play acceptance ≠ full distribution. |
| G — Hậu quả | Backend schema v1 bị bỏ khiến **v200** vẫn gặp lỗi; tác động vượt nhóm đang chạy v201. |
| G — Khắc phục | Hỗ trợ lại schema v1/v2, giữ auth/account scope, idempotency và monitoring; retry mù có thể tăng tải. |
| G — Quyết định | HOLD/HALT theo mức độ, không tăng nếu backend v200 bị hỏng; bảo đảm compatibility window. |
| H — Phép nhân | `0,20×0,25=0,05 = 5%` theo mô hình lý tưởng. |
| H — Quy mô lý tưởng | `120.000×0,05=6.000` **chỉ nếu giả định về cài đặt/exposure đều đúng**. |
| H — Thực tế | Có người chưa cài/chưa mở/offline, feature sampling/eligibility khác, không thể khẳng định 6.000 active users. |
| H — Flag/DB | Flag không đến ngay máy offline, không undo migration; server vẫn kiểm quyền, contract, idempotency. |

### 15.11. Checklist chọn phạm vi rollout cho Android app

1. **Track:** xác nhận release là **cập nhật production**, không nhầm internal/closed/open test.
2. **Binary:** AAB đã ký hợp lệ, đúng application ID/versionCode, checksum và CI run provenance.
3. **Country scope:** xác định quốc gia/vùng thực mà Console của app cho phép.
4. **Eligibility:** xem minSdk, device catalog, track precedence; không nhầm tất cả account với eligible users.
5. **Tỷ lệ mở đầu:** dựa trên hậu quả, khả năng phát hiện và số liệu thật; mức % ví dụ không bắt buộc.
6. **Không suy installs từ %:** phép nhân chỉ là ước lượng tập được chọn, không phải active users.
7. **Tests:** Compose/Room/WorkManager/API contracts và nâng cấp tại chỗ từ DB có outbox pending.
8. **Backend:** hỗ trợ đồng thời v200/v201 trong compatibility window, không ép schema mới quá sớm.
9. **Data safety:** không destructive migration, giữ revision/outbox, không gửi sai account.
10. **Observability:** Android vitals crash/ANR cùng domain sync/migration/account metrics được định nghĩa rõ.
11. **Privacy:** không xuất title/body/token/raw database để theo dõi rollout.
12. **Device matrix:** phủ minSdk, API mới, máy RAM thấp, tablet và network offline.
13. **Cửa sổ quan sát:** xét telemetry delay, sample count và người dùng ít mở app.
14. **Guardrail:** viết trước GO/HOLD/HALT, severity và ngưỡng điểm phần trăm đúng đơn vị.
15. **On-call:** người đủ quyền Play/Backend/Android trực ở thời điểm tăng tỷ lệ.
16. **Audit:** ghi % trước/sau, country scope, UTC timestamp, approver và trạng thái Console.
17. **HOLD:** biết giữ % không đồng nghĩa chặn phân phối tiếp trong cohort.
18. **HALT:** biết người đã cài không bị downgrade và cần mitigation/forward-fix.
19. **Hotfix:** test v200→v202 và v201→v202, không hứa phục hồi dữ liệu không còn bản sao.
20. **Sau 100%:** tiếp tục giám sát và hỗ trợ người dùng cài muộn/ít mở app.

### 15.12. Tài liệu tham khảo khi thao tác trên Google Play thật

- [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): nguyên tắc staged rollout, quản lý phạm vi và dừng/tiếp tục theo trạng thái Play.
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/): testing tracks, production releases, review và các quy tắc hiện hành.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): crash/ANR và tín hiệu trải nghiệm theo thiết bị.
- [Android Developers — App quality](https://developer.android.com/quality): chất lượng, tương thích và kiểm thử bản cập nhật.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): gói AAB, APK phân phối và device targeting.
- [Android Developers — Room migration](https://developer.android.com/training/data-storage/room/migrating-db-versions): bảo toàn database khi nâng cấp.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): retry, constraints và tính bền của tác vụ nền.
- [Android Developers — Test Compose UI](https://developer.android.com/develop/ui/compose/testing): xác minh trạng thái UI cho trường hợp đồng bộ.

**Kết luận:** chọn **phạm vi phát hành từng phần khi cập nhật ứng dụng** là chọn **giới hạn tác động có thể chấp nhận và bằng chứng cần có trước mỗi bước mở rộng**. Phần trăm rollout của Google Play không đồng nghĩa tỷ lệ đã cài hoặc số phiên hoạt động; country scope, thiết bị, track và thời gian người dùng mở app đều ảnh hưởng. Với ứng dụng Android offline-first, phải đặc biệt bảo vệ **Room migration, outbox WorkManager, account scope và tương thích v200/v201 cùng backend**. Hãy dùng **GO/HOLD/HALT** trên số liệu có định nghĩa rõ, xét cả Android vitals và data-safety signals, hiểu rằng **HALT không tự gỡ v201 khỏi người dùng đã cập nhật**, và chuẩn bị hotfix versionCode mới cùng đường khôi phục hợp lệ. Một rollout tốt không chỉ hoàn tất 100%; nó còn giữ dữ liệu của người dùng, giới hạn tổn thất khi có lỗi và có thể giải thích được **vì sao** từng lần tăng phạm vi được phê duyệt.
