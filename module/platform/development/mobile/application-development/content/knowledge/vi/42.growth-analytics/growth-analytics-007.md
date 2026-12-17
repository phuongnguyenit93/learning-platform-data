# So sánh cohort theo thời điểm cài đặt, kênh và phiên bản mà vẫn nhận diện sai lệch do thiếu consent hoặc cài lại

Hai nhóm người dùng có thể cùng cài một ứng dụng trong một tuần nhưng thể hiện tỷ lệ quay lại rất khác nhau. Nhóm tới từ tìm kiếm tự nhiên có thể mở ứng dụng đều hơn nhóm quảng cáo; bản phát hành mới có thể làm onboarding thuận tiện hơn; một chiến dịch có thể mang đến nhiều lượt cài nhưng ít người tiếp tục sử dụng. Tuy nhiên, các phép so sánh đó dễ **sai mẫu số và sai đơn vị phân tích**: một người cài lại tạo thêm `first_open`, người không cho phép analytics không có event quay lại, một thiết bị đổi phiên bản sau D0, dữ liệu attribution đến trễ và các kênh có cơ cấu thiết bị khác nhau.

Bài học thuộc chương **Đo tăng trưởng di động** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời xem xét giải pháp đa nền tảng. Đề bài trực tiếp là **“So sánh cohort theo thời điểm cài đặt, kênh và phiên bản mà vẫn nhận diện sai lệch do thiếu consent hoặc cài lại”**.

> **Nguyên tắc:** trước khi nói “cohort A giữ chân người dùng tốt hơn B”, phải chỉ rõ **cohort vào bằng sự kiện gì, ở ngày nào và múi giờ nào, theo kênh nào, phiên bản nào, đếm người/tài khoản/thiết bị/lượt cài nào, D7 đã đủ thời gian quan sát chưa, bao nhiêu trường hợp thiếu consent, và cài lại có tạo bản ghi mới không**. Một tỷ lệ tính đúng số học vẫn có thể không đại diện toàn bộ người cài.

Tất cả tên ứng dụng, mã cohort, dates, lượng cài, số người quay lại, consent coverage, các phép gán kênh và tỷ lệ trong bài đều là **dữ liệu tổng hợp phục vụ học tập (synthetic)**, không lấy từ tài khoản hay người dùng thực. Mã SQL/Kotlin/Swift và checklist là **mẫu chưa thực thi**. Cách cung cấp attribution, consent, install referrer và dữ liệu tổng hợp trên Android/iOS thay đổi theo SDK, store, quyền người dùng và chính sách áp dụng; khi triển khai cần kiểm phiên bản tài liệu và hợp đồng dữ liệu đang dùng, không mặc định mọi nguồn có cùng mức chi tiết.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích **cohort theo thời điểm cài đặt** và phân biệt với cohort theo đăng ký tài khoản, first launch, first meaningful action hoặc feature exposure.
2. Khai báo metric hợp lệ cho **D0/D1/D7/D30 retention**, cohort size, active users, conversion và mẫu số.
3. Phân biệt **cài ứng dụng, first open, install episode, app instance, device, account và con người**; biết khi nào một phép nối định danh được phép hoặc không thể làm.
4. Hiểu mức độ tin cậy khác nhau của **paid/organic attribution, install referrer, campaign deep link, store reporting và tổng hợp riêng tư của iOS**.
5. So sánh các cohort theo **install day × acquisition channel × initial app build**, không gán nhầm một lần upgrade thành một lượt cài mới.
6. Kiểm **maturity/censoring**: không tính D7 của cohort chưa đến ngày D7 hoặc chưa qua data watermark.
7. Tính riêng **observed consented retention**, **consent coverage** và các **khoảng giới hạn** khi người không consent không được quan sát.
8. Nhận diện **selection bias, missing-not-at-random (MNAR), survivor bias, device mix, channel mix, Simpson's paradox và attribution delay**.
9. Xử lý sự kiện **reinstall, restore, account switch, multiple devices, deleted data, limited tracking và source unknown** mà không dùng fingerprinting để cố nhận diện.
10. Thiết kế event schema/pipeline trên Android và iOS với consent gating, deletion, pseudonymous identifiers có giới hạn và privacy-by-design.
11. Xây mẫu truy vấn SQL, mã kiểm định và test matrix để tránh duplicate, wrong denominator, cohort leakage và retention inflation.
12. Trình bày quyết định phát triển sản phẩm dựa trên bằng chứng, kèm mức không chắc chắn và quyền riêng tư.

## 2. Tình huống xuyên suốt: “Nhật ký hiện trường”

**Nhật ký hiện trường** cho kỹ thuật viên tạo ghi chú, gắn ảnh, dùng ngoại tuyến rồi đồng bộ lên máy chủ. Đội sản phẩm thử cải thiện onboarding và danh sách ghi chú, chạy một số chiến dịch tìm người dùng. Cần so **quay lại D7** theo ngày cài, kênh và phiên bản; đồng thời bảo đảm phân tích không làm lộ nội dung ghi chú, vị trí công trường hoặc danh tính người dùng.

### 2.1. Nhận diện ứng dụng và bản phát hành

| Thành phần | Android | iOS |
|---|---|---|
| Package/bundle giả định | `com.example.fieldjournal` | `com.example.fieldjournal.ios` |
| Bản nền V0 | Version `4.6.0`, `versionCode=460100` | Version `4.6.0`, build `46010` |
| Bản mới V1 | Version `4.7.0`, `versionCode=470100` | Version `4.7.0`, build `47010` |
| Cohort study ID | `COH-207` | Khi không ghi nền tảng, ví dụ số học bên dưới **chỉ minh họa Android** |
| Hoạt động có ích | `notes_opened` hoặc `draft_saved` theo contract | Có thể dùng semantic chung, nhưng kiểm SDK/consent riêng |
| Measurement window | UTC calendar day | Cùng quy ước nếu muốn so aggregate, nhưng giữ platform riêng |

Không lấy một marketing version chung là bằng chứng hai OS có cùng binary, cùng ngày phát hành hoặc cùng privacy coverage. **Cohort gốc theo install build** khác **build đang chạy khi user quay lại**.

### 2.2. Bảng dữ liệu cohort chính — fixture `COH-207`

Các hàng sau là **bốn nhóm độc lập theo ngày cài × kênh**, đều thuộc Android trong bài toán tính toán cơ bản; không cộng các nhóm ngày khác nhau để giả một thí nghiệm randomized. `Total installs` là tổng installation episodes theo **nguồn tổng hợp giả định** đã đủ độ tin cậy trong fixture, còn `Consented installs` là số episodes quan sát hợp lệ qua analytics. `D7 observed returns` chỉ nằm trong nhóm consented; **chưa có sự kiện của nhóm không consent**.

| Install day (UTC) | Channel được báo | Initial build | Total installs | Consented installs | D7 returns trong consented |
|---|---|---|---:|---:|---:|
| 2030-03-01 | Organic | Android V0/460100 | 1.000 | 800 | 320 |
| 2030-03-01 | Paid Search | Android V0/460100 | 600 | 300 | 150 |
| 2030-03-08 | Organic | Android V1/470100 | 1.200 | 960 | 384 |
| 2030-03-08 | Paid Social | Android V1/470100 | 800 | 320 | 192 |

**Giả định để tính:** số total installs là một aggregate theo cùng định nghĩa installation episodes, cùng eligibility và cửa sổ, có thể được dùng như mẫu số tham chiếu **trong bài tập**. Trong thực tế, store installs và app first-open thường **không hoàn toàn đồng nhất**; nếu không chứng minh mapping, không thay thế mẫu số hoặc tự nối user-level.

### 2.3. Quy ước D7 và thời điểm dữ liệu

Ta định nghĩa **D7 calendar retention**: một installation episode vào ngày D0 UTC được coi có D7 return khi xuất hiện **ít nhất một event `meaningful_active` hợp lệ trong toàn bộ ngày UTC thứ bảy tiếp theo**:

```text
Cohort: installed/first eligible open on 2030-03-01 UTC
D0 window: [2030-03-01 00:00, 2030-03-02 00:00) UTC
D1 window: [2030-03-02 00:00, 2030-03-03 00:00) UTC
D7 window: [2030-03-08 00:00, 2030-03-09 00:00) UTC

Cohort: installed/first eligible open on 2030-03-08 UTC
D7 window: [2030-03-15 00:00, 2030-03-16 00:00) UTC

Dashboard as-of: 2030-03-17 12:00 UTC (hypothetical)
Validated event watermark: 2030-03-16 00:00 UTC
```

Hai D7 windows đều kết thúc **không muộn hơn watermark**, nên dữ liệu **được coi mature theo giả định fixture**. Không tính D30 trong cùng as-of vì D30 của cohort 2030-03-08 còn ở tương lai. Một metric **rolling 7×24 giờ** sau install timestamp không tương đương D7 calendar day; nếu dùng phải đặt tên, điểm đầu/cuối và công thức khác.

### 2.4. Tại sao đây không phải một thí nghiệm chứng minh V1 hiệu quả?

Ngày 01/03 là V0 và 08/03 là V1, **đồng thời kênh trả phí cũng đổi từ Paid Search sang Paid Social**. Bởi vậy version và thời gian/kênh có thể bị **confounded**; từ bốn hàng trên không thể kết luận mã V1 làm tăng retention. Các nhóm có thể khác:

- Điều kiện thời tiết/công việc trong tuần; thứ/ngày nghỉ.
- Cơ cấu máy Android, RAM, OS, mạng và khu vực.
- Tính chất quảng cáo, chất lượng traffic, fake installs, user intent.
- Bản backend/feature flag đang active.
- Người dùng cài lại sau khi lỗi, hoặc đăng nhập trên hai thiết bị.
- Consent opt-in khác nhau; missing not random.

Các phép tính ở đây **mô tả quan sát hợp lệ dưới giả định**; muốn đánh giá tác động của version cần cohort comparability, design có đối chứng, hoặc nghiên cứu nhân quả riêng.

## 3. “Cohort” là một quy tắc gán, không phải một màu trên biểu đồ

### 3.1. Định nghĩa formal của cohort

Một cohort là tập đơn vị thỏa **điều kiện vào nhóm** trong khoảng thời gian cụ thể, kèm các nhãn bất biến tại thời điểm vào nhóm. Ví dụ:

```text
cohort_key = (
  platform="android",
  install_day_utc="2030-03-01",
  attribution_channel="organic",
  initial_build="460100",
  install_episode_definition="first_open_episode_v1"
)

retention_metric = (
  activity_definition="meaningful_active_v1",
  day_offset=7,
  timezone="UTC",
  dedupe_unit="eligible_install_episode",
  observation_watermark="2030-03-16T00:00:00Z"
)
```

Nếu thay `meaningful_active` từ “mở app” sang “lưu note” giữa W0/W1, phải đặt metric version mới; không so như thể cùng định nghĩa.

### 3.2. Ba trục phân nhóm đang được yêu cầu

| Trục | Giá trị thường thấy | Rủi ro |
|---|---|---|
| **Thời điểm cài** | Ngày/tuần đầu tiên đủ điều kiện | Đến D7 chưa đủ thời gian; timezone và import lag |
| **Kênh thu hút** | Organic, Paid Search, Paid Social, Referral, Unknown | Attribution không quan sát được, last-click bias, source delay |
| **Phiên bản** | Initial Android versionCode/iOS build | Upgrade trong D1–D7, store/phased rollout, trộn binary |

Có thể thêm geography/device/OS/consent state khi được phép và n đủ lớn, nhưng càng phân đoạn sâu càng tăng nguy cơ bucket nhỏ và **privacy re-identification**.

### 3.3. Cohort theo first open khác cohort theo download

Một người tải app ngày 01/03, nhưng lần đầu mở ngày 03/03:

- **Store acquisition/download cohort**: 01/03 theo nguồn store, nếu store thực sự có record cùng semantic.
- **First-open cohort**: 03/03 theo SDK/app instrumentation.
- **Account-created cohort**: ngày signup nếu họ tạo account.
- **Activated cohort**: ngày thực hiện hành động giá trị đầu tiên (ví dụ lưu note).

Không lấy 01/03 làm D0 rồi dùng first-open events từ 03/03 như thể user có cơ hội return từ D1 với app đã mở. Mỗi lựa chọn phục vụ câu hỏi khác nhau. Khi analytics chỉ nhìn thấy `first_open`, đặt tên **first-observed-app-open cohort**, không khẳng định đo chính xác ngày OS cài ứng dụng.

### 3.4. Metric retention thường dùng

- **D1/D7/D30 calendar-day retention:** active trong ngày thứ 1/7/30 sau D0.
- **Rolling 7-day retention:** có hoạt động trong khoảng 7 ngày sau D0; cần nêu có gồm D0 hay không.
- **Unbounded retention:** quay lại vào D7 hoặc bất cứ ngày nào sau D7, khác day-exact.
- **Week-N retention:** weekly buckets, không tương đương D7.
- **Activation rate:** hoàn thành hành động đầu tiên trong một horizon, không phải retention.
- **Churn/inactivity:** không có activity quan sát được theo definition, **không luôn đồng nghĩa đã uninstall**.
- **Survival/time-to-event:** xử lý thời gian tới lần quay lại, censoring; cách khác tỷ lệ D7 đơn giản.

Không chọn metric có tỷ lệ đẹp nhất để chứng minh một campaign; chọn trước trong measurement plan, ghi semantics và mục tiêu.

## 4. Install, app instance, account và reinstall: bốn tầng không được tráo

### 4.1. Đơn vị thống kê khác nhau

| Đơn vị | Định nghĩa thực hành | Có thể trùng với |
|---|---|---|
| Store install/download aggregate | Số cài theo nghĩa provider | First open hoặc reinstall **không 1:1** |
| First-open event | App/SDK ghi lần mở đầu theo state SDK | Một user có thể tạo nhiều lần |
| Install episode | Giai đoạn cài/sử dụng liên tục theo policy | Có thể reset sau gỡ/cài lại |
| App-instance identifier | ID của một app install/SDK instance nếu được phép | Thay đổi khi reinstall/reset |
| Device | Thiết bị vật lý/logical | Có thể nhiều app instances/accounts |
| Account | Tài khoản đã xác thực | Có thể dùng nhiều thiết bị |
| Person | Con người thực | Không được đo chính xác mặc định qua device/account |

Một `app_instance_id` không phải ID vĩnh viễn của thiết bị/người. **Không dùng device fingerprint để nối người đã từ chối consent qua các lần cài lại.** Định nghĩa dedupe phải tuân policy, authorization và sự cho phép; nếu thiếu liên kết hợp lệ, công bố uncertainty.

### 4.2. Cài lại có thể tạo thêm first open

Fixture độc lập `REINSTALL-207` (không cộng vào bảng COH-207):

```text
Observed first_open events in one week: 1,000

960 events linked to consenting, signed-in accounts:
  900 first observed events for 900 distinct eligible accounts
   60 additional events from reinstall on already-observed accounts

40 anonymous first_open events:
  no permitted reliable link to an existing account/person

Total events: 900 + 60 + 40 = 1,000
Known distinct authenticated accounts: 900
Anonymous events: 40, not deduplicable as people
```

Khi metric là **count of first-open events**, kết quả 1.000. Khi metric là **distinct known accounts**, kết quả 900 trong tập account-linked, **không được cộng thêm 40 rồi tuyên bố 940 người duy nhất**: anonymous có thể trùng người đã có account hoặc trùng lẫn nhau, và một account không nhất thiết tương ứng một người. Kể cả có authentication, nhiều thiết bị/tài khoản chia sẻ vẫn làm **số người thật** không biết chính xác.

### 4.3. Reinstall không mặc định là người mới hay quay lại

Tùy câu hỏi, reinstall có thể:

1. Là **new install episode** dùng để phân tích chất lượng onboarding sau cài.
2. Là **return của existing account** dùng để xem retention account-level, nếu có liên kết và consent phù hợp.
3. Là **reacquisition/reattribution** trong hệ thống marketing nếu provider và policy cho phép.
4. Là **không thể liên kết** nếu anonymous hoặc đã thu hồi consent.

Không đồng thời gán một reinstall vào cả “new users” và “returning users” trong cùng metric trừ khi định nghĩa hai KPIs độc lập. Nên có `episode_id` cho install-level và `account_id` (khi hợp pháp) cho account-level, nhưng không được xuất raw account ID lên metrics phổ thông.

### 4.4. iOS Keychain, Android backup và khôi phục app không phải nguồn nhận diện bất biến

Sự tồn tại của một token trong Keychain/backup hoặc Android restore có thể khác nhau theo OS, policy, configuration, app signing và thao tác người dùng. **Không lợi dụng persistence của Keychain/backup để theo dõi một người đã từ chối consent**. Restore có thể giữ một số dữ liệu nhưng không bảo đảm một app instance ID còn hay mất; cần làm rõ trong test và analytics contract, không tự lấy “first install” từ dữ liệu restore mà không có bằng chứng.

### 4.5. Thiết bị đổi tài khoản

Nếu device `D-125` dùng account A ngày D0, rồi login B ngày D5:

- **Install-level cohort** có thể giữ một episode nếu identifier được phép.
- **Account-level cohort** của A và B cần định nghĩa riêng, tách auth/session epochs.
- Event của B không được tự gán là retention của A.
- Không upload event account A sau logout dưới session B.
- Nếu một event không rõ owner, ghi `OWNER_UNKNOWN` và exclude/quarantine theo policy.

Đây vừa là **vấn đề data correctness** vừa là **ranh giới bảo mật**, không chỉ kỹ thuật thống kê.

## 5. Tính retention đúng mẫu số trong nhóm có consent

### 5.1. Phép tính cơ bản

Với một cohort đủ D7 và **đơn vị dedupe giữ nguyên**, định nghĩa:

\[
R_{7,\mathrm{obs}}
=\frac{\text{số episode có consent và ít nhất một meaningful activity hợp lệ ở D7}}
{\text{số episode thuộc cohort có consent đủ điều kiện quan sát}}
\times100\%.
\]

Đồng thời:

\[
C=\frac{\text{số episode có consent trong cohort}}
{\text{tổng episodes cùng cohort theo nguồn tham chiếu tương thích}}\times100\%.
\]

**Không gọi `R7_obs` là retention của toàn bộ install population khi còn người không consent**. Một giá trị 60% trong mẫu chỉ đại diện **quan sát được trong nhóm consent**, trừ khi có luận cứ thống kê mạnh khác.

### 5.2. Tính trên cả bốn cohort `COH-207`

| Ngày/kênh | Consent coverage | Observed D7 retention trong consented | Non-consented installs |
|---|---:|---:|---:|
| 01/03 Organic | 800/1.000 = **80%** | 320/800 = **40%** | 200 |
| 01/03 Paid Search | 300/600 = **50%** | 150/300 = **50%** | 300 |
| 08/03 Organic | 960/1.200 = **80%** | 384/960 = **40%** | 240 |
| 08/03 Paid Social | 320/800 = **40%** | 192/320 = **60%** | 480 |

Điều thú vị là Paid Social có observed D7 retention **60%**, cao hơn Organic **40%** trong ngày 08/03, nhưng consent coverage chỉ **40%** so với Organic **80%**. Người đồng ý analytics có thể có mức độ gắn bó, loại thiết bị hoặc hoàn cảnh khác người không đồng ý. **Không thể kết luận Paid Social giữ chân toàn bộ người cài tốt hơn** chỉ từ chênh 20 điểm phần trăm của mẫu.

### 5.3. So sánh cùng ngày trước khi so xuyên version

Ngày 01/03, Paid Search 50% so Organic 40% observed; cùng ngày nhưng **khác consent coverage và channel intent**. Ngày 08/03, Paid Social 60% so Organic 40%; kênh paid cũng khác Paid Search ngày 01/03. So V0 Organic 40% và V1 Organic 40% cũng chưa đủ kết luận “version không có tác dụng”: có thay đổi thời điểm cài, device mix, exposure và privacy selection.

Một báo cáo đúng nên ghi:

> Trong bộ dữ liệu giả định, **among consented installation episodes**, D7 retention của Organic bằng 40% ở cả hai ngày; Paid Search ngày 01/03 là 50%, Paid Social ngày 08/03 là 60%. Consent coverage dao động 40–80%, nên **chưa xác định retention toàn bộ người cài hoặc tác động nhân quả của version/channel**.

### 5.4. Tỷ lệ gộp cần trọng số mẫu thật

Nếu hỏi **observed D7 retention trên tất cả consented episodes** của bảng:

- Consented = `800+300+960+320=2.380` episodes.
- Observed D7 returns = `320+150+384+192=1.046`.

\[
R_{7,\mathrm{obs,pooled}}=\frac{1046}{2380}\times100\%
\approx43{,}95\%.
\]

Không lấy trung bình đơn giản `(40+50+40+60)/4=47,5%` để gọi đó là pooled retention: bốn cohort có mẫu số khác nhau. Tỷ lệ gộp **43,95%** chỉ mô tả consenting episodes được gộp, **không** là toàn bộ người cài và có thể che chênh lệch giữa kênh.

### 5.5. Cohort size phải cùng đơn vị với người “return”

Nếu denominator là **1.000 install episodes**, numerator phải là số **install episodes distinct** có hoạt động D7, không phải 1.300 `app_open` events từ 200 heavy users. Nếu denominator là **known distinct accounts**, numerator là **accounts** hoạt động trở lại (với auth/consent hợp lệ), không lấy install events.

Một người mở ứng dụng năm lần vào D7 **đóng góp 1 return** cho D7 episode-level retention; còn DAU/session frequency lại là metric khác.

### 5.6. D0 activity và activation không được gọi D7

Nếu 800 consenting installers có 600 lần mở ứng dụng trong D0 và 320 episodes quay lại ở D7:

- D0 activation theo mục tiêu mở app có thể là `600/800=75%` nếu contract dùng completed installs và first-open phù hợp.
- D7 retention là `320/800=40%`.
- Không chia 320/600=53,33% rồi gọi retention của **cùng install cohort ban đầu**, trừ khi định nghĩa cohort **activated-on-D0** khác được công bố rõ.

Một người không mở app ngay D0 vẫn có thể mở ở D7 tùy event definition/source; phải dùng thực tế sự kiện thay vì suy họ không thể quay lại.

## 6. Thiếu consent: lựa chọn mẫu không phải ngẫu nhiên

### 6.1. Nhìn rõ ba câu hỏi riêng

1. **Ai đủ điều kiện trong population?** Có dữ liệu tổng hợp installs đáng tin và tương thích không?
2. **Ai được quan sát?** Người/episode đã có consent phù hợp tại thời điểm thu sự kiện nào?
3. **Ai thực sự quay lại?** Trong nhóm quan sát được có D7 event hợp lệ không? Với nhóm không quan sát, câu trả lời là **UNKNOWN**, không phải `FALSE`.

Chỉ một dòng `consent_status = FALSE` không đủ suy người đó không mở app; **không thu được dữ liệu** không tương đương **không xảy ra hành vi**.

### 6.2. Missingness mechanisms

| Kiểu thiếu | Ý tưởng | Rủi ro |
|---|---|---|
| **MCAR** (missing completely at random) | Khả năng thiếu độc lập với hành vi/covariates | Hiếm khi được khẳng định dễ dàng |
| **MAR** (missing at random, có điều kiện) | Sau khi điều kiện hóa trên các covariates quan sát hợp lệ, khả năng thiếu không phụ thuộc outcome | Cần overlap/positivity và mô hình đúng |
| **MNAR** (missing not at random) | Việc thiếu còn liên quan outcome chưa thấy hoặc yếu tố không quan sát được | Không thể sửa đáng tin chỉ bằng reweight đơn giản |

Người chịu khó cấu hình privacy, khu vực có quy định riêng, trình độ số, loại thiết bị và mức độ gắn bó có thể ảnh hưởng đồng thời **consent** và **retention**. Không có chứng cứ randomization thì **không mặc định nhóm consented đại diện toàn bộ installers**.

### 6.3. Một biểu đồ có thể đảo chiều chỉ vì consent

Ở ngày 08/03:

```text
Organic:
  all = 1200
  consented = 960 (80%)
  observed retained among consented = 384 (40%)

Paid Social:
  all = 800
  consented = 320 (40%)
  observed retained among consented = 192 (60%)
```

Giả sử nhóm không consent của Paid Social hầu hết bỏ app nhưng nhóm không consent của Organic hoạt động nhiều — hoặc ngược lại. **Cả hai tình huống có thể phù hợp với bảng đã quan sát**, bởi bảng không có sự kiện D7 cho người từ chối. Kết luận “Paid Social tốt hơn 20pp” chỉ có giá trị **trong consenting sample**.

### 6.4. Worst-case bounds khi có tổng hợp installs tương thích

Giả định mạnh nhưng rõ ràng của fixture:

- `N` tổng episodes đáng tin, cùng eligibility/channel/install date với nhóm consented.
- `n` consenting episodes là một tập con không trùng của `N`.
- `r` trong `n` có D7 event, dữ liệu chính xác/dedupe đúng.
- Không biết số return trong `N−n` episodes còn lại; mỗi episode chỉ đếm return 0 hoặc 1.

Khi đó, tỷ lệ D7 của **tổng cohort** bị giới hạn theo logic:

\[
R_{\min}=\frac{r}{N},\qquad
R_{\max}=\frac{r+(N-n)}{N}.
\]

Đây là **logical bounds**, không phải confidence interval theo xác suất và không phải ước lượng trung tâm. Bounds **không hợp lệ** nếu số N từ store là downloads còn n từ SDK là app opens khác đơn vị hoặc channel attribution không nối được với cùng population.

### 6.5. Tính bounds cho từng hàng

| Cohort | Lower bound toàn cohort | Upper bound toàn cohort | Khoảng có thể |
|---|---:|---:|---|
| 01/03 Organic | 320/1.000 = **32%** | (320+200)/1.000 = **52%** | 32–52% |
| 01/03 Paid Search | 150/600 = **25%** | (150+300)/600 = **75%** | 25–75% |
| 08/03 Organic | 384/1.200 = **32%** | (384+240)/1.200 = **52%** | 32–52% |
| 08/03 Paid Social | 192/800 = **24%** | (192+480)/800 = **84%** | 24–84% |

Các khoảng **chồng lấn lớn**; ngay cả khi 60% > 40% observed, total retention Paid Social có thể thấp hơn Organic nếu nhóm không consent khác hành vi. Không được công bố một con số `(24+84)/2=54%` như “ước lượng tốt nhất” nếu không đưa ra giả định về missingness.

### 6.6. Bounds cho toàn bộ bảng cũng có giới hạn ý nghĩa

Trong fixture:

- Tổng episodes `N=1.000+600+1.200+800=3.600`.
- Tổng consenting `n=2.380`.
- Tổng returned observed `r=1.046`.
- Không consent `N-n=1.220`.

\[
R_{\min,\mathrm{all}}=\frac{1046}{3600}\times100\%
\approx29{,}06\%.
\]

\[
R_{\max,\mathrm{all}}=\frac{1046+1220}{3600}\times100\%
\approx62{,}94\%.
\]

Khoảng 29,06–62,94% **không đủ để chứng minh một campaign hiệu quả**. Vì gộp kênh và thời điểm cài, nó càng không thể hiện causal effect của V1. Bounds chủ yếu chỉ ra **mức độ không chắc chắn do thiếu consent**.

### 6.7. Sensitivity analysis minh bạch hơn giả “missing=0”

Nếu có giả thuyết có cơ sở rằng tỷ lệ D7 trong nhóm không consent là `q` (chưa quan sát), ta có mô hình sensitivity:

\[
R_{\mathrm{all}}(q)
=\frac{r+q(N-n)}{N},\quad 0\le q\le1.
\]

Ví dụ **Paid Social 08/03** với N=800, n=320, r=192:

| Giả định q trong non-consented | Số retained giả định trong non-consented | Overall retention theo giả định |
|---|---:|---:|
| 0% | 0 | 192/800 = **24%** |
| 20% | 96 | 288/800 = **36%** |
| 40% | 192 | 384/800 = **48%** |
| 60% | 288 | 480/800 = **60%** |
| 100% | 480 | 672/800 = **84%** |

Các dòng này là **counterfactual assumptions**, không phải sự kiện thực. Khi áp dụng ở nơi chịu ràng buộc privacy, không được thu thập người từ chối chỉ để “biết q”.

### 6.8. Khi nào reweighting có thể giúp?

Nếu sở hữu **các covariates hợp pháp đã tổng hợp** cho cả nhóm consented và non-consented (ví dụ tỷ trọng OS/device class theo kênh mà provider cho phép), có thể nghiên cứu chuẩn hóa hoặc inverse-probability weighting **chỉ khi**:

1. Missingness plausibly MAR khi điều kiện hóa trên biến có được.
2. Có **positivity/overlap**: mỗi nhóm cần quan sát đều có xác suất consent không bằng 0.
3. Measurement of covariates/retention có chất lượng và đúng thời điểm.
4. Không vi phạm sự từ chối consent, tracking restrictions hoặc privacy law.
5. Kiểm sensitivity với MNAR và báo uncertainty.

Không thể coi `80% coverage → nhân mọi kết quả với 1/0,8` là phương pháp sửa retention: numerator và denominator cần được cân đối theo mẫu/cơ chế chọn, và outcome nhóm không consent vẫn chưa biết.

### 6.9. Consent có thể đổi theo thời gian

Một người consent ở D0 nhưng rút vào D3:

- Events trước D3 được xử lý theo policy/valid legal basis và quyền xóa.
- Không tiếp tục thu sự kiện D7 nếu không được phép.
- Không gán “không hoạt động D7” khi thực ra quyền đo đã bị rút.
- Không giữ linkable identifiers chỉ để duy trì cohort nếu quyền không cho.
- Khi cần điều chỉnh historical analytics/deletion, phải có versioned aggregates/audit.

Phân loại `CONSENT_REVOKED/CENSORED_BY_POLICY` khác `NO_RETURN_OBSERVED`. Một số phân tích có thể phải loại bỏ các episodes không đủ cơ sở quan sát; thay đổi mẫu số cần ghi lại và chấp nhận giới hạn so sánh.

## 7. Attribution và kênh thu hút: nguồn nào biết điều gì?

### 7.1. “Kênh” là nhãn có bằng chứng và độ tin cậy

| Nhãn | Ý tưởng | Bằng chứng cần |
|---|---|---|
| **Organic** | Không có attributed paid campaign trong mô hình nguồn | Quy tắc provider và unknown handling |
| **Paid Search** | Conversion được gán cho chiến dịch search | Attribution policy/window, campaign IDs hợp lệ |
| **Paid Social** | Conversion được gán cho chiến dịch social | Nguồn có giới hạn privacy/coverage |
| **Referral** | Người dùng theo giới thiệu/deep link có consent | Referrer token hợp lệ, attribution rule |
| **Re-engagement** | Người dùng cũ quay lại sau campaign | Khác **new install** |
| **Unknown/Unattributed** | Không xác định được hợp lệ | Không được tự chuyển thành Organic |

Đội growth cần thống nhất **first-touch, last-touch, paid-priority, attribution window, reattribution policy và dedup rules** trước khi so. Cùng install episode có thể được nhiều network tự claim; không đếm như hai installs thành công.

### 7.2. Android Google Play Install Referrer

Trên Android khi phù hợp, **Play Install Referrer** có thể cung cấp metadata referrer và timestamps liên quan installs qua Google Play theo API/hỗ trợ. Tuy nhiên:

- Không mặc định mọi cài đặt Android đi qua Google Play.
- Không giả có user-level referrer khi SDK/API/consent/policy không cho.
- Referrer parameters có thể thiếu/không đáng tin tuyệt đối; validate origin/window/campaign taxonomy và nguy cơ spam/fraud.
- Một campaign link/reinstall có thể tạo attribution ambiguity.
- Referrer không phải quyền truy cập dữ liệu người dùng hoặc proof of payment.
- Không gửi raw referrer với PII, access tokens hoặc personal identifiers lên logs.

Một click từ link trong app messaging khác với một store install được verified. **Click count, Play install aggregate và first-open count không 1:1**.

### 7.3. iOS ATT, attribution aggregate và analytics consent khác nhau

Trên iOS, **App Tracking Transparency (ATT)** liên quan việc theo dõi người dùng xuyên app/site của các công ty khác và khả năng truy cập định danh tracking trong phạm vi Apple policy. **ATT status không phải một công tắc duy nhất quyết định mọi loại first-party analytics**; còn có privacy disclosures, các lựa chọn consent riêng, luật áp dụng và policy của tổ chức. Không được diễn giải “ATT denied” là “user không dùng app” hoặc mặc nhiên cho phép mọi telemetry khác.

Các cơ chế **privacy-preserving attribution** do Apple cung cấp (chẳng hạn họ giải pháp SKAdNetwork hoặc AdAttributionKit, tùy OS/SDK/provider) có thể báo **tổng hợp, delayed, thresholded hoặc hạn chế thông tin**, không cho định danh một người tương ứng với một install. Vì thế:

- Giữ attribution aggregate **riêng** với user-level retention dataset trừ khi provider có phép nối hợp pháp.
- Không ép các postbacks aggregated thành bảng `user_id → campaign`.
- Không dùng fingerprinting như IP+device properties để tái nhận diện người từ chối.
- Xem conversion value/fidelity/timing thresholds theo tài liệu hiện hành, không giả mọi campaign đều có cùng độ chính xác.
- Ghi kênh `UNKNOWN` nếu không có nguồn chứng minh, thay vì tự gán Organic.

### 7.4. MMP (Mobile Measurement Partner), store console và SDK có thể không khớp

Một bên có thể đếm:

- 1.500 campaign clicks;
- 900 attributed installs;
- 820 observed first opens;
- 700 consenting analytics episodes;
- 280 D7 returns trong nhóm consenting.

Đây là **năm event populations khác nhau**, không phải “mất 220 người” theo cùng đơn vị. Chênh có thể do install không mở, dedupe, reattribution, event loss, timezone, click spam, privacy limitations, retention và provider methodology. Cần source-of-truth contract và reconciliation waterfall, không ép totals bằng cách sửa số.

### 7.5. Attribution windows và last-click bias

Một người có thể thấy quảng cáo Social 01/03, click Search 02/03, tải app 04/03, first open 05/03. Nếu dùng last-click trong cửa sổ hợp lệ, nhãn Search; nếu dùng first-touch, nhãn Social. Cả hai có thể hợp định nghĩa **nhưng trả lời câu hỏi khác nhau**. Nếu một postback iOS aggregate tới sau 2 ngày, không gán nó là install cohort ngày nhận postback; cần dùng provider-defined conversion/install window và ghi độ bất định.

Không tính cùng install cho cả kênh khi so user-level cohorts; nếu dùng multi-touch credits, trọng số/tổng credit cần định nghĩa riêng, **không** coi là counts người duy nhất.

### 7.6. “Organic” có thể bị phóng đại vì mất attribution

Nếu vendor chỉ cung cấp `paid_attributed = 300` trong 1.000 aggregated installs nhưng 500 installs không thể resolve source vì privacy restrictions, **không được tự kết luận 700 organic**. Có thể định nghĩa:

```text
Paid-attributed (supported evidence): 300
Organic-attributed (supported evidence): 200
Unknown/unattributed: 500
Total aggregate installs: 1000
```

Nếu nguồn không phân biệt paid/organic ở mức user, chỉ có thể trình bày **aggregate riêng**; đừng tạo fake channel field để join user retention. Việc 500 unknown tăng sau phiên bản SDK/privacy change cũng có thể làm “organic share” nhảy giả.

## 8. Phiên bản tại thời điểm cài khác phiên bản khi quay lại

### 8.1. Hai loại version dimension

Một app có thể có:

- `initial_build`: build đầu tiên quan sát được/được gán **khi episode vào cohort**.
- `event_build`: build đang chạy **khi event D7 xảy ra**.
- `build_exposure_history`: các khoảng thời gian một episode thực sự dùng từng build, nếu có dữ liệu hợp pháp.
- `backend_revision` và `feature_flag_revision`: những thay đổi có thể xảy ra mà không có app update.

Nếu mục tiêu là “người cài V0 ngày 01/03 có quay lại sau một tuần không?”, giữ **initial_build=V0 bất biến**. Không chuyển họ sang cohort V1 chỉ vì sau D3 đã update app.

### 8.2. Fixture độc lập `UPGRADE-207`

```text
Initial cohort: 1,000 eligible consenting Android install episodes
Install day: 2030-03-01 UTC
Initial build: 460100 (V0)
D7 retained episodes: 400

Among those 400 returning episodes:
  250 ran build 470100 (V1) on D7 after an upgrade
  150 still ran build 460100 (V0) on D7

Non-returning episodes: 600
Their upgrade exposure is NOT provided in this fixture.
```

Correct **initial-build cohort D7 retention**:

\[
\frac{400}{1000}\times100\%=40\%.
\]

Sai lầm: báo “V1 có 250 người quay lại, V0 có 150” rồi ngầm coi 250 là **retention của những người cài mới V1**. Không có denominator “new installs V1” trong fixture này; 250 chỉ là **returners thuộc V0 install cohort đang chạy V1 ở D7**. Tính “retention theo current version” có thể bị **immortal-time/selection bias**: muốn upgrade và xuất hiện trong nhóm current-version, user phải còn cơ hội hoạt động.

### 8.3. Nếu muốn đo ảnh hưởng thực của version

Tùy câu hỏi:

1. **Descriptive initial-build cohorts:** dán nhãn V0/V1 tại D0, giữ bất biến; so kèm thời gian/kênh/device và consent.
2. **Exposure-based performance:** đo launch/crash/screen latency theo **event_build**, vì binary thực đang chạy tạo behavior.
3. **Causal effect của rollout:** cần assignment/exposure design, control, thời điểm update, confounding adjustment và tuân thủ chính sách; không thể suy từ hai nhóm users tự chọn upgrade.
4. **Within-account before-after:** giảm một số khác biệt cố định nhưng có period effects, regression to mean, survivorship, và thiếu consent.

Không tráo các phép phân tích. Một account có thể phát sinh sự kiện trên Android V1 và iOS V0 cùng ngày; nếu mục tiêu installation-level thì phải giữ platform/episode riêng.

### 8.4. App update không phải reinstall

- Update qua store thường giữ local app data theo điều kiện platform, không phải new install episode mặc định.
- Một app uninstall/reinstall có thể reset local storage/app instance identifiers, nhưng không bảo đảm vì backup/restore/SDK behavior khác.
- Một event `app_update` nên là **change in build exposure**, không tự tạo new cohort membership.
- Nếu first-open SDK báo event sau reinstallation, phải phân loại episode theo hợp đồng; **không tự hợp nhất tài khoản anonymous** để làm retention đẹp.
- Nếu người dùng mở app trước/sau update cùng D7, chỉ đếm **một D7 return** trong initial install cohort.

### 8.5. Mismatch giữa marketing version và internal build

Hai binaries `4.7.0 (470100)` và `4.7.0 (470101)` có thể khác mã; iOS `4.7.0 (47010)` khác `4.7.0 (47011)`. Đối chiếu release analytics bằng **exact build ID** khi có; marketing version có thể dùng cho trình bày nhưng không đủ truy nguyên crash/performance/cohort.

Một kênh quảng cáo có thể phân phối theo quốc gia, OS, phiên bản targetSdk hoặc compatibility; cohort V1 nhận device mix khác V0. Không chỉ so versionName của onboarding mà bỏ các ràng buộc store.

## 9. Cửa sổ D1/D7/D30, độ trưởng thành và censoring

### 9.1. Mốc D7 dựa trên ngày cài nào?

Một user first-open lúc **2030-03-01 23:50 UTC**:

- **D7 calendar UTC** là bất kỳ activity hợp lệ trong **2030-03-08 UTC**, dù chỉ cách thời điểm cài ~6 ngày 10 phút nếu activity lúc 00:00.
- **Elapsed 7×24 hours** là mốc **2030-03-08 23:50 UTC**.
- **Week-1 bucket** có thể là tuần theo ISO hoặc 7 ngày sau install; tùy contract.

Các định nghĩa có thể cho **tỷ lệ khác**. Bài chọn **calendar UTC**; không suy 168 giờ từ “D7” trong bảng. Khi một tổ chức cần local-time D7, phải khai báo timezone theo user/region, DST changes và logic gán ngày nhất quán.

### 9.2. “D7 đã đến” chưa nghĩa dữ liệu đã hoàn chỉnh

Ngày D7 phải **kết thúc trọn vẹn** và pipeline đã tiếp nhận đủ theo watermark/late-arrival policy. Nếu lúc 14:00 ngày 15/03 nhìn cohort 08/03, còn 10 giờ hoạt động D7 chưa xảy ra; tỷ lệ hiện tại **chưa mature**.

Trong fixture `COH-207`:

| Install day | D7 activity day UTC | D7 window end | Watermark as-of `2030-03-16 00:00 UTC` | Đánh giá |
|---|---|---|---|---|
| 2030-03-01 | 2030-03-08 | 2030-03-09 00:00 | Đã qua | **MATURE** |
| 2030-03-08 | 2030-03-15 | 2030-03-16 00:00 | Bằng cutoff, giả định đủ | **MATURE** |
| 2030-03-10 | 2030-03-17 | 2030-03-18 00:00 | Chưa qua | **IMMATURE** |

Nếu watermark là **bao gồm dữ liệu trước nhưng không gồm thời điểm cutoff**, hai hàng đầu đã hoàn chỉnh theo đúng nêu trên. Trên pipeline thật, “watermark” có thể là estimated completeness chứ không bảo đảm tuyệt đối; phải công bố late-event correction policy và có thể cập nhật historical reports.

### 9.3. D30 của những cohort này

```text
For install day 2030-03-01:
  D30 activity calendar day = 2030-03-31 UTC
  D30 window end = 2030-04-01 00:00 UTC

For install day 2030-03-08:
  D30 activity calendar day = 2030-04-07 UTC
  D30 window end = 2030-04-08 00:00 UTC
```

Ở as-of `2030-03-17`, cả hai **chưa đủ D30**. Không gán D30=0% vì không thấy sự kiện trong tương lai. Các ô chưa trưởng thành phải là **N/A—IMMATURE** và không tham gia tính pooled D30.

### 9.4. Đường diagonal trong retention heatmap

Một retention heatmap có:

```text
Install cohort      D0    D1    D7    D14    D30
2030-03-01         ...   ...   ...   ...   N/A
2030-03-08         ...   ...   ...   N/A   N/A
2030-03-15         ...   ...   N/A   N/A   N/A
```

Những ô N/A ở phía phải là **right-censored**, không phải users đã churn. Nếu dashboard biến chúng thành 0%, các cohort mới luôn có retention dài hạn tệ hơn nhóm cũ chỉ vì chưa đủ thời gian.

### 9.5. Event time khác ingest time

Một user hoạt động D7 ngày 15/03 trong lúc offline; SDK chỉ upload ngày 17/03. Nếu xếp activity theo **ingest_day=17/03**, dashboard sẽ bỏ lỡ D7 và gán sang D9. Cần:

- `occurred_at_utc` khi event thực diễn ra theo đồng hồ thiết bị (có caveat clock skew).
- `received_at_utc` authoritative server khi upload.
- Timezone/event-day normalization nhất quán.
- Verified event type/consent state tại collection.
- Watermark/late-arrival recompute.
- Dedup khi client gửi lại sau timeout.

Không đơn giản tin mọi client timestamp: device clock có thể sai, cố tình đổi, hoặc offline quá lâu. Với nhạy cảm cao, ghi mức bất định, giới hạn late data và dùng authoritative server times khi có thể; không sửa đồng hồ người dùng để ép event thuộc D7.

### 9.6. Consent chỉ được cấp vào D3 gây left truncation

Người mở app ngày 01/03, chưa đồng ý analytics; đến 04/03 mới đồng ý:

- Nếu policy không cho thu trước consent, **không có bằng chứng analytics về activity D1–D2**.
- Nếu tracker dùng ngày first *observed* event 04/03 làm install day, cohort bị dịch.
- Nếu có store aggregate D0=01/03 nhưng không có identity link được phép, không thể nối cá nhân vào đúng ngày từ dữ liệu tổng hợp.
- Nếu measurement được cấp phép từ D3, các comparisons sớm phải được gắn nhãn **left-truncated observation** hoặc chọn cohort theo first-observed-consented event.

Không tự retroactively “điền” events trước consent bằng device fingerprinting hoặc backup identifier.

### 9.7. Churn không đồng nghĩa uninstall

Một episode không có event D7 có thể:

- Không mở app trong ngày D7 nhưng mở D8.
- Đã uninstall thực.
- Đang offline; event đến trễ.
- Đã tắt analytics/rút consent.
- App crash trước SDK init.
- App bị hạn chế background/tắt quyền cần thiết.
- Người dùng chuyển sang thiết bị khác/tài khoản khác.

Do đó “không observed D7 return” chỉ đúng trong **nguồn/quy tắc đo**, không thể tự gọi “uninstalled”. Uninstall measurement cần nguồn/định nghĩa riêng, có giới hạn theo OS/push token/đối tác, không đồng nhất với thiếu event.

### 9.8. Cohort maturity phải gắn cả privacy policy

Một cohort có cửa sổ D7 đã qua nhưng consent bị revoke trong thời gian quan sát có thể chưa đủ khả năng ước lượng đúng. Phải tách:

1. **Time maturity**: cửa sổ đã khép, data watermark đạt.
2. **Measurement eligibility**: quyền thu/giữ event hợp lệ theo scope.
3. **Attribution maturity**: kênh đã chốt theo source/correction policy.
4. **Identity/dedupe maturity**: reinstall/duplicate event đã xử lý theo nguyên tắc được phép.
5. **Privacy-safe reporting**: đủ n và không công bố buckets có nguy cơ tái nhận diện.

Một lá cờ `isMature=true` chỉ phản ánh thời gian sẽ không sửa được selection bias hoặc invalid channel attribution.

## 10. Tránh lệch mẫu số khi làm báo cáo đa kênh và đa version

### 10.1. Cùng một chart có thể dùng ba mẫu số

| Tỷ lệ | Numerator | Denominator | Câu hỏi |
|---|---|---|---|
| Store-to-open | First opens hợp lệ theo mô hình đã reconcile | Store install aggregate tương thích | Có bao nhiêu lượt cài thật sự mở app? |
| Consent coverage | Consented eligible episodes | Tổng episodes cùng measurement frame | Bao nhiêu có thể đo retention? |
| Observed D7 retention | Consented episodes có D7 active | Consented eligible cohort episodes | Quay lại trong mẫu được quan sát? |
| Timely activation | Eligible episodes có action trong hạn | Eligible episodes cùng contract | Có tạo note/lưu draft trong D0–D1? |
| D7 account retention | Known accounts hoạt động D7 | Known accounts cohort theo điều kiện | Tài khoản đã đăng ký quay lại? |
| D7 install-episode retention | Episodes hoạt động D7 | Initial install episodes | Episode cài đặt quay lại? |

Nếu total installs là **1.200 store downloads**, consented first opens là **960 app instances**, không chứng minh 960 là subset một–một của 1.200 nếu reinstall/re-download, cross-device và tracking differences còn tồn tại. Khi không so được, chỉ báo **hai con số từ hai nguồn** và không tính một coverage chính xác.

### 10.2. Cohort channel mix có thể tạo Simpson's paradox

Fixture **MIX-207** độc lập với COH-207, với các traffic tiers high-intent/low-intent đã được định nghĩa từ một survey/test context hợp lệ:

| Version | Tier | Episodes | D7 returned | Rate |
|---|---|---:|---:|---:|
| V0 | High-intent | 1.000 | 900 | 90% |
| V0 | Low-intent | 100 | 20 | 20% |
| V1 | High-intent | 100 | 95 | 95% |
| V1 | Low-intent | 1.000 | 300 | 30% |

V1 có rate **cao hơn trong cả hai tiers**: 90→95% và 20→30%. Nhưng overall:

\[
R_{V0}=\frac{900+20}{1100}\times100\%
\approx83{,}64\%.
\]

\[
R_{V1}=\frac{95+300}{1100}\times100\%
\approx35{,}91\%.
\]

Đây là **Simpson's paradox** do V1 có nhiều low-intent traffic. Không kết luận V1 tốt hơn chỉ vì within-tier rates tăng: còn có selection bias, khác thời gian và sample size. Đồng thời tổng observed retention thấp là **vấn đề product thực nếu traffic mới đến mà không quay lại**, bất kể nguyên nhân nằm ở channel mix hay app.

### 10.3. Không dùng version để “chữa” channel mix một cách tùy ý

Nếu bản V1 được quảng bá riêng cho Paid Social, phân tích `V1 vs V0` sẽ bị gắn với campaign. Tốt hơn là:

1. Đối chiếu same-channel across time/build nếu có đủ overlap.
2. Xem cùng device/OS/region và meaningful activation.
3. So marketing creatives/targeting/campaign spend nếu có phép đo hợp lệ.
4. Tính confidence/uncertainty, không chỉ p-value đơn lẻ.
5. Dùng experiment/ramp design có kiểm soát nếu muốn đánh giá causal effect.
6. Ghi tình huống không thể tách version effect khỏi channel effect.

**Không được dùng aggregate attribution iOS để xây một fake individual campaign field** chỉ nhằm tạo overlap.

### 10.4. Standardization là giả định, không phải phép màu

Giả sử có rates theo device tier cho hai version và phân bố device tier tham chiếu được đo hợp lệ. Có thể tạo **standardized rate**:

\[
R_{\mathrm{std}}=\sum_{s=1}^{k}w_sR_s,\qquad
w_s\ge0,\quad\sum_s w_s=1.
\]

Đây là weighted average **của rates** theo một bộ trọng số tham chiếu rõ; khác việc tính overall raw mix. Tuy nhiên cần:

- Đồng nhất metric/retention definition trong từng stratum.
- Có coverage/consent/attribution comparability, không bị MNAR chưa giải quyết.
- Mỗi stratum có sample đủ/overlap.
- Ghi trọng số `w_s`, origin và số nhóm bị suppress.
- Không gọi normalized difference là causal effect tự động.

Nếu thiếu consent khác nhau trong từng stratum, chuẩn hóa device mix **không tự giải quyết MNAR**.

### 10.5. Chênh lệch điểm phần trăm và tăng tương đối

Observed Paid Social D7 60% vs Organic 40%:

\[
60\%-40\%=20\text{ điểm phần trăm}.
\]

Thay đổi tương đối:

\[
\frac{60-40}{40}\times100\%=50\%.
\]

Không nói “tăng 50 điểm phần trăm” hoặc “60% users toàn bộ kênh social retained” khi chỉ có mẫu consented. **Cách diễn đạt đúng phải ghi denominator/coverage**: “60% của 320 consented Paid Social episodes, coverage 40% của total 800 trong fixture”.

### 10.6. Confidence interval không thay thế missingness analysis

Một confidence interval chỉ phản ánh sampling uncertainty theo mô hình; nếu data bị **selection bias** do consent hoặc reinstall duplication, khoảng CI có thể rất hẹp nhưng kết luận vẫn sai. Khi trình bày:

- Statistical interval (nếu có) với method/assumptions.
- Consent coverage và logical bounds/sensitivity.
- Attribution/source uncertainty.
- Reinstall/identity dedupe limitations.
- Time maturity và cohort comparability.

Không đưa một p-value nhỏ như “bằng chứng chắc chắn Paid Social tốt hơn” khi missingness và confounding chưa được xử lý.

## 11. Hợp đồng dữ liệu cohort: identity, consent, attribution và sự kiện

### 11.1. Tối thiểu nên có hai bảng logic, không gộp mọi thứ vào event

**Bảng episode cohort** định nghĩa người/đơn vị vào nhóm, còn **bảng activity** chỉ chứa hoạt động sau đó **được thu hợp pháp và có nguồn**. Bảng aggregate attribution từ store/privacy-preserving provider có thể là tập riêng **không join cá nhân**.

```text
eligible_install_episode
  episode_ref              (opaque, generated only when permitted)
  install_or_first_open_day_utc
  platform                 android / ios
  initial_build            exact build at cohort entry
  channel                  supported value / UNKNOWN
  attribution_source       method, version, window
  consent_eligibility      policy scope and collection state
  identity_scope           install_episode / known_account, not person
  provenance               trusted analytics source and schema version

eligible_activity
  event_ref                idempotent/dedup token within consent scope
  episode_ref              same permitted episode
  occurred_day_utc         event-time normalized by contract
  ingested_at_utc          server receive timestamp
  activity_definition      meaningful_active_v1
  event_build              binary used at activity time
  privacy_eligibility      allowed at time of event and reporting
```

**Không tạo `episode_ref` bằng MAC address, IMEI, hardware serial, địa chỉ IP kết hợp fingerprint, hoặc mã định danh người dùng bị từ chối tracking.** Nếu không có cơ sở thu/matching hợp lệ, chuyển sang aggregate-only analysis và báo thiếu khả năng nối.

### 11.2. Một event mẫu không chứa note/camera

```json
{
  "schema": "cohort-analytics-synthetic-v1",
  "event": "meaningful_active",
  "eventRef": "EVT-207-51",
  "episodeRef": "EP-207-51",
  "identityScope": "consented_install_episode",
  "platform": "android",
  "initialBuild": "460100",
  "eventBuild": "470100",
  "installUtcDate": "2030-03-01",
  "eventUtcDate": "2030-03-08",
  "channel": "organic",
  "attributionSource": "synthetic-trusted-cohort-label",
  "consentScope": "analytics_allowed",
  "isSynthetic": true
}
```

Payload này là **minh họa không có thật**. Trong production, không tin client tự khai `attributionSource`, initial install date hoặc eligibility để cấp quyền hay tính doanh thu; server/analytics ingestion cần xác thực nguồn và schema. Cũng không tự gửi user/email, note title, nội dung ảnh, GPS tọa độ công trường, access token hoặc full URL query.

### 11.3. Sơ đồ dữ liệu và ranh giới privacy

```mermaid
flowchart TD
  A["Store / privacy-preserving aggregate installs"] --> B["Aggregate cohort population, channel and date where comparable"]
  C["App runtime and approved analytics consent"] --> D{"Collection permitted?"}
  D -->|"No"| E["No user-level analytics event; preserve app functionality"]
  D -->|"Yes"| F["Minimal first-observed episode and activity events"]
  F --> G["Validate schema, event-time, identity scope and dedupe"]
  G --> H["Consented episode cohort tables"]
  H --> I["D1/D7/D30 observed retention by cohort"]
  B --> J["Check comparability before aggregate consent coverage or bounds"]
  I --> J
  J --> K["Dashboard: estimates, coverage, bounds and uncertainty"]
  L["Deletion / revoke request"] --> M["Apply policy to identifiers, raw events, derived aggregates"]
  M --> G
```

Nhánh aggregate từ store **không tự nối trực tiếp từng installation episode** với user analytics. Nếu source không khớp về definition/channel, chỉ hiển thị các metrics riêng và cảnh báo comparability failure.

### 11.4. Bảng consent theo thời gian

Một app có thể có lựa chọn:

```text
UNKNOWN: no relevant analytics choice yet
GRANTED: permitted collection/use for stated analytics scope
DENIED: no optional analytics collection
REVOKED: choice withdrawn, stop collection, apply deletion policy
NOT_APPLICABLE: a metric/source outside consent flow under its own legal basis
```

Không thể rút kết luận rằng tất cả categories phải được thu/cấm theo đúng một enum; policy phụ thuộc pháp luật, loại dữ liệu, store rules và user choices. **Khi người dùng từ chối, ứng dụng vẫn phải thực hiện công việc cốt lõi** (tạo/lưu note ngoại tuyến) nếu analytics là tùy chọn. Trạng thái `NOT_APPLICABLE` không phải lối tắt để vượt quyền từ chối.

### 11.5. Định nghĩa meaningful activity có ý nghĩa nghiệp vụ

Một `app_open` có thể do push, background launch hoặc deep link mà người dùng không chủ ý; retention growth cần chọn event phản ánh sử dụng:

- Người dùng chủ động mở danh sách notes và UI usable.
- Mở một note hoặc tạo/lưu nháp nội dung mới.
- Xem một task/screen đã vào foreground theo contract.

Không ghi `meaningful_active` cho silent push callback, SDK initialization, WorkManager/background URLSession callback, push token refresh hoặc upload background tiếp diễn **nếu không có tương tác meaningful theo định nghĩa**. Nếu muốn đo app open frequency, dùng metric riêng.

### 11.6. Chống duplicate và event replay

Một SDK có thể gửi lại batch sau network timeout. Ingestion cần:

1. Event ID ngẫu nhiên/unique trong privacy-permitted scope.
2. De-dupe trên idempotent key + source namespace.
3. Validate occurredAt vs ingestedAt và accepted lateness.
4. Không đếm 5 `app_open` events của cùng episode D7 thành 5 returns.
5. Không tạo episode mới vì analytics upload retry.
6. Ghi số duplicate/rejected events để theo dõi data health.
7. Không ghép anonymous episodes bằng fingerprinting để tránh duplicate.

Nếu dedupe confidence thấp, hãy giới hạn kết luận và báo `DUPLICATE_IDENTITY_UNCERTAINTY`; không ép số “distinct people” bằng thuật toán nhận diện không được phép.

### 11.7. Cohort dimension freeze và correction

Nhãn initial_build/install_day nên được **freeze** theo event gốc đã chứng minh. Attribution có thể tới muộn hoặc bị provider sửa; thay vì âm thầm ghi đè historical channel:

```text
Episode EP-207-51:
  install_day = 2030-03-01
  initial_build = 460100
  channel v1 = UNKNOWN (as-of 2030-03-02)
  channel v2 = PAID_SEARCH (as-of 2030-03-05, verified source)

Report:
  attribution_snapshot_revision = v1 or v2
  cohort membership by date/build stays stable
  channel metric may be restated under documented correction policy
```

Nếu một campaign chỉ được aggregate iOS và không thể nối user, **không có v2 user-level label**: vẫn UNKNOWN trong individual cohort. Reporting revision cho phép giải thích tại sao dashboard cũ và mới khác, không có nghĩa raw identity link luôn tồn tại.

## 12. SQL mẫu: D7 retention trong nhóm được quan sát hợp lệ

### 12.1. Phạm vi truy vấn

SQL dưới đây minh họa phong cách **PostgreSQL** trên **dữ liệu đã chuẩn hóa hợp pháp**. Nó **không đọc total store downloads** để tránh join population không khớp; kết quả là **consented observed D7 retention**, không phải overall retention. Giả định:

- Mỗi `install_episode_id` chỉ có **một** row đủ điều kiện trong bảng `consented_episodes`.
- `install_day_utc`, `event_day_utc` có kiểu SQL `DATE` đã chuẩn hóa UTC.
- `is_d7_mature` được tính trước bằng end-of-D7 window và validated watermark.
- Event meaningful được phép lưu/đếm theo policy ở thời điểm thu.
- Privacy deletion/revocation đã được áp dụng trước snapshot hoặc có handling hợp lệ.

### 12.2. Truy vấn D7 có dedupe

```sql
-- Educational PostgreSQL-style example; tables are synthetic.
WITH cohort AS (
    SELECT
        install_episode_id,
        install_day_utc,
        platform,
        initial_build,
        acquisition_channel
    FROM consented_episodes
    WHERE eligible_for_analytics = TRUE
      AND is_d7_mature = TRUE
      AND platform = 'android'
),
d7_return AS (
    SELECT DISTINCT c.install_episode_id
    FROM cohort AS c
    JOIN eligible_activity AS a
      ON a.install_episode_id = c.install_episode_id
     AND a.event_day_utc = c.install_day_utc + 7
    WHERE a.event_kind = 'meaningful_active_v1'
      AND a.collection_permitted = TRUE
)
SELECT
    c.install_day_utc,
    c.platform,
    c.acquisition_channel,
    c.initial_build,
    COUNT(*) AS consented_episodes,
    COUNT(r.install_episode_id) AS d7_returned_episodes,
    ROUND(
      100.0 * COUNT(r.install_episode_id) /
      NULLIF(COUNT(*), 0),
      2
    ) AS observed_d7_retention_pct
FROM cohort AS c
LEFT JOIN d7_return AS r
  ON r.install_episode_id = c.install_episode_id
GROUP BY
    c.install_day_utc,
    c.platform,
    c.acquisition_channel,
    c.initial_build
ORDER BY
    c.install_day_utc,
    c.acquisition_channel,
    c.initial_build;
```

Đoạn SQL là **mẫu minh họa, chưa chạy** và không có bảng vật lý thật. Nếu `consented_episodes` có duplicated rows, `COUNT(*)` sẽ sai; cần unique constraint/dedup upstream và tests, không dùng `DISTINCT` tùy tiện để che bug. `DATE + 7` ở PostgreSQL là ngày thứ bảy sau D0; các database khác có cú pháp date arithmetic khác.

### 12.3. Kiểm mature bằng UTC watermark, không đoán từ current date

Với `install_day_utc` là DATE, D7 window kết thúc lúc 00:00 UTC của D8:

```text
d7WindowStartUtc = startOfUtcDay(installDayUtc + 7 days)
d7WindowEndUtc   = startOfUtcDay(installDayUtc + 8 days)

isD7Mature =
  (watermarkUtc >= d7WindowEndUtc)
  AND (sourceFreshnessValidated)
  AND (attributionSnapshotSufficientForIntendedComparison)
```

Một as-of timestamp mới không đủ khi pipeline dừng ingest hai ngày. Nếu retention table ghi `MATURE` mà watermark chưa qua D8 00 UTC, đó là data quality bug.

### 12.4. Tránh đếm nhiều sự kiện của cùng episode D7

Giả sử episode `EP-207-51` có 4 events trên ngày D7:

```text
EP-207-51 / 2030-03-08 08:00 / notes_opened
EP-207-51 / 2030-03-08 09:00 / draft_saved
EP-207-51 / 2030-03-08 10:00 / notes_opened
EP-207-51 / 2030-03-08 12:00 / draft_saved
```

Với một event type `meaningful_active_v1` được chuẩn hóa từ actions hợp lệ, **trả về một D7-return episode**, không phải 4. CTE `SELECT DISTINCT c.install_episode_id` đóng vai trò dedupe của kết quả activity; không phải biện pháp sửa consent/tracking source sai.

### 12.5. Với reinstall và known accounts, dùng truy vấn khác

Nếu muốn **account-level retention**, cần cohort theo account (sau login/consent phù hợp), mỗi account có **one cohort entry policy** và activity được liên kết đúng owner/session. Không sửa câu SQL trên thành `COUNT(DISTINCT account_id)` rồi giữ denominator install episodes: đó là **metric mismatch**.

Một account có thể có hai install episodes Android+iOS; nếu đếm accounts, cần quyết định nó thuộc cohort theo platform nào, first-account-login hay first-install của account. Khi không có quy tắc hợp pháp và chính xác, không tổng hợp cross-device như số người duy nhất.

### 12.6. Không join trực tiếp SKAN/ad-attribution aggregates vào episode rows

Ví dụ một báo cáo tổng hợp `paid installs by campaign/day` có 250 units nhưng không có episode IDs. SQL không nên:

```sql
-- WRONG IDEA: this artificially labels every episode as that campaign.
-- JOIN aggregate_campaign_postback p
--   ON p.date = c.install_day_utc
--  AND p.country = c.country
-- Then copy p.campaign into individual c.install_episode_id.
```

Date/country không chứng minh user-campaign link. Ghi aggregate reports riêng hoặc sử dụng phương pháp ước lượng tổng hợp có giả định và privacy review; không tạo per-user attribution từ dữ liệu không hỗ trợ.

### 12.7. Query output phải có quality columns

Bên cạnh `observed_d7_retention_pct`, production report nên có:

```text
cohort_day, platform, channel, initial_build
identity_unit, episode_definition, metric_definition_version
consented_denominator, observed_d7_return_count
consent_coverage_if_comparable
non_consented_unknown_count_if_reliably_aggregated
lower/upper_bounds_if_assumptions_hold
window_end_utc, source_watermark_utc, snapshot_revision
attribution_source, attribution_quality, channel_unknown_share
reinstall_known_count, anonymous_unlinkable_count
data_quality_status, privacy_suppression_status
```

Nếu chỉ có `retention=60%` mà không có denominator/source/coverage/snapshot, người đọc không thể đánh giá độ tin cậy và dễ biến selection bias thành quyết định ngân sách.

## 13. Android/Kotlin: tách chức năng app khỏi analytics tùy chọn

### 13.1. Mục tiêu instrumentation

Trong Android native, app có thể dùng Jetpack Compose/View, Room và WorkManager để hoạt động offline. Việc lưu nháp/đồng bộ với server để cung cấp dịch vụ **khác mục đích** với đo marketing retention. Analytics tùy chọn phải:

1. Đọc trạng thái consent hiện tại cho đúng scope.
2. Không thu event marketing trước khi điều kiện cho phép được thỏa.
3. Ghi **event semantic** đã chuẩn hóa thay vì note contents.
4. Dùng app/episode ID trong quyền cho phép, có lifecycle/reinstall policy.
5. Không làm chậm startup hoặc chặn app khi SDK analytics không hoạt động.
6. Dừng thu khi revoke; xử lý buffered events/deletion theo chính sách.
7. Không gán `first_open` cho WorkManager/background launch nếu contract đòi user foreground.

### 13.2. Kotlin policy thu tối thiểu

```kotlin
enum class AnalyticsChoice {
    UNKNOWN,
    GRANTED,
    DENIED,
    REVOKED
}

enum class MeaningfulAction {
    NOTES_LIST_USED,
    DRAFT_SAVED
}

data class CohortEvent(
    val eventKind: String,
    val platform: String,
    val initialBuild: String,
    val activeBuild: String,
    val occurredUtcDay: String,
    val action: MeaningfulAction,
    val episodeRef: String
)

fun makeEventIfAllowed(
    choice: AnalyticsChoice,
    episodeRef: String?,
    initialBuild: String?,
    activeBuild: String,
    occurredUtcDay: String,
    action: MeaningfulAction
): CohortEvent? {
    if (choice != AnalyticsChoice.GRANTED) return null
    if (episodeRef.isNullOrBlank() || initialBuild.isNullOrBlank()) {
        return null
    }
    return CohortEvent(
        eventKind = "meaningful_active_v1",
        platform = "android",
        initialBuild = initialBuild,
        activeBuild = activeBuild,
        occurredUtcDay = occurredUtcDay,
        action = action,
        episodeRef = episodeRef
    )
}
```

Đây là **mã thuần minh họa, chưa chạy**, không bao gồm implementation xin/lưu consent, scope validation của người dùng, timestamps chính xác, transport, security hoặc retention. `episodeRef` phải được tạo/được dùng **chỉ khi có cơ sở hợp lệ**, không lấy IMEI/advertising ID và không giả là identity vĩnh viễn. Một event được xây khi `GRANTED` cũng cần **recheck choice trước khi lưu/upload** nếu consent có thể đổi lúc đang queue.

### 13.3. Unit tests cho consent gating

```kotlin
import org.junit.Assert.*
import org.junit.Test

class CohortEventPolicyTest {
    private fun create(choice: AnalyticsChoice) =
        makeEventIfAllowed(
            choice = choice,
            episodeRef = "EP-TEST-1",
            initialBuild = "460100",
            activeBuild = "470100",
            occurredUtcDay = "2030-03-08",
            action = MeaningfulAction.NOTES_LIST_USED
        )

    @Test fun deniedChoiceProducesNoAnalyticsEvent() {
        assertNull(create(AnalyticsChoice.DENIED))
    }

    @Test fun unknownChoiceProducesNoAnalyticsEvent() {
        assertNull(create(AnalyticsChoice.UNKNOWN))
    }

    @Test fun revokedChoiceProducesNoAnalyticsEvent() {
        assertNull(create(AnalyticsChoice.REVOKED))
    }

    @Test fun grantedChoiceKeepsInitialBuildAfterUpgrade() {
        val event = requireNotNull(create(AnalyticsChoice.GRANTED))
        assertEquals("460100", event.initialBuild)
        assertEquals("470100", event.activeBuild)
    }

    @Test fun noEpisodeRefMeansNoLinkableEvent() {
        assertNull(
            makeEventIfAllowed(
                choice = AnalyticsChoice.GRANTED,
                episodeRef = null,
                initialBuild = "460100",
                activeBuild = "470100",
                occurredUtcDay = "2030-03-08",
                action = MeaningfulAction.DRAFT_SAVED
            )
        )
    }
}
```

**Tests này không chứng minh quy định consent của sản phẩm đã đầy đủ.** Chúng chỉ thử helper. Cần review pháp lý/privacy, tests consent revocation while queued, deletion propagation, SDK configuration, Android backup/reinstall, app startup when consent denied và thực hiện trên thiết bị thật khi triển khai.

### 13.4. Không lưu tracking identifiers vào business outbox

Room/outbox có thể cần `server_operation_id`, `account_scope` và note revision để bảo đảm đồng bộ dữ liệu người dùng; các trường đó **không tự nhiên là marketing identifiers**. Không đưa raw operation IDs vào cohort events rồi nói đó là anonymous. Với analytics:

- Dùng event/episode refs ngẫu nhiên, tối thiểu và scoped.
- Không lưu `accountId` trong high-cardinality metric labels.
- Nếu cần account-level retention, đòi mục đích/consent và quyền cụ thể.
- Ngắt/bỏ liên kết theo logout/revoke/deletion.
- Không để WorkManager upload lại buffered analytics sau revoke.

Ứng dụng cần **giữ được note** ngay cả khi tất cả optional analytics bị tắt; dữ liệu chức năng và dữ liệu đo tăng trưởng có retention, security và legal basis riêng.

### 13.5. App update và cold start instrumentation

Khi người dùng V0 nâng cấp V1:

```text
App first observed under consent: build 460100, 2030-03-01
App upgraded via store:             build 470100, 2030-03-04
Meaningful activity D7:             build 470100, 2030-03-08

Correct:
  initial cohort build = 460100
  event build = 470100
  D7 retained episode counted once within V0 initial cohort
```

Nếu chỉ ghi `BuildConfig.VERSION_CODE` vào mọi event mà không có initial-build field, rất dễ **di chuyển cohort history** khi update. Nhưng không cố persist ID qua reinstall khi user không cho phép; nếu không có link, tạo episode mới hoặc UNKNOWN theo policy và công bố limitation.

### 13.6. Install referrer chỉ là một nguồn input

Ở nơi hỗ trợ, SDK có thể nhận Play Install Referrer metadata khi ứng dụng được cài qua Google Play. Không gọi referrer API trên main thread một cách chặn màn hình, không trì hoãn ghi note để chờ attribution, không ghi raw referrer tới logs chứa identifiers. Validate source/conflicts và xử lý `UNKNOWN` khi referrer unavailable/late. **Không tự tin “paid” chỉ vì có query string `utm_source=paid` từ deep link** nếu không có attribution rule đáng tin.

## 14. iOS/Swift: consent, attribution và ranh giới user-level

### 14.1. Ba quyết định khác nhau

Khi thiết kế iOS analytics:

1. User có chọn cho phép **optional first-party product analytics** theo chính sách của app hay không?
2. App có thực hiện **tracking như Apple định nghĩa** và cần ATT authorization hay không?
3. Attribution có được nhận ở **mức aggregate/privacy-preserving** từ Apple/provider hay không, với điều kiện sử dụng gì?

Ba câu hỏi liên quan nhưng **không phải cùng một boolean**. Không dùng ATT denial như bằng chứng user không mở app, và không dùng một permission/dialog khác để vượt lựa chọn analytics từ chối.

### 14.2. Swift helper chỉ tạo event sau lựa chọn phù hợp

```swift
import Foundation

enum AnalyticsChoice {
    case unknown
    case granted
    case denied
    case revoked
}

struct MinimalActivityEvent {
    let semanticEvent: String
    let initialBuild: String
    let activeBuild: String
    let dayUtc: String
    let episodeRef: String
}

func makeMeaningfulEventIfPermitted(
    choice: AnalyticsChoice,
    initialBuild: String?,
    activeBuild: String,
    dayUtc: String,
    episodeRef: String?
) -> MinimalActivityEvent? {
    guard case .granted = choice,
          let initialBuild, !initialBuild.isEmpty,
          let episodeRef, !episodeRef.isEmpty
    else { return nil }

    return MinimalActivityEvent(
        semanticEvent: "meaningful_active_v1",
        initialBuild: initialBuild,
        activeBuild: activeBuild,
        dayUtc: dayUtc,
        episodeRef: episodeRef
    )
}
```

Đoạn Swift dùng cú pháp phiên bản Swift hiện đại, **chưa build/chạy**; phải tương thích compiler/deployment target, thiết kế actor/thread safety và lifecycle. Nó không truy ATT, không tự đánh giá legal basis và không cấp quyền thu event; chỉ là **một lớp kiểm tra logic sau khi ứng dụng đã có policy consent đúng**. Analytics SDK/queue phải tắt đúng scope nếu revoked.

### 14.3. Không suy người dùng từ SKAN/AdAttributionKit postback

Trong luồng attribution bảo vệ riêng tư, postback có thể có dữ liệu tổng hợp/coarse/delayed và **không có mapping hợp pháp** sang một app user. Ví dụ `CAMPAIGN-207` báo 400 conversions trong một window; bảng user analytics có 290 consenting app opens cùng ngày. **Không được gắn chiến dịch vào 290 app instances** chỉ vì cùng ngày/khu vực hoặc vì muốn tính D7 theo campaign.

Có thể báo hai sự thật:

```text
Apple/provider aggregate campaign conversions: 400 (source A)
Consented app first opens: 290 (source B, app-defined)

No supported person/episode-level join key:
  Attribution-to-retention by campaign at individual level = UNAVAILABLE
```

Nếu muốn phân tích hiệu quả marketing, dùng **aggregate-level measurement/experimentation/modeling** được phê duyệt thay vì giải deanonymization. Ghi assumptions/counterfactual, không bịa user-level rows.

### 14.4. Keychain/restore không là “install count oracle”

Một Keychain value có thể tồn tại hoặc bị mất qua một số lifecycle thao tác tùy OS/config/backup; không được dùng như deterministic reinstall detector hoặc cross-install tracking bypass. iCloud backup/restore, family/shared device và nhiều account càng làm “distinct person” không đáng tin. Ưu tiên account-level metrics hợp pháp khi người dùng đã đăng nhập và mục đích phù hợp; nếu không, ghi `UNLINKED`.

### 14.5. MetricKit và crash diagnostics không tự là growth cohort

MetricKit có thể cung cấp metrics/diagnostics hiệu năng, nhưng không tạo tự động một cohort **install-by-campaign** với user-level D7 retention; Apple diagnostics/ATT/source privacy khác mục đích. Khi tích hợp growth và crash/performance:

- Dùng version/build và aggregate cohort context khi được phép.
- Giữ metric definitions và identity scopes riêng.
- Không gắn crash report/diagnostic payload có identifier nhạy cảm vào marketing conversion table chỉ để “improve cohort richness”.
- Không suy người từ chối analytics có performance tốt/xấu.

Điều cần đo của tăng trưởng là **hành vi meaningful theo chính sách**, không phải mọi callback OS có thể thu.

### 14.6. Cài lại iOS cần test theo đường phân phối thật

Test cases:

- App Store install → first open → analytics grant → dùng app.
- Uninstall/reinstall → first open nhưng chưa đăng nhập.
- Reinstall → login lại cùng account trong một scope cho phép.
- Restore từ backup → local state xuất hiện hoặc không theo actual OS behavior.
- ATT denied nhưng first-party analytics granted (nếu hợp lệ).
- First-party analytics denied nhưng app vẫn lưu note/offline.
- Revoke/delete request khi events đã queued.

Không giả các bước trên cho kết quả identifier giống nhau trên mọi iOS version. **Quan sát và ghi phạm vi trên test devices**, không chạy tracking tests trên user thật không có phép.

## 15. Quyền riêng tư và an toàn dữ liệu trong đo tăng trưởng

### 15.1. Tối thiểu hóa mục đích trước khi thu

Trước khi thêm một field vào event, trả lời:

- Field có cần để tính metric đã công bố không?
- Có làm lộ nội dung note/ảnh/location hoặc account identity không?
- Có thể thay bằng aggregate/device class/channel taxonomy?
- Có cần user consent hoặc cơ sở pháp lý riêng không?
- Có cần lưu raw đến D30 hay chỉ cần aggregate đã kiểm?
- Ai có quyền truy vấn raw/cohort small-bucket?
- Có thể xóa/cập nhật downstream aggregates khi người dùng yêu cầu không?

Không thu định danh quảng cáo/thiết bị chỉ để bù cho việc không biết một người đã cài lại bao nhiêu lần.

### 15.2. Hai pipeline dữ liệu cần tách

| Pipeline | Ví dụ | Ràng buộc |
|---|---|---|
| **Product functionality** | Account session, note owner, offline draft, server sync | Cần để cung cấp dịch vụ và bảo mật; pháp lý/chính sách riêng |
| **Optional growth analytics** | First-observed episode, meaningful activity, channel/build labels | Scope consent/privacy, minimization, deletion, sampling |

Một event business như `draft_saved` có thể xảy ra để app hoạt động mà **không** phát sinh analytics event `meaningful_active` nếu người dùng từ chối. Không gắn telemetry vào database transaction theo cách khiến lưu nháp fail khi analytics SDK lỗi.

### 15.3. Delete/revoke phải đi hết pipeline

```text
User revokes optional analytics / requests deletion
  -> stop new optional collection
  -> cancel/discard eligible queued events
  -> update permitted identity mapping/SDK configuration
  -> initiate deletion/restriction of stored raw data under policy
  -> refresh derived cohorts or mark historical aggregates
  -> record privacy-safe audit (not raw PII)
```

Chi tiết “delete vs retain de-identified aggregate” phụ thuộc luật/consent notice và tổ chức; **không tự hứa** mọi số aggregate sẽ luôn phải xóa hay luôn được giữ. Nếu historical numbers được restated, ghi snapshot revision và tránh so baseline khác privacy policy.

### 15.4. Low-sample buckets và tái nhận diện

Một hàng `2026-... × tiny city × rare device × paid campaign × app build` có thể chỉ có một người; không nên hiển thị raw count 1 cộng các chiều nhạy cảm cho mọi marketer. Có thể:

- Merge channel groups/region/device tiers theo privacy policy.
- Áp suppression threshold có rationale và monitor lost coverage.
- Chỉ hiển thị cohorts đủ n; ghi `SUPPRESSED` thay vì 0.
- Giới hạn drilling down/export.
- Kiểm inference attacks từ phép trừ các báo cáo chồng nhau.
- Phân quyền incident forensic và marketing dashboards tách nhau.

Con số bị suppression vì privacy **không phải user không quay lại**; cũng không được thử subtract các ô đã publish để suy người bị che.

### 15.5. Retention của dữ liệu đo và của con người là hai nghĩa

“D7 retention” trong growth là **người/episode quay lại**, còn “data retention policy” là **thời gian hệ thống giữ thông tin**. Không nhầm:

- D7 growth cohort có thể được tính từ aggregate sau khi raw data đã hết hạn giữ.
- Deletion/privacy rules có thể làm historical cohorts được điều chỉnh.
- Raw identifiers không nhất thiết cần giữ đến D30 nếu thiết kế privacy-preserving aggregate hợp lệ có đủ evidence.
- Không giữ identifiers vô hạn để “nếu một ngày cần nghiên cứu reinstall”.

Một dữ liệu càng giàu khả năng nối qua nhiều app/devices càng cần privacy review; **không dùng tăng trưởng làm lý do ưu tiên vượt ranh giới consent**.

## 16. Kiểm tra chất lượng và tính trung thực của cohort trước khi ra quyết định

### 16.1. Một data-quality gate nên có trạng thái riêng

| Gate | Cần xác minh | Khi thất bại |
|---|---|---|
| **Schema** | Event definitions, unit, UTC date, platform/build fields | `INVALID_SCHEMA` |
| **Episode uniqueness** | Một cohort entry cho một episode theo scope | `DUPLICATE_EPISODE` |
| **Event idempotency** | Không đếm lại khi upload retry | `DUPLICATE_EVENT` |
| **Consent** | Collection/reporting được phép theo scope, revoke applied | `PRIVACY_BLOCKED` |
| **Time maturity** | D7 window kết thúc và watermark đủ | `IMMATURE` |
| **Attribution quality** | Channel labels có nguồn/definition, unknown share | `CHANNEL_UNCERTAIN` |
| **Install population match** | N từ aggregate và n từ analytics cùng unit/scope | `INCOMPARABLE_DENOMINATOR` |
| **Reinstall** | Known duplicate episodes xử lý hợp lệ; anonymous unlinked | `REINSTALL_UNCERTAINTY` |
| **Data coverage** | SDK consent, missing events, retention policy | `OBSERVATION_LIMITED` |
| **Release identity** | Initial build/time; upgrade không đổi cohort | `COHORT_DRIFT` |
| **Small groups** | Suppression/minimum n và inference risk | `PRIVACY_SUPPRESSED` |

Một cohort có thể **time-mature** nhưng **không thể so version** vì kênh unknown quá nhiều hoặc thiếu consent. Trạng thái nên có chiều dữ liệu riêng, không chỉ một boolean `complete=true`.

### 16.2. Validate số học cơ bản

Với mỗi hàng khi cùng scope:

\[
0\le r\le n\le N.
\]

Trong đó `r` = retained observed, `n` = consenting episodes và `N` = total episodes. Nếu `r>n`, kiểm duplicate events/multi-device joins trước. Nếu `n>N`, nghi nguồn không tương thích hoặc reinstall inflation; **không tự clip n=N để chart hợp lệ**. Nếu N=0 thì tỷ lệ không xác định, không gán 0%.

### 16.3. Hàm tính bounds và coverage Kotlin thuần

```kotlin
data class CohortCounts(
    val totalComparableEpisodes: Long,
    val consentedEpisodes: Long,
    val retainedConsentedEpisodes: Long,
    val isTimeMature: Boolean,
    val sameDenominatorFrame: Boolean
)

data class CohortEstimate(
    val observedConsentedRate: Double,
    val consentCoverage: Double,
    val lowerBoundOverall: Double,
    val upperBoundOverall: Double
)

fun estimateCohort(c: CohortCounts): CohortEstimate? {
    if (!c.isTimeMature || !c.sameDenominatorFrame) return null

    val total = c.totalComparableEpisodes
    val consented = c.consentedEpisodes
    val returned = c.retainedConsentedEpisodes

    if (total <= 0 || consented <= 0 ||
        consented > total ||
        returned < 0 || returned > consented
    ) return null

    val missing = total - consented
    return CohortEstimate(
        observedConsentedRate = returned.toDouble() / consented,
        consentCoverage = consented.toDouble() / total,
        lowerBoundOverall = returned.toDouble() / total,
        upperBoundOverall = (returned + missing).toDouble() / total
    )
}
```

**Đây là mã minh họa, chưa chạy**. Những rate là số trong đoạn [0,1], không phải percent; dashboard muốn hiển thị phần trăm phải nhân 100. Hàm **không** kiểm source attribution, deleted events, statistical uncertainty hay consent legal compliance; `sameDenominatorFrame` là khẳng định cần được một pipeline dữ liệu đáng tin xác minh, không lấy từ request client.

### 16.4. Unit tests cho 4 hàng và trường hợp invalid

```kotlin
import org.junit.Assert.*
import org.junit.Test

class CohortEstimateTest {
    @Test fun organicMarchFirst() {
        val e = requireNotNull(
            estimateCohort(CohortCounts(1000, 800, 320, true, true))
        )
        assertEquals(0.80, e.consentCoverage, 0.000001)
        assertEquals(0.40, e.observedConsentedRate, 0.000001)
        assertEquals(0.32, e.lowerBoundOverall, 0.000001)
        assertEquals(0.52, e.upperBoundOverall, 0.000001)
    }

    @Test fun paidSocialMarchEighthHasWideUncertainty() {
        val e = requireNotNull(
            estimateCohort(CohortCounts(800, 320, 192, true, true))
        )
        assertEquals(0.40, e.consentCoverage, 0.000001)
        assertEquals(0.60, e.observedConsentedRate, 0.000001)
        assertEquals(0.24, e.lowerBoundOverall, 0.000001)
        assertEquals(0.84, e.upperBoundOverall, 0.000001)
    }

    @Test fun D7NotMatureIsNotZeroRetention() {
        assertNull(
            estimateCohort(CohortCounts(1000, 800, 0, false, true))
        )
    }

    @Test fun StoreDownloadsNotComparableToAppOpens() {
        assertNull(
            estimateCohort(CohortCounts(1200, 960, 384, true, false))
        )
    }

    @Test fun RetainedGreaterThanConsentedIsInvalid() {
        assertNull(
            estimateCohort(CohortCounts(1000, 800, 801, true, true))
        )
    }

    @Test fun ZeroConsentedDoesNotProduceFakeZero() {
        assertNull(
            estimateCohort(CohortCounts(1000, 0, 0, true, true))
        )
    }
}
```

Tests chỉ chứng minh hàm xử lý fixture, **không chứng minh tổng installs/consent/returned là dữ liệu thật**. Nếu chạy trong một mô-đun JVM Kotlin, cần cấu hình build/JUnit phù hợp và error handling để báo `UNKNOWN` thay vì biến null thành 0%. Đây chưa phải một Content QA hay thực thi kiểm thử.

### 16.5. Aggregates phải có snapshot revision

Một cohort report có thể thay đổi vì:

- Late D7 event upload được ingest sau watermark.
- Attribution provider gửi correction/reclassification.
- SDK duplicate events được phát hiện và loại.
- Consent revoke/deletion làm dữ liệu đủ điều kiện thay đổi.
- Schema/meaningful activity definition được nâng cấp.
- Team phát hiện reinstall inflation rồi sửa tiêu chí episode.

Do đó lưu `snapshot_as_of_utc`, `metric_contract_version`, `data_revision` và `restatement_reason`. Không so snapshot v1 của V0 với snapshot v3 của V1 rồi tuyên bố đó là hiệu ứng version nếu policy/definition khác.

### 16.6. Data validation không được đánh đổi riêng tư

Khi `UNKNOWN` tăng, không nên cố tạo cross-app fingerprint hoặc âm thầm kích hoạt tracking để “làm cho chart đầy đủ”. Hướng xử lý an toàn:

- Kiểm app/SDK consent implementation và event ingestion.
- Dùng nguồn aggregate hợp lệ để thấy tổng quy mô.
- Báo tỷ lệ unknown và bounds.
- Thiết kế thí nghiệm tổng hợp/không định danh nếu phù hợp.
- Giải thích uncertainty cho marketing/product.
- Không suy “phần missing chắc giống phần observed” để ra quyết định ngân sách lớn.

## 17. Dashboard so cohort phải hiển thị cả hạn chế đo lường

### 17.1. Các trường tối thiểu trong một hàng

```text
COHORT:
  platform, initial_build, install_day_utc, channel
  unit="consented_install_episode"
  D0_definition, D7_activity_definition, metric_schema_version
  total_installs_source_and_eligibility_if_comparable
  consented_denominator and D7_returned_numerator
  consent_coverage and observed_D7_rate
  lower/upper_bound_if_valid

MEASUREMENT:
  D7_window_utc, watermark_utc, snapshot_as_of
  attribution_source/method/quality/unknown_share
  reinstall_handling, known_account_linking_scope
  missingness/sampling/source limitations
  privacy_suppression, data_restatement_revision
```

Nếu thiếu consent coverage và unknown channel share, một bảng đầy tỷ lệ 60–70% có thể gây hiểu nhầm nặng. Khi chỉ thấy observed retention của consenting episodes, **đặt chữ “consented observed” ngay tiêu đề biểu đồ**, không giấu trong tooltip.

### 17.2. Bảng diễn giải `COH-207`

| Cohort | n consented/N tổng | Observed D7 | Overall logical range* | Đánh giá |
|---|---:|---:|---:|---|
| 01/03 Organic V0 | 800/1000 | 40% | 32–52% | Coverage khá hơn, vẫn unknown |
| 01/03 Paid Search V0 | 300/600 | 50% | 25–75% | Coverage 50%, uncertainty rộng |
| 08/03 Organic V1 | 960/1200 | 40% | 32–52% | Bằng organic V0 trong mẫu |
| 08/03 Paid Social V1 | 320/800 | 60% | 24–84% | Coverage 40%, **không kết luận kênh tốt hơn** |

*Khoảng logical bounds chỉ hợp lệ dưới giả định **tổng N và n/r là cùng cohort/đơn vị** như mục 6; nếu dùng store downloads không so được với app opens thì bảng phải ghi `N/A—INCOMPARABLE` thay vì số bounds.

### 17.3. Heatmap theo ngày cài và số ngày sau cài

Một retention heatmap nên có:

- Rows = install day/cohort week hoặc campaign/channel (có thể filter).
- Columns = D0, D1, D7, D14, D30 theo **một chuẩn**.
- Tooltip/nhãn n, retained count, observed ratio và consent coverage.
- Hatch/ghi `IMMATURE` cho các ô chưa có đủ cửa sổ.
- `SUPPRESSED` cho bucket privacy nhỏ.
- Filter platform/exact initial build/attribution source/snapshot revision.
- Report arrival delay/correction annotations.

Nếu chỉ dùng màu xanh/đỏ mà không có n/coverage, những cohort n=10 có thể được coi ngang cohort n=10.000. Nếu user không consent, **không dùng màu xám như “churn”**; đó là missing measurement.

### 17.4. Funnel acquisition → activation → retention

```text
Campaign impressions/clicks (ad provider, aggregate)
  -> attributed downloads/install aggregates (store/MMP)
  -> observed first opens (app SDK, maybe consented only)
  -> first meaningful activation (product event)
  -> D1/D7/D30 return among eligible observed episodes
  -> valuable repeat workflow / subscription (separate contract)
```

Không gọi chênh 500 clicks→200 first opens là 300 users “rơi khỏi funnel” trừ khi có conversion linking hợp pháp cùng attribution window. Mỗi tầng có source/population và privacy restrictions khác; thể hiện **reconciliation caveats** bên cạnh funnel.

### 17.5. Không ra quyết định ngân sách từ một phần trăm đơn lẻ

Ví dụ CMO muốn tăng chi Paid Social vì D7 observed 60% hơn Organic 40%. Cách trả lời:

1. Đúng, **trong 320 consenting Paid Social episodes**, D7=60%.
2. Nhưng chỉ **40%** trong 800 aggregate episodes có consent; non-consented behavior chưa thấy.
3. Logical overall retention có thể nằm **24–84%**, so Organic V1 **32–52%**, hai khoảng chồng lấn.
4. Channel, ngày cài và version khác nhau ở các hàng khác; không có causal comparison đáng tin.
5. Cần kiểm source/channel quality, consent selection, reinstall, cohort maturity và product activation.
6. Nếu còn quyết định ngân sách, có thể dùng aggregate/privacy-safe experiment hoặc phased budget test với predefined KPIs; không tự gán người từ chối vào cohort.

Đây là cách báo cáo uncertainty giúp ra quyết định sáng suốt, không phải kết luận rằng dữ liệu consented “vô dụng”. Nó có giá trị **mô tả tập quan sát** và phát hiện những vấn đề cần kiểm tiếp.

### 17.6. Biên bản phân tích mẫu

```text
STUDY: COH-207 (ALL SYNTHETIC)
Platform: Android
Observed cohort: 2030-03-08 / Paid Social / initial build 470100
Maturity: D7 window ended 2030-03-16 00:00 UTC
Watermark: 2030-03-16 00:00 UTC

Comparable total episodes: 800 (ASSUMED in fixture)
Consented episodes: 320
Observed D7 returns: 192
Consent coverage: 40%
Observed consenting retention: 60%
Logical population bounds: 24% to 84%

Attribution: SYNTHETIC VERIFIED LABEL for teaching only
Reinstall: episode-level by fixture rule
Bias risks: MNAR, different channel intent, time/version mix
Recommendation: investigate, do NOT claim campaign superiority
Production experiment/release action: NOT_EXECUTED
```

Một biên bản production cần ghi nguồn thực/chính sách privacy, còn biên bản trên là **số liệu giả**; không báo “kênh Paid Social thắng” khi một lựa chọn missingness hợp lệ có thể đảo thứ hạng.

## 18. Bài thực hành: so cohort khi thiếu consent và có reinstall

### 18.1. Đề chung

Bạn là mobile engineer phối hợp product analyst cho ứng dụng **Nhật ký hiện trường**. Nhiệm vụ là đánh giá retention, chỉ ra giới hạn nguồn đo và đề xuất cách báo cáo **không định danh người dùng**. Dùng các dữ kiện `COH-207`, `REINSTALL-207`, `UPGRADE-207`, `MIX-207` đã nêu; **mỗi nhánh là bài toán độc lập**, không cộng tất cả số vào một tổng người dùng.

Quy ước:

- D7 là **calendar UTC day thứ bảy sau D0**.
- Người hoạt động nhiều lần trong D7 được dedupe thành **một return cho mỗi eligible episode**.
- Cohort tables là **synthetic**, không phải hiệu suất thực.
- Chỉ khi giả định comparability của total installs/consented episodes đúng mới tính logical bounds.
- Consent missing nghĩa **không quan sát**, không mặc nhiên là churn.
- Initial build được giữ bất biến sau app upgrade.
- Không dùng fingerprint để nối reinstall/anonymous/ATT-denied users.

### 18.2. Nhánh A — Organic V0 ngày 01/03

**Đề:** total 1.000, consented 800, D7 observed returned 320. Tính consent coverage, observed D7 và population bounds dưới giả định nguồn tương thích.

**Tự đối chiếu:**

\[
C=800/1000=80\%,\qquad R_{\mathrm{obs}}=320/800=40\%.
\]

\[
R_{\min}=320/1000=32\%,\quad
R_{\max}=(320+200)/1000=52\%.
\]

Không kết luận “toàn bộ 1.000 installers D7 retention=40%”, vì 200 episodes không consent có outcome UNKNOWN.

### 18.3. Nhánh B — Paid Social V1 ngày 08/03

**Đề:** total 800, consented 320, D7 returned 192. Tính coverage, observed D7, missing và logical bounds.

**Tự đối chiếu:**

- Coverage = **320/800=40%**.
- Observed D7 = **192/320=60%**.
- Missing non-consented = **800−320=480**.
- Lower = **192/800=24%**.
- Upper = **(192+480)/800=84%**.

Đây là **khoảng rộng 60 điểm phần trăm** (84−24), không phải CI 95%. Nếu báo mỗi 60% và bỏ 40% consent coverage, một người đọc có thể hiểu sai đáng kể.

### 18.4. Nhánh C — So Paid Social và Organic cùng ngày 08/03

**Đề:** Organic observed 384/960=40%, coverage 960/1200=80%, bounds 32–52%. Paid Social observed 192/320=60%, coverage 40%, bounds 24–84%. Ai tốt hơn trong toàn bộ population?

**Tự đối chiếu:** trong **consented samples**, Paid Social cao hơn **20 điểm phần trăm**, hay **50% tương đối** so với 40% của Organic. Nhưng bounds **24–84% và 32–52% chồng lấn**; không thể xác định ranking toàn population. Phải xem selection bias, channel intent, device/region mix và nguồn attribution. Không dùng sự chồng lấn bounds để kết luận hai kênh bằng nhau; chỉ biết evidence hiện chưa đủ phân thứ hạng.

### 18.5. Nhánh D — Tổng các hàng `COH-207`

**Đề:** tính total, consented, D7 returns, observed consenting rate, coverage và population bounds, nếu N/n/r cùng unit.

**Tự đối chiếu:**

```text
N = 1000+600+1200+800 = 3600
n = 800+300+960+320 = 2380
r = 320+150+384+192 = 1046
unknown = N-n = 1220

consent coverage = 2380/3600 = 66.11%
observed among consented = 1046/2380 = 43.95%
overall logical lower = 1046/3600 = 29.06%
overall logical upper = (1046+1220)/3600 = 62.94%
```

Gộp hai ngày, hai phiên bản và ba kênh thành một con số chỉ dùng để **kiểm phép toán/độ phủ**, không thay phân tích theo cohort. `47,5%` (trung bình bốn rate 40,50,40,60) **không phải** observed pooled rate vì thiếu trọng số denominator.

### 18.6. Nhánh E — Reinstall và anonymous first opens

**Nhánh độc lập REINSTALL-207:** 1.000 `first_open` events; 960 linked to consenting authenticated accounts, gồm 900 events đầu của 900 distinct known accounts và 60 reinstallation extra events; 40 anonymous không nối được.

**Tự đối chiếu:**

- First-open **events** = **1.000**.
- Known distinct authenticated accounts trong tập quan sát = **900**.
- Additional known-account reinstall events = **60**.
- Anonymous events không link được = **40**.
- **Không thể kết luận có 940 hay 1.000 con người duy nhất**.

Không tự dedupe 40 anonymous bằng hardware/IP fingerprint. Nếu báo “new installs” theo episode, cần nói reinstall có được tính thành episode mới hay không.

### 18.7. Nhánh F — Upgrade V0→V1 nhưng cohort không đổi

**Nhánh độc lập UPGRADE-207:** 1.000 initial V0 episodes, có 400 returns ở D7; trong 400 có 250 đang chạy V1, 150 còn V0.

**Tự đối chiếu:**

\[
R_{D7,\mathrm{initial\ V0}}=\frac{400}{1000}=40\%.
\]

Trong nhóm đã quay lại, tỷ trọng chạy V1 ở D7 là:

\[
\frac{250}{400}\times100\%=62{,}5\%.
\]

**62,5% không phải retention của những người cài V1.** Không biết bao nhiêu trong 600 non-returners đã upgrade, nên không ước lượng tác động của V1 từ dữ liệu này. Đừng thay nhãn initial_build=V0 bằng event_build=V1 trong bảng cohort.

### 18.8. Nhánh G — Mature D7 nhưng chưa mature D30

**Đề:** Dashboard as-of `2030-03-17 12:00 UTC`, watermark `2030-03-16 00:00 UTC`. Cohort 01/03 và 08/03 đã đủ D7 chưa? Cohort 10/03 đã đủ D7 chưa? D30 của 08/03 khi nào?

**Tự đối chiếu:**

- 01/03 D7 nằm 08/03, end 09/03 00 UTC → **mature**.
- 08/03 D7 nằm 15/03, end 16/03 00 UTC → **mature tại watermark**.
- 10/03 D7 nằm 17/03, end 18/03 00 UTC → **chưa mature**.
- 08/03 D30 là **07/04/2030 UTC**, end **08/04 00 UTC**, chưa mature.

Không đặt `D30=0%` cho cohort quá mới; ghi `IMMATURE`.

### 18.9. Nhánh H — Consent được cấp muộn

**Nhánh độc lập:** user first opens ngày 01/03 nhưng chỉ cho analytics consent ngày 04/03; không có cơ sở lưu các events trước đó.

**Tự đối chiếu:** các hoạt động 01–03/03 là **unobserved**, không phải “không xảy ra”. Nếu dùng first-consented-event làm D0, cohort chuyển sang 04/03; nếu dùng ngày tải 01/03 từ một aggregate không link, không được nối per-user bằng suy đoán. Báo **left-truncated measurement** hoặc thay đổi định nghĩa cohort có chú thích; không “backfill” bằng fingerprint.

### 18.10. Nhánh I — Simpson's paradox

**Nhánh độc lập MIX-207:** V0 high-intent 900/1000=90%, low-intent 20/100=20%; V1 high-intent 95/100=95%, low-intent 300/1000=30%. Tại sao V1 overall thấp?

**Tự đối chiếu:**

\[
R_{V0}=\frac{920}{1100}\approx83{,}64\%,\quad
R_{V1}=\frac{395}{1100}\approx35{,}91\%.
\]

V1 **tốt hơn trong từng tier** nhưng có tỷ trọng low-intent lớn hơn nhiều. Không kết luận regression mã V1 chỉ từ overall; cũng không phủ nhận impact của cohort người dùng thực đang được marketing thu hút. Cần trình bày composition, sample và giả định.

### 18.11. Nhánh J — iOS ATT và optional analytics

**Nhánh độc lập:** một user từ chối ATT nhưng đã đồng ý một mục đích analytics first-party riêng theo policy hợp lệ. Một user khác đồng ý ATT nhưng từ chối optional product analytics.

**Tự đối chiếu:** không suy hai lựa chọn là cùng một biến. Thu/không thu phụ thuộc **mục đích, consent/legal basis và chính sách** cho từng loại tracking/analytics, không phải một boolean duy nhất. Không vì ATT granted mà ghi optional product events người đã từ chối; không vì ATT denied mà kết luận người dùng không mở app. Aggregate attribution iOS không phải user-level join.

### 18.12. Nhánh K — Unknown không phải Organic

**Nhánh độc lập:** aggregate 1.000 installs, có 300 paid-attributed, 200 organic-attributed và 500 unknown.

**Tự đối chiếu:**

| Kênh | Số | Share |
|---|---:|---:|
| Paid supported | 300 | 30% |
| Organic supported | 200 | 20% |
| Unknown | 500 | 50% |

Không báo `Organic=700 (70%)` chỉ bằng cách lấy `total−paid`. Nếu một SDK ngừng gửi postback và unknown tăng từ 5% lên 50%, tăng “organic” bằng phép bù sẽ tạo xu hướng giả.

### 18.13. Nhánh L — Không có population frame so được

**Nhánh độc lập:** store báo 1.200 downloads nhưng app SDK có 960 consenting first opens, trong đó có reinstall/restore; không có bằng chứng 960 là subset one-to-one của 1.200.

**Tự đối chiếu:** **không tính 960/1.200 là consent coverage đáng tin** và không tính bounds với N=1.200. Có thể đo observed D7 **384/960=40%** trong app consented sample nếu episodes/events dedup đúng, nhưng bounds toàn population **N/A—INCOMPARABLE_DENOMINATOR**. Để sửa phải xác minh definitions/scope từ các nguồn, không tự tạo join key hay bỏ reinstall để ép totals.

### 18.14. Bảng quyết định ngắn

| Nhánh | Đáp án trọng tâm | Điều không được suy |
|---|---|---|
| A | Coverage 80%; observed 40%; bounds 32–52% | Total retention chắc 40% |
| B | Coverage 40%; observed 60%; bounds 24–84% | Paid Social chắc tốt nhất |
| C | 20pp trong mẫu; bounds overlap | Thứ hạng population đã biết |
| D | 2.380 consenting, 1.046 returns; pooled 43,95% | Average rates 47,5% là pooled |
| E | 1.000 first_open events, 900 known accounts | 1.000 distinct people |
| F | Initial V0 D7 = 400/1.000 = 40% | 250 upgraded users là V1 new installs |
| G | D7 01/03 và 08/03 mature; D30 immature | Missing future events = churn |
| H | Late consent gây left truncation | Có thể backfill trước consent |
| I | Mix đảo chiều overall | Overall difference là causal effect |
| J | ATT và optional analytics riêng scope | Một lựa chọn thay mọi lựa chọn |
| K | 500 unknown phải giữ unknown | Unknown = Organic |
| L | Coverage/bounds N/A khi population khác | Dễ dàng chia 960/1200 |

### 18.15. Phiếu bài tập có kiểm chứng

```text
EXERCISE:
  study: COH-207 / branch A-L
  synthetic: TRUE

COHORT DEFINITION:
  platform, exact initial build, install day UTC, channel
  acquisition/install episode/first-open definition
  dedupe unit and eligible identity scope
  D7 metric event and UTC window

MEASUREMENT:
  N total comparable episodes [if available]
  n consenting episodes
  r observed eligible D7 returns
  channel/attribution source and snapshot revision
  watermark and D7 maturity status
  consent coverage, missing count, observed retention
  lower/upper bounds only if assumptions pass

BIAS & PRIVACY:
  consent missingness (MAR/MNAR uncertainty)
  reinstall/account/device handling
  anonymous/unlinkable share
  attribution quality/unknown
  small cohort suppression and deletion

CONCLUSION:
  descriptive finding
  what cannot be concluded
  recommended investigation/experiment
  actual production data and tests: NOT_RUN
```

Điểm thưởng cho người học là **phát hiện không được tính** trước khi làm số học: ví dụ nhánh L cần từ chối bounds chứ không phải đưa ra một kết quả trông đúng. Không dùng các câu trả lời để thay một measurement review trên dữ liệu người dùng thực.

## 19. Ma trận 80 ca kiểm thử cohort, consent và reinstall

Các mã **`COH-01…COH-80`** là **test designs CHƯA được thực thi**. Mỗi ca cần có input fixture, metric contract, platform/build, privacy scope, expected/observed, nguồn evidence, tên người kiểm và kết quả:

- **PASS:** đã thực thi trong môi trường được phép, có evidence khớp expected.
- **FAIL:** đã thực thi, có evidence behavior sai.
- **NOT_RUN:** chỉ mới viết bài học, chưa chạy test — **trạng thái mặc định của cả bảng**.
- **BLOCKED:** thiếu consent/test account/device/data source hợp lệ, không được giả pass.
- **N/A:** ngoài scope target được phê duyệt và có lý do rõ.

Không dùng tracking người dùng thật hoặc thử bypass quyền để tạo test. Dùng **synthetic events, test campaigns và thiết bị/tài khoản thử nghiệm** trong phạm vi được cấp phép.

### 19.1. Cohort event, D7 maturity và mẫu số (COH-01…COH-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **COH-01** | First-open xảy ra sau ngày store download | Cohort theo app first-open không tự lấy ngày download | Cohort |
| **COH-02** | Install 2030-03-01 UTC có D7 event 2030-03-08 | Count một D7 return theo calendar contract | Time |
| **COH-03** | Event D6 hoặc D8 nhưng không D7 | Không tính D7 day-exact return | Retention |
| **COH-04** | Episode có 5 actions trong cùng D7 | Dedupe 1 return, không đếm 5 | Identity |
| **COH-05** | Silent push/background worker mở process | Không là meaningful user activity nếu contract đòi foreground | Analytics |
| **COH-06** | Cohort 2030-03-08, D7 end 16/03 00 UTC | MATURE nếu validated watermark đạt cutoff | Maturity |
| **COH-07** | Cohort 2030-03-10, watermark 16/03 00 UTC | IMMATURE, không gán 0% | Maturity |
| **COH-08** | Cohort 2030-03-01 D30 trong ngày 31/03 | Không tính D30 khi as-of 17/03 | Maturity |
| **COH-09** | User first opens 23:50 UTC ngày D0 | D7 calendar khác rolling 168h, test đúng spec | Timezone |
| **COH-10** | App/server khác múi giờ | Normalize UTC hoặc metric timezone được định nghĩa | Timezone |
| **COH-11** | Event D7 đến ingestion sau hai ngày offline | Late arrival correct event day, watermark/restatement | Pipeline |
| **COH-12** | SDK upload retry duplicate event_ref | Dedup, không tăng numerator | Pipeline |
| **COH-13** | Cohort n=0 hoặc total N=0 | Rate UNKNOWN/N/A, không chia 0 | Math |
| **COH-14** | Một first-open episode xuất hiện 2 rows | Validate unique constraint; không tăng denominator | Data |
| **COH-15** | `meaningful_active_v1` đổi định nghĩa giữa V0/V1 | Metric versioning; không so trực tiếp | Contract |
| **COH-16** | D7 activity bị account logout/cancel analytics | Reporting theo scope, không gán false return | Privacy/time |

### 19.2. Acquisition channel, initial build và attribution (COH-17…COH-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **COH-17** | Android Play referrer hợp lệ theo source | Channel gắn provenance/attribution window, không trust raw param mù | Attribution |
| **COH-18** | Sideload/enterprise Android không có Play referrer | UNKNOWN, không ép Organic | Attribution |
| **COH-19** | Campaign deep link có `utm_source=paid` | Không coi là paid-verified nếu chưa có rule/source | Attribution |
| **COH-20** | iOS aggregate postback không có user key | Không join vào individual retention rows | Privacy attribution |
| **COH-21** | ATT denied, first-party analytics lựa chọn riêng | Không suy ATT status = app activity/no activity | iOS |
| **COH-22** | 300 paid, 200 organic, 500 unknown/1000 | Organic=20%, unknown=50% | Math |
| **COH-23** | First-touch và last-touch khác nhãn cùng episode | Method/window versioned; không đếm hai installs | Attribution |
| **COH-24** | Postback campaign tới muộn | As-of channel revision, không sửa initial install day | Late attribution |
| **COH-25** | Vendor reattributes reinstall sang paid | Policy rõ re-engagement ≠ new install | Attribution |
| **COH-26** | V0 initial 460100, event D7 trên 470100 | Cohort initial version vẫn V0 | Version |
| **COH-27** | App upgrade giữa D0–D7 | Không tạo episode install mới chỉ do upgrade | Version |
| **COH-28** | V1 event_build dùng để đo performance/crash | Giữ separate from initial_build retention | Measurement |
| **COH-29** | iOS 47010 và Android 470100 cùng marketing version | Không trộn episode populations/platform build | Cross-platform |
| **COH-30** | Paid Search V0 vs Paid Social V1 khác ngày | Không tuyên bố causal version difference | Confounding |
| **COH-31** | Channel unknown bị tự chuyển organic | Data quality FAIL; unknown giữ riêng | Attribution |
| **COH-32** | Một ad network claim conversion trùng network khác | Attribution dedup/method; không double-count | Data quality |

### 19.3. Consent coverage, selection bias và bounds (COH-33…COH-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **COH-33** | 01/03 Organic 800/1000 consent | Coverage=80% | Math |
| **COH-34** | 01/03 Organic 320/800 retained | Observed D7=40% | Math |
| **COH-35** | 01/03 Organic 320 returned, 200 unknown | Bounds=32–52% | Bounds |
| **COH-36** | 01/03 Paid Search 150/300 | Observed D7=50% | Math |
| **COH-37** | 01/03 Paid Search total600, consent300 | Coverage50%, bounds25–75% | Bounds |
| **COH-38** | 08/03 Organic 384/960 | Observed D7=40% | Math |
| **COH-39** | 08/03 Organic total1200, consent960 | Coverage80%, bounds32–52% | Bounds |
| **COH-40** | 08/03 Paid Social 192/320 | Observed D7=60% | Math |
| **COH-41** | 08/03 Paid Social total800, consent320 | Coverage40%, bounds24–84% | Bounds |
| **COH-42** | Paid Social 60% vs Organic 40% among consented | +20pp; không khẳng định total population ranking | Interpretation |
| **COH-43** | Tổng 2380 consenting, 1046 returns | Observed pooled≈43,95%, không lấy average 47,5% | Math |
| **COH-44** | Total N3600, n2380, r1046 | Logical bounds≈29,06–62,94% | Math |
| **COH-45** | Store total là downloads, SDK n là first opens không khớp | N/A—INCOMPARABLE_DENOMINATOR, không tính bounds | Data quality |
| **COH-46** | Consent granted vào D3, D1 unobserved | LEFT_TRUNCATED, không ghi D1=0 | Missingness |
| **COH-47** | Consent revoked giữa D0 và D7 | Dừng collection, xử lý deletion/censoring theo policy | Privacy |
| **COH-48** | Người consented khác non-consented theo engagement | Báo MNAR sensitivity, không mặc định missing=0 | Bias |

### 19.4. Reinstall, account, device và data ownership (COH-49…COH-64)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **COH-49** | REINSTALL-207 1000 first_open events | Count=1000 **events**, không gọi 1000 người | Identity |
| **COH-50** | 960 events linked, 60 thêm do reinstall | 900 distinct known authenticated accounts | Dedup |
| **COH-51** | 40 anonymous events không có legal link | Không tự gọi 940 people, giữ unlinkable | Privacy |
| **COH-52** | Same account trên Android và iOS | Account-level cần policy riêng, không tự gộp episode | Multi-device |
| **COH-53** | User logout A rồi login B cùng thiết bị | Không ghi event của B là return của A | Security |
| **COH-54** | Account A background callback sau login B | Owner/session fencing, không cross-account analytics | Race |
| **COH-55** | iOS restore từ backup giữ một phần state | Test actual behavior, không giả install UUID vĩnh viễn | Lifecycle |
| **COH-56** | Android backup/restore làm reset/change instance ID | Episode handling theo policy, báo limitations | Lifecycle |
| **COH-57** | User uninstall/reinstall nhưng chưa login | Không fingerprint để liên kết | Privacy |
| **COH-58** | Reinstall được tính new install episode theo contract | Ghi `new_episode`, không gọi new person | Measurement |
| **COH-59** | User app update V0→V1 không uninstall | Không tạo new install cohort | Version |
| **COH-60** | Heavy user mở app 5 lần D7 | Dedupe 1 episode retained | Retention |
| **COH-61** | Raw account ID bị gắn metrics tag | Privacy/security FAIL; opaque scoped refs | Privacy |
| **COH-62** | Denied optional analytics nhưng business outbox vẫn hoạt động | App tạo/lưu/sync note bình thường | Product |
| **COH-63** | Buffered analytics được upload sau revoke | Chặn/loại theo policy, không gửi tự động | Consent lifecycle |
| **COH-64** | User yêu cầu deletion và cohort aggregate đã được xây | Apply privacy deletion/restatement policy/audit | Data governance |

### 19.5. Cohort pipeline, bài thực hành và quyết định sản phẩm (COH-65…COH-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **COH-65** | `r>n` trong bất kỳ cohort row | Reject invalid counts, triage duplicate | Validation |
| **COH-66** | `n>N` do source mismatch/reinstall | Reject source comparability, không tự clip | Validation |
| **COH-67** | D7 event đến W3 do offline upload | Event-time assignment/watermark correction | Data pipeline |
| **COH-68** | Metric schema changed `active_v1`→`active_v2` | New metric version; không giả cùng baseline | Schema |
| **COH-69** | MIX-207 high-intent V0 90%, V1 95% | Within-tier +5pp | Math |
| **COH-70** | MIX-207 low-intent V0 20%, V1 30% | Within-tier +10pp | Math |
| **COH-71** | MIX-207 overall 920/1100 vs 395/1100 | ≈83,64% vs ≈35,91%, giải thích composition | Simpson |
| **COH-72** | UPGRADE-207 400 D7 returns/1000 initial V0 | D7 initial-build=40%, không gán 250 là V1 install cohort | Version |
| **COH-73** | Android v4.7 and iOS v4.7 release dates khác nhau | Separate platform/time windows | Cross-platform |
| **COH-74** | Unknown attribution share tăng sau SDK change | Alert source quality, không bù vào Organic | Observability |
| **COH-75** | Campaign ngày 08/03 có 1-user small bucket | Suppress/aggregate, không deanonymize | Privacy |
| **COH-76** | Analyst muốn đo non-consented users bằng fingerprinting | DENY; dùng aggregate/sensitivity hợp pháp | Privacy |
| **COH-77** | Reinstall inflate first_open count sau bug | Episode/source review, annotate dashboard restatement | Incident |
| **COH-78** | Cohort D30 chưa trưởng thành nhưng p=0% xuất hiện | Data quality FAIL: IMMATURE not zero | Reporting |
| **COH-79** | Marketing muốn tăng chi chỉ vì observed Paid Social=60% | HOLD causal claim; review coverage 40%, bounds 24–84% | Decision |
| **COH-80** | Bài thực hành A–L gồm nhiều fixture độc lập | Không trộn denominators, nguồn hay claim live tests | Full exercise |

### 19.6. Chọn tầng kiểm thử phù hợp

| Tầng | Kiểm gì | Có thể chứng minh | Không thể chứng minh |
|---|---|---|---|
| Unit | Count rules, cohort date math, observed/bounds, consent gates | Logic từ fixture | Attribution/consent production đúng |
| SQL/data contract | Dedupe episodes/events, UTC, metric version, mature flags | Aggregation theo schema test | Nguồn store-app 1:1 thật |
| Android test device | First open, reinstall, update, account switch, consent revoke | Behavior test trên OS/SDK cụ thể | Mọi Android devices/providers |
| iOS test device | App Store/TestFlight test lifecycle, privacy choices, restore/reinstall | Behavior test theo app/iOS version | Person identity/ATT outcomes ngoài scope |
| Provider integration | Allowed install-referrer/postback/aggregate and attribution windows | Contract/result shape của source được phép | User-level iOS mapping nếu provider không cho |
| Analytics pipeline integration | Delayed/duplicate/replayed events và restatement | Quality/retention calculations in test | Population causal inference |
| Post-release review | Real source snapshots, consent coverage, device/channel mix | Descriptive inference trong population quan sát | Causal truth/missing non-consented outcomes |

Một integration test với mocked Paid Social label **không chứng minh** ngoài đời có đủ campaign attribution user-level. Không vì tests `COH-01..80` được mô tả trong bài mà đánh PASS: phải có run ID, nguồn data, execution time, reviewer và artifact evidence thực.

## 20. Runbook khi báo cáo cohort đột ngột thay đổi

### 20.1. Sự cố điển hình: Paid Social “retention tăng 20pp”

Nhóm marketing nhìn ngày 08/03: Organic 40%, Paid Social 60% observed D7 và đề nghị chuyển ngân sách sang Paid Social. Trước khi phát biểu “kênh mới tốt hơn”, người phụ trách cần:

1. Xác định **đúng platform, initial build, install day, metric definition và window**.
2. Kiểm **D7 maturity/watermark**; không so cohort chưa đủ quan sát.
3. Đọc numerator/denominator: Organic 384/960, Paid Social 192/320.
4. Đọc consent coverage: 80% vs 40%; **khác rất lớn**.
5. Kiểm source-of-truth cho N=1.200/800 có cùng **episode definition** với n không.
6. Nếu comparability đạt, trình bày bounds Organic **32–52%**, Paid Social **24–84%**.
7. Kiểm attribution source và unknown share; Paid Social có user-level evidence thật hay chỉ postback aggregate?
8. Kiểm reinstall/upgrade/account mix, device/region, thông điệp chiến dịch, ngày cài.
9. Đánh giá selection bias/MNAR và khả năng causal claim.
10. Đưa **một đề xuất thu thêm evidence/aggregate experiment**, không tự “chốt kênh thắng”.

**Kết luận hiện hợp lệ:** observed retention trong consenting Paid Social sample cao hơn 20 điểm phần trăm; **không đủ bằng chứng khẳng định tổng population hoặc hiệu ứng nhân quả của kênh**.

### 20.2. Sự cố “first_open tăng mạnh sau cập nhật”

Triệu chứng: V1 hôm sau phát hành có `first_open` tăng 40%, nhưng store aggregate new installs chỉ tăng 8%.

Các giả thuyết:

- SDK first-open state reset sau app update/SDK migration.
- Reinstall do app crash/không tương thích.
- Backup/restore làm mất instance ID.
- Test track/internal testers trộn vào production.
- SDK gửi lại event batch nhưng dedup sai.
- Analytics consent prompt mới khiến nhiều episodes được quan sát ở thời điểm muộn.
- Chênh lệch thời gian/múi giờ hoặc store report lag.
- Campaign/attribution policy thay đổi.

Runbook:

```text
1. Freeze latest source snapshot/revision, not raw PII.
2. Check event schema/SDK version and exact binary build.
3. Compare store aggregates and app first-open definitions separately.
4. Count known-account reinstallation signals only where permitted.
5. Validate event ID dedup, late arrivals and upgrade transitions.
6. Segment by OS/device/source/consent-entry time.
7. Recompute with documented episode policy, preserving audit.
8. If not resolvable, report IDENTITY_UNCERTAINTY, not invented users.
```

Không sửa issue bằng việc lưu permanent device fingerprint để ép first-open về store downloads. Một chênh 40% vs 8% không tự chứng minh gian lận: nguồn đếm **khác population**.

### 20.3. Sự cố “Organic retention giảm sau campaign”

Một vendor ngừng gửi đủ Paid attribution postbacks do chính sách privacy/network issue; hệ thống marketing tự gán `not_paid → organic`. Kết quả Organic có nhiều users mới chất lượng thấp, khiến Organic D7 rate giảm dù sản phẩm không đổi.

Kiểm:

- Unknown attribution share có tăng không?
- Channel mapping version/source nào đổi?
- Marketing channel taxonomy đã ghi nguồn `unknown` chưa?
- Aggregate vs user-level join có bị suy đoán?
- Có correction/backfill và snapshot revision không?
- D0/D7 windows, consent coverage và cohorts có mature không?

**Không tự kết luận Organic acquisition quality giảm** trước khi xác minh channel semantics. Việc sửa taxonomy phải đánh dấu historical restatement, không âm thầm thay báo cáo cũ.

### 20.4. Sự cố “D7 của cohort mới gần bằng 0”

Kiểm thứ tự:

1. Install day + D7 window end đã qua chưa?
2. Watermark đã phủ hết D7 ngày đó chưa?
3. Consent collection/sampling có thay?
4. App SDK có thu event meaningful khi foreground không?
5. User offline/late upload có làm pipeline chậm?
6. Activity definition/schema có đổi giữa V0/V1?
7. Event build bị thay thành initial build sai không?
8. App crash/onboarding bị chặn thực sự không?

Nếu D7 chưa mature, sửa dashboard thành **IMMATURE**. Nếu mature nhưng analytics SDK thiếu, báo **DATA_QUALITY_BLOCKED**. Nếu có bằng chứng app V1 crash hoặc mất dữ liệu, chuyển sang incident product/release theo severity; growth dashboard **không thay** crash/performance diagnostics.

### 20.5. Sự cố “consent rate giảm sau redesign”

Giả sử V0 consent 80%, V1 consent 40%. Không kết luận ngay “người mới quan tâm riêng tư hơn”:

- Prompt consent được hiển thị muộn hay không còn xuất hiện?
- UI có mô tả rõ mục đích và có lựa chọn từ chối dễ dàng theo policy?
- Locale/ngôn ngữ/app store region nào thay đổi?
- SDK có nhận đúng callback/grant state?
- Một số browsers/OS/tracking frameworks có restrictions mới?
- Người dùng có quyền revoke và app có ghi lại đúng trạng thái theo pháp lý?
- Có thay đổi channel/device composition?

Không thiết kế “dark pattern” ép consent để metrics đẹp hơn. Tôn trọng quyền lựa chọn và tối ưu **chất lượng trải nghiệm thực**; dùng aggregate/bounds khi quan sát giới hạn.

### 20.6. Phát hiện selection bias qua response patterns

Nếu user consented thường hoàn thành onboarding nhiều hơn, việc chỉ đo trên họ có thể tạo ước lượng D7 cao hơn tổng population. Một cách thử **không xâm phạm privacy**:

- Tìm nguồn aggregate/covariate hợp lệ không cần user tracking.
- So consent coverage theo channel/time/platform/build.
- So trên cùng tập consented với metric definitions không đổi.
- Thực hiện sensitivity scenarios cho non-consented rate (0–100% hoặc range có luận cứ).
- Công bố logical bounds và uncertainty.
- Nếu nghiên cứu reweighting, kiểm MAR/overlap và dữ liệu được phép.

Không thu user-level outcomes của nhóm đã từ chối để “chứng minh rằng thiếu consent không thành vấn đề”.

### 20.7. Khi thiếu dữ liệu nhưng vẫn phải ra quyết định

Một product team có thể cần quyết định onboarding V1 có tiếp tục không. Có thể sử dụng:

- Release crash/ANR/startup và business correctness theo nguồn có quyền/legitimate purpose.
- Người dùng báo lỗi/feedback/support theo quy trình.
- Consented cohort retention **với caveats**.
- Aggregate campaign conversion trends từ provider.
- Feature flag/safe staged rollout tùy platform và mức độ rủi ro.

**Không gộp tín hiệu khác metric thành một con số “true retention”** nếu không có mô hình được xác minh. Nếu evidence chưa đủ nhưng risk thấp, có thể thiết kế thử nghiệm nhỏ, explicit guardrails và follow-up; nếu data leak/loss nghiêm trọng, containment ưu tiên hơn growth inference.

### 20.8. Tách ba nhóm nguyên nhân trong postmortem

| Nhóm nguyên nhân | Ví dụ | Khắc phục |
|---|---|---|
| **Product issue** | Onboarding bug, crash on first launch, offline draft loss | Fix app/backend, QA, user recovery |
| **Measurement issue** | Consent event reset, reinstall dupes, bad D7 maturity, channel unknown mapping | Fix schema/pipeline, restate metrics |
| **Population change** | Campaign chuyển vùng/mạng/device intent, cohort không tương đồng | Stratify, controlled experiment, growth strategy review |

Ba nhóm có thể đồng thời xảy ra. Một data pipeline fix không có nghĩa sản phẩm đã tốt hơn; một app hotfix không tự sửa dashboard nếu attribution label vẫn sai.

### 20.9. Quyền sửa báo cáo và quyền sử dụng dữ liệu

Không phải người có quyền xem cohort chart đều được:

- Truy xuất raw event/session/account data.
- Upload identifiers sang marketing vendor khác.
- Thay consent policy/retention quietly.
- Viết script deanonymization cho suppressed rows.
- Chỉnh snapshot revisions sau khi kết quả không như kỳ vọng.
- Tự phát hành app/publisher credentials vì muốn test first-open.

Thiết kế separation of duties: engineering bảo vệ event/SDK pipeline, privacy/security duyệt mục đích và truy cập, analytics định nghĩa metric/statistics, product quyết định hành động có evidence, release owner quản ứng dụng/rollout theo permissions. Audit thay đổi metric definitions và cohort restatements.

### 20.10. Một biên bản triage khả dụng

```text
CASE: COH-207 / PAID-SOCIAL-2030-03-08
Classification: SYNTHETIC EXERCISE
App/platform/build: FieldJournal Android 470100
Install cohort day: 2030-03-08 UTC
D7 event window: 2030-03-15 UTC
Validated watermark: 2030-03-16 00:00 UTC
Population unit: install episodes, only if source comparable

N=800 total, n=320 consented, r=192 D7 returned
Coverage=40%, observed consented D7=60%
Overall bounds=24%-84% (assumption-dependent)
Organic V1 comparison: observed 40%, bounds32%-52%
Attribution quality: SYNTHETIC; production source NOT_VERIFIED
Reinstall handling: episode-level contract only
Bias: MNAR possible; no causal claim

Decision:
  Do not claim Paid Social superiority for all installers.
  Verify attribution+consent+episode comparability.
  Consider privacy-safe aggregate/controlled experiment.
Production release or budget change: NOT_EXECUTED
```

Không gửi raw identifiers, campaign spend/private contract, customer notes hoặc account credentials trong biên bản chung.

## 21. Checklist triển khai và đọc một cohort report an toàn

### 21.1. Trước khi instrument trên mobile

- [ ] Ghi câu hỏi phân tích cụ thể: D7 episode retention, account retention hay activation?
- [ ] Chốt D0: store install, first open, signup hay first meaningful action?
- [ ] Chốt UTC/local timezone và định nghĩa D1/D7/D30 calendar vs rolling.
- [ ] Chốt episode/account/person identity scope, không dùng các đơn vị lẫn nhau.
- [ ] Có định nghĩa `meaningful_active_v1` không bao gồm silent/background launch.
- [ ] Dùng exact Android versionCode/iOS build, giữ initial_build và event_build riêng.
- [ ] App hoạt động đầy đủ khi optional analytics denied.
- [ ] Consent/ATT/attribution permissions và user choices được xem xét theo từng mục đích.
- [ ] Không sử dụng fingerprinting để nối anonymous/reinstall/opt-out users.
- [ ] Event schema không chứa note body, ảnh/EXIF, GPS chính xác, auth token.
- [ ] Retention/deletion/consent revocation pipeline có owner và tests.
- [ ] SDK app-instance lifecycle, restore/reinstall/test devices được kiểm.
- [ ] Attribution taxonomy có Organic/Paid/Referral/**Unknown**, có policy và nguồn.
- [ ] Phân biệt store aggregate, MMP postbacks và app user-level analytics.
- [ ] Events có idempotency/dedupe, occurred/ingested timestamps và schema revision.
- [ ] Không tạo high-cardinality identifiers trong public metrics tags.

### 21.2. Trước khi xuất retention cohort

- [ ] Đúng platform, initial build, install cohort day, attribution source.
- [ ] D7 window đã khép và source watermark đủ.
- [ ] D30 chưa mature được ghi N/A, không coi 0% churn.
- [ ] Dedupe returned episode/account đúng metric, không dùng event counts.
- [ ] n/r cùng unit, same consent eligibility và event definition.
- [ ] Có count starts/first opens vs actual installs riêng nếu nguồn khác.
- [ ] Có total N tương thích không? Nếu không, `coverage/bounds=N/A`.
- [ ] Kiểm `0≤r≤n≤N` khi N cùng scope.
- [ ] Consented retention có chữ **observed among consented** rõ.
- [ ] Consent coverage và non-consented unknown được báo.
- [ ] Khi có bounds, ghi giả định và không gọi đó là confidence interval.
- [ ] Không giả non-consented = churn hoặc giống consenting.
- [ ] Kiểm attribution unknown share, postback lag và channel corrections.
- [ ] Kiểm known reinstall duplication và anonymous/unlinkable scope.
- [ ] App upgrades không chuyển initial-build cohort.
- [ ] Data revision/snapshot/late arrival/deletion restatement được lưu.
- [ ] Privacy suppression cho cohorts nhỏ, không suy số từ suppressed totals.

### 21.3. Khi so kênh và phiên bản

- [ ] So **cùng D7 contract** và ngày cài/seasonality phù hợp.
- [ ] Nêu rõ kênh Paid Search khác Paid Social nếu so hai ngày.
- [ ] Không lấy V0-vs-V1 trước-sau làm causal estimate tự động.
- [ ] Có per-device/OS/region/feature-exposure breakdown khi hợp lệ.
- [ ] Consent coverage giữa các nhóm có chênh lớn không?
- [ ] Attribution source/precision có ngang nhau không?
- [ ] Reinstall và account-switch composition có thay không?
- [ ] Startup/crash/onboarding bug có làm người dùng biến mất khỏi analytics?
- [ ] D7 overall có bị channel mix/Simpson effect che không?
- [ ] Sample size và uncertainty đủ để hỗ trợ nhận định không?
- [ ] Không tính pooled retention bằng simple average các rates.
- [ ] Không trộn aggregate SKAN postbacks vào user-level retained counts.
- [ ] Không tự gán Unknown thành Organic.
- [ ] Khi cần causal effect, thiết kế experiment/đối chứng hợp lệ.
- [ ] Ghi user impact và phương án tiếp tục thu evidence, không chỉ % tốt/xấu.

### 21.4. Khi xảy ra sự cố

- [ ] Version/SDK change có thể reset first-open không?
- [ ] Số app instances/known accounts/store aggregates khác nghĩa không?
- [ ] App crash/offline có làm thiếu D7 events không?
- [ ] Watermark, retry duplicates và event timestamp có đúng không?
- [ ] Consent prompt/selection đã đổi do bản V1 không?
- [ ] Missingness có liên quan channel/OS/engagement không?
- [ ] Attribution postbacks có trễ hoặc bị privacy threshold suppress không?
- [ ] Server/account join có nguy cơ leak data giữa A/B không?
- [ ] Không lấy quyền growth để xem raw note/media/tokens.
- [ ] Khi cần restatement, lưu revision và lý do.
- [ ] Khi thiếu evidence, nêu “chưa xác định” chứ không bịa retention.
- [ ] Nếu sản phẩm thực sự mất dữ liệu/lộ dữ liệu, activate incident containment.

### 21.5. Checklist câu hỏi trước một lời khẳng định

```text
Claim: "Paid Social D7 is better than Organic."

What exactly is "install"?
What is D0 and D7 (time zone / maturity)?
Is one unit an episode, account, device, or person?
How many records are consented? How many are unknown?
Are total N and observed n/r on the same population frame?
Do reinstall and upgrades change cohort membership?
What is the attribution source/method and unknown share?
Are channel, version, time and device mix confounded?
What is statistically or causally identifiable?
What would falsify the claimed conclusion?
Was any prohibited tracking used to fill missingness?
```

Nếu không trả lời được một vài câu quan trọng, hạ mức khẳng định thành **mô tả một tập quan sát** và đề xuất bước nghiên cứu tiếp.

## 22. Những sai lầm thường gặp và cách sửa

| Nhận định/việc làm sai | Vì sao sai | Cách sửa |
|---|---|---|
| “First open là người mới duy nhất” | Reinstall/reset/restore/multi-device tạo nhiều events | Ghi event/episode/account scope |
| “Store installs = SDK app instances” | Khác source, first launch, reinstall và consent | So nguồn và eligibility, không join mặc định |
| “Anonymous event này chắc là account A” | Không có link hợp pháp | Giữ UNLINKED, không fingerprint |
| “D7 không có event nghĩa user đã uninstall” | Có thể offline, opt-out, late, crash hoặc chỉ không mở D7 | Ghi NOT_OBSERVED, không suy uninstall |
| “D7 của cohort hôm qua bằng 0%” | Chưa đủ ngày quan sát | IMMATURE/N/A |
| “D7 là 7×24 giờ” | Có thể là calendar day | Nêu metric contract |
| “Retention tăng vì user mở 5 lần” | D7 tính distinct episodes, không phải số opens | Dedupe một episode một return |
| “App upgrade tạo một new install” | Update khác install episode | Freeze initial_build, event_build riêng |
| “User chạy V1 ở D7 tức được acquisition bằng V1” | Có thể được cài V0 rồi upgrade | Dùng initial build khi nói acquisition cohort |
| “App-instance ID luôn giữ qua reinstall” | OS/backup/SDK lifecycle khác | Không dùng làm person identity vĩnh viễn |
| “Một account = một người” | Shared account/multi-account | Nói known distinct accounts, không nói persons |
| “40 anonymous cộng 900 known = 940 người mới” | Anonymous có thể trùng/người nhiều events | Uncertainty/unlinkable |
| “Analytics/ATT denied = churn” | Quyền riêng tư khác hành vi | Mô tả missingness, không coi 0 activity |
| “ATT cho phép tracking thì marketing analytics luôn hợp lệ” | Scope/purpose/luật/choices khác nhau | Policy-specific gating |
| “Không consent thì r=0” | Không thu được không nghĩa không hoạt động | Unknown, bounds/sensitivity |
| “Tỷ lệ consent thấp chỉ làm sample ít” | Selection bias/MNAR có thể đổi kết luận | So coverage và bias |
| “Observed 60% = toàn cohort 60%” | Chỉ 40% Paid Social consent | Ghi 192/320, bounds 24–84% nếu N so được |
| “Bounds 24–84% là 95% confidence interval” | Bounds worst-case logic, không distribution model | Phân biệt bounds và CI |
| “Lấy midpoint bounds là best guess” | Không có giả định missingness | Dùng sensitivity scenarios, công bố assumptions |
| “Nhân retention với 1/consent rate sửa được bias” | Không đúng cơ chế chọn/mẫu số | Nghiên cứu MAR/positivity/IPW khi hợp lệ |
| “MCAR chắc đúng vì SDK sample ngẫu nhiên” | Consent choice không nhất thiết ngẫu nhiên | Kiểm selection, có thể MNAR |
| “Unknown attribution là Organic” | Không có chứng cứ kênh | Unknown riêng |
| “iOS postback aggregate cho biết user campaign” | Bảo vệ privacy, không user join | Aggregate-level analysis |
| “Đường link ghi paid nên install là paid” | Query string/last touch chưa đủ | Source validation/window rules |
| “Tổng paid clicks = installs” | Conversion funnel và source khác | Phân tầng impressions/clicks/install/open |
| “Cộng cả first-touch và last-touch installs” | Double-count attributed credit | Attribution methodology rõ |
| “V1 Paid Social cao hơn V0 Paid Search do code V1” | Channel/time/version confounded | Comparability/causal design |
| “Một số p-value nhỏ chứng minh campaign tốt” | Sampling bias/confounding còn | Review assumptions/uncertainty |
| “D30 mới chưa có activity là 0%” | Right censoring | Maturity/watermark gate |
| “Event ingest D9 chắc user hoạt động D9” | Offline delayed upload | Event-time + ingest-time + watermark |
| “Source watermark mới nghĩa đã biết hết” | Consent exclusion/correction vẫn còn | Maturity + coverage + data quality |
| “Lấy trung bình 4 tỷ lệ ra pooled retention” | Khác denominators | Sum numerator/sum denominator cùng scope |
| “Overall giảm chứng minh mọi channel giảm” | Simpson/composition bias | Stratify by channel/intent |
| “User đã revoke nhưng vẫn được thu cho D7” | Vi phạm consent choice/policy | Stop collection và xử lý deletion |
| “Ẩn bucket nhỏ rồi suy số từ total−visible” | Có thể tái nhận diện | Privacy-aware complementary suppression |
| “Dùng account token làm campaign tag dễ nối hơn” | Lộ định danh/khóa, mục đích sai | Opaque scoped refs, aggregate |
| “Analytics lỗi thì app không được lưu nháp” | Trộn optional telemetry với chức năng chính | Separate pipelines |
| “Sửa dashboard bằng cách xóa events khó giải thích” | Mất provenance và tạo false result | Versioned restatement/audit |
| “Một SDK trên iPhone giống Android nên schema mặc định tương đương” | Platform/store/privacy khác | Metric contracts per platform |
| “Một lần QA SQL pass chứng minh kênh thắng” | Tests chỉ kiểm logic fixture | Production source and inference review |

### 22.1. Báo cáo thế nào khi số đo và reality không đồng nhất?

Ví dụ copy viết chưa tốt:

> “Paid Social D7 retention 60%, hơn Organic 20%, đề nghị tăng ngân sách ngay.”

Viết lại có căn cứ:

> “Trong fixture ngày 08/03, **192/320 consented Paid Social installation episodes** có activity D7, tương ứng **60%**, còn Organic là **384/960=40%**. Paid Social chỉ có **40% consent coverage** so với Organic **80%**; total-population bounds trong giả định tương thích là **24–84% vs 32–52%**, chồng lấn. Chưa thể khẳng định ranking population hoặc hiệu ứng kênh; cần kiểm attribution, reinstall và selection bias trước khi thay ngân sách.”

Đó không phải ngụy biện “mọi thứ đều chưa biết”; chúng ta vẫn biết **retention trong mẫu consented** và biết **chính xác phần nào chưa nhận diện được**.

### 22.2. Không đổi metric định nghĩa để đạt KPI

Nếu D7 thấp, có thể bị cám dỗ:

- Đổi `meaningful_active` thành background push receipt.
- Đếm mọi app opens/session events thay distinct episodes.
- Bỏ những episodes không consent khỏi numerator nhưng vẫn tuyên bố total-population.
- Chuyển từ D7 day-exact sang rolling D1–D7 mà giữ tên D7.
- Chuyển initial build sang event build để “xóa” cohort V0 kém.
- Tự gán unknown campaign vào Organic.

Đây là **thay đổi định nghĩa**, không phải tăng trưởng thực. Nếu có lý do tốt để cải tiến metric, version lại hợp đồng và backfill hợp pháp/đánh dấu không so được; giữ báo cáo lịch sử minh bạch.

### 22.3. Reinstall đôi khi là chỉ báo lỗi sản phẩm

Một làn sóng reinstall sau update có thể đến từ:

- App crash liên tục hoặc dữ liệu cache hỏng.
- Users hy vọng sửa lỗi bằng cài lại.
- OS storage pressure/MDM reset.
- SDK instance reset dù không thật uninstall.
- Campaign khuyến khích cài lại/re-engage.

Phân tích dưới hai trục:

1. **Product health:** startup, crash, data integrity, support tickets, account restore.
2. **Measurement identity:** old/new episode IDs và known reinstall signals **chỉ khi được phép**.

Không báo growth new users tăng vì reinstall spike. Đồng thời đừng xóa hoặc tự nối anonymous IDs để làm chart mượt; nêu uncertainty.

### 22.4. Consent opt-out không tạo quyền trì hoãn nội dung

Một app yêu cầu consent analytics trước khi cho tạo note ngoại tuyến có thể dẫn đến **coercion** và thiên lệch dữ liệu; lựa chọn consent phải rõ, đúng quy định/chính sách. Khi optional analytics bị từ chối, workflow lưu ghi chú, ảnh offline và sync phải tiếp tục theo mục đích dịch vụ. Analytics SDK không được block Application/Scene startup chỉ vì chờ attribution hay ID.

### 22.5. Khi kênh organic vừa có organic và unknown

Provider A gọi “Organic” nếu không thấy paid match, provider B có bucket “Unattributed”. Không được ghép hai metric fields không cùng định nghĩa:

```text
Provider A: organic = everything not paid-attributed
Provider B: organic = verified organic subset
Provider B: unknown = unattributed/limited data

Wrong:
  compare A.organic and B.organic as identical populations

Better:
  harmonize documented taxonomy if possible
  otherwise present source-specific values
```

Harmonization có thể giảm chi tiết/khiến số liệu không thể so; không tự bịa attribution precision của nguồn A.

### 22.6. Dùng kết quả cohort để cải thiện sản phẩm

Với tư cách mobile engineer, cohort analysis có thể hướng công việc như:

- Nhóm Android low-RAM có ít D1 activations vì cold start quá chậm.
- Người mở note lần đầu bị permission prompt chặn flow.
- Offline drafts không restore được sau reinstall, gây churn.
- Một chiến dịch dẫn tới users ít nhu cầu dùng app, cần rõ onboarding value.
- V1 tạo migration lỗi cho users đã có nhiều ảnh, ảnh hưởng D7.

Đây là **giả thuyết điều tra**, không khẳng định qua bảng COH-207. Kết hợp crash/performance metrics, UX research, support feedback và controlled testing có quyền; không thay dữ liệu bằng câu chuyện hấp dẫn nhưng chưa được kiểm.

### 22.7. Tín hiệu cần thấy trước khi hành động lớn

Một quyết định thay onboarding, tăng marketing spend hoặc tăng rollout nên xem:

1. **Cohort quality:** dữ liệu mature, schema ổn, event dedupe và source validated.
2. **Coverage:** tỷ lệ consent và unknown attribution theo các nhóm cần so.
3. **Comparability:** cùng date/channel/OS/device/initial build và selection limitations.
4. **User outcomes:** activation, D1/D7, hữu ích của app, data loss/performance.
5. **Uncertainty:** bounds, sampling error, MNAR sensitivity và snapshot revisions.
6. **Safety/privacy:** không ép consent, không deanonymize, không dùng PII trái mục đích.
7. **Evidence path:** theo dõi A/B test hoặc nghiên cứu tiếp trong scope được phê duyệt.

Khi thiếu bằng chứng, ra quyết định nhỏ có thể đảo/đánh giá lại với guardrails là hợp lý hơn việc tuyên bố chắc chắn một channel “thắng”.

## 23. Câu hỏi tự kiểm tra

1. Cohort theo thời điểm cài khác cohort theo signup hoặc first meaningful action ở chỗ nào?
2. Vì sao store download date và app `first_open` date không mặc định trùng nhau?
3. Một lần install episode, app instance, device, account và người thật là các đơn vị khác nhau thế nào?
4. “D7 calendar UTC retention” và “rolling 168-hour retention” có cùng nghĩa không?
5. Với cohort 2030-03-01, D7 calendar UTC bắt đầu và kết thúc thời điểm nào?
6. Với cohort 2030-03-08, D7 calendar UTC bắt đầu/kết thúc thời điểm nào?
7. Tại sao cohort 2030-03-10 chưa mature D7 ở watermark 2030-03-16 00 UTC?
8. D30 calendar UTC của cohort 2030-03-08 nằm ở ngày nào?
9. Vì sao phải lưu `event_occurred_at` và `ingested_at` riêng khi thiết bị offline?
10. Nếu một episode có 5 events trong D7, nên tính mấy D7 returns?
11. Vì sao silent push/background worker không tự là meaningful activity của người dùng?
12. Nếu có 1.000 store downloads, có thể coi là 1.000 consented app-instance IDs không?
13. Tại sao người mới đăng ký hôm nay nhưng cài app tuần trước thuộc hai loại cohort khác nhau?
14. Trong `COH-207`, consent coverage của Organic ngày 01/03 là bao nhiêu?
15. Organic 01/03 có 320 D7 returns/800 consenting episodes, observed retention bao nhiêu?
16. Với Organic 01/03 tổng N=1.000, n=800, r=320, bounds toàn cohort là gì?
17. Paid Search 01/03 n=300/N=600, r=150: coverage và observed retention là bao nhiêu?
18. Với Paid Search 01/03, logical bounds D7 nếu N tương thích là gì?
19. Organic 08/03 n=960/N=1.200, r=384: coverage và observed retention là bao nhiêu?
20. Paid Social 08/03 n=320/N=800, r=192: coverage và observed retention là bao nhiêu?
21. Tính logical bounds của Paid Social ngày 08/03; vì sao khoảng rộng?
22. Observed Paid Social 60% so Organic 40% chênh bao nhiêu điểm phần trăm và phần trăm tương đối?
23. Bounds 24–84% và 32–52% chồng lấn cho biết điều gì, không cho biết điều gì?
24. Vì sao logical bounds từ missing consent không phải confidence interval 95%?
25. Khi source total N là downloads nhưng n là app first opens không nối tương thích, có được tính coverage/bounds không?
26. Trong toàn bảng `COH-207` có bao nhiêu total, consented và observed D7 returned episodes?
27. Tính observed pooled D7 trong nhóm consenting; vì sao không dùng trung bình 47,5%?
28. Bounds tổng bảng với N=3.600, n=2.380, r=1.046 là bao nhiêu nếu giả định hợp lệ?
29. MCAR, MAR và MNAR khác nhau thế nào khi users tự chọn consent?
30. Tại sao reweighting theo device class không thể tự sửa mọi MNAR?
31. Nếu consent được cấp vào D3, ta có thể suy người đó không hoạt động D1 không?
32. ATT status trên iOS có phải một proxy đơn giản cho optional product analytics consent không?
33. SKAdNetwork/AdAttributionKit aggregate có thể gắn trực tiếp vào từng app user không?
34. Google Play Install Referrer có cung cấp attribution cho mọi Android install, kể cả sideload không?
35. Vì sao Unknown/Unattributed không được tự gán thành Organic?
36. First-touch và last-touch attribution có thể gán một episode cho hai kênh khác nhau thế nào?
37. Cái gì cần lưu để biết channel label đã được provider sửa sau khi báo cáo công bố?
38. Một app update V0→V1 có tự tạo một new install episode không?
39. Trong `UPGRADE-207`, initial V0 D7 retention là bao nhiêu khi 400/1.000 quay lại?
40. Tại sao 250 users chạy V1 ở D7 không phải 250 “V1 new installers retained”?
41. Trong `REINSTALL-207`, 1.000 first-open events có bao nhiêu known distinct authenticated accounts?
42. Vì sao không thể cộng 40 anonymous events thành 40 unique people mới?
43. Khi một thiết bị logout account A rồi login B, phải xử lý event identity như thế nào?
44. Vì sao Keychain/Android backup không được coi là identity ổn định qua reinstall cho growth tracking?
45. Trong `MIX-207`, V1 tốt hơn từng tier nhưng overall giảm có thể do điều gì?
46. Tính overall V0 và V1 của `MIX-207` và giải thích Simpson's paradox.
47. Điều kiện tối thiểu nào để SQL D7 retention có đúng numerator và denominator?
48. Sau analytics consent revoke hoặc yêu cầu deletion, pipeline và cohort snapshot cần làm gì?
49. Khi một dashboard báo Paid Social D7=60% nhưng coverage=40%, product nên trình bày kết luận thế nào?
50. Trước khi nói một kênh hoặc version **gây tăng retention**, cần kiểm cohort maturity, consent bias, reinstall/identity, attribution quality, confounding và thiết kế nghiên cứu gì?

## 24. Kết luận: tỷ lệ giữ chân chỉ có ý nghĩa khi biết mình đã quan sát ai

Đo tăng trưởng di động đáng tin không phải phép chia “số người quay lại / số lượt cài” một cách máy móc. Đó là chuỗi định nghĩa và bằng chứng:

```text
MOBILE DISTRIBUTION & ACQUISITION
  store installs / campaign attribution / aggregate postbacks
              |
              v
CHOOSE COHORT UNIT AND D0
  install episode / first observed open / known account
  install UTC date + channel evidence + initial exact build
              |
              v
PERMITTED MEASUREMENT
  scope of analytics consent and collection
  app meaningful activity / D1-D7-D30 events
              |
              v
IDENTITY AND VERSION CORRECTNESS
  reinstall/restore/anonymous/multi-device limitations
  initial_build stays fixed; event_build may change
              |
              v
WINDOW AND SOURCE VALIDITY
  D7 maturity + UTC watermark + late arrivals + dedupe
  attribution snapshot + source definitions + privacy
              |
              v
COHORT REPORT
  consenting n and retained r
  comparable total N only when justified
  coverage + observed retention + valid bounds/uncertainty
              |
              v
DECISION
  distinguish descriptive evidence from causal claims
  compare channel/time/version/device mix
  design privacy-safe follow-up/experiment
```

Trong fixture `COH-207`, Organic ngày 08/03 có **384/960=40%** D7 retention quan sát ở nhóm consented, với **80% consent coverage**. Paid Social cùng ngày có **192/320=60%** nhưng chỉ **40% consent coverage**. Hai tỷ lệ **60% và 40%** không đủ khẳng định hiệu quả toàn population: nếu N/n/r có cùng định nghĩa episode thì logical bounds là **Paid Social 24–84%** và **Organic 32–52%**; nếu N từ store không so được với n của SDK, ngay cả bounds đó cũng **không được tính**.

Trên toàn bảng giả định, **3.600 tổng episodes** và **2.380 consenting episodes** cho **1.046 D7 returns đã quan sát**. Observed pooled D7 là khoảng **43,95%**, trong khi logical total bounds có thể từ **29,06% đến 62,94%** dưới giả định mạnh về cùng population. Đây **không** là retention thực của sản phẩm, càng không chứng minh Paid Social tốt hơn, vì thiếu consent có thể **MNAR**, kênh và phiên bản cùng thay theo thời gian, và người dùng có thể cài lại.

Fixture `REINSTALL-207` cũng cho thấy **1.000 `first_open` events** không phải 1.000 người mới: có **900 known distinct accounts**, 60 reinstall-extra events của accounts đã biết và 40 anonymous events không nối được. Fixture `UPGRADE-207` cho thấy một cohort cài **V0** có D7 retention **400/1.000=40%**, dù 250 returners đã chạy **V1** vào D7: **initial-build cohort không được đổi theo event build**. Một cohort D30 chưa đủ thời gian phải là **IMMATURE**, không phải 0%.

Với Android/iOS native, những khác biệt về Google Play attribution, iOS ATT/privacy-preserving postbacks, app-instance lifecycle, store release, background work và cách thu analytics đòi **phân tích theo platform và nguồn**, không ép mọi số thành một bảng user-level. Với Flutter, React Native hay Kotlin Multiplatform, code nghiệp vụ có thể dùng chung nhưng app builds, SDK identity, attribution và privacy choices vẫn cần được kiểm trên từng nền tảng. Việc tăng trưởng không được đánh đổi bằng fingerprinting người từ chối consent, lưu dữ liệu ghi chú/ảnh vào events hoặc gây lỗi khi SDK analytics bị tắt.

Các thời điểm **2030-03-01/08**, app/builds, các IDs `COH-207`/`REINSTALL-207`/`UPGRADE-207`/`MIX-207`, 12 bài tập A–L, toàn bộ số liệu/assumptions, và **80 ca COH-01…COH-80** đều là **synthetic**, không khẳng định đã chạy query, SDK, thử nghiệm hay lấy dữ liệu marketing thật. Đoạn SQL/Kotlin/Swift trong bài là mẫu học tập chưa được biên dịch/chạy.

**Nguyên tắc cuối:** khi so cohort theo **ngày cài × kênh × phiên bản**, phải **giữ đúng mẫu số, đúng ngày D7 đã trưởng thành, đúng đơn vị episode/account, đúng nguồn attribution và đúng quyền quan sát**. Khi không biết hành vi của người không consent hoặc không biết một lượt mở có phải reinstall, cách làm đúng là **công bố giới hạn đo, khoảng bất định và phương án nghiên cứu tiếp** — không biến điều chưa quan sát được thành câu trả lời chắc chắn.











