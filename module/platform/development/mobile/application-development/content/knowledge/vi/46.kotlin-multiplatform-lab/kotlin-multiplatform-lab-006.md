# So sánh kích thước bản dựng, thời gian sửa lỗi và công sức bảo trì trước khi mở rộng phạm vi chia sẻ

## Mục tiêu thực hành

Sau bài lab, người học có thể:

1. Thiết lập baseline native và candidate Kotlin Multiplatform (KMP) có cùng chức năng, cấu hình và điều kiện đo.
2. Phân biệt kích thước artifact, dung lượng tải về theo thiết bị và dung lượng sau cài đặt.
3. Đo thời gian chẩn đoán và sửa lỗi bằng định nghĩa active engineering time nhất quán.
4. Đo công sức bảo trì theo nhóm công việc, tránh tính trùng thời gian debug và thời gian chờ.
5. Chuẩn hóa số đo thành tỷ lệ thay đổi, median, paired comparison và chi phí trên mỗi lần phát hành.
6. Nhận diện sai lệch do build cache, symbols, asset, architecture slice, minification, test coverage và khác biệt toolchain.
7. Xây dựng bảng scorecard có trọng số nhưng vẫn giữ các hard gates về chất lượng, kích thước và độ tin cậy.
8. Quyết định phần logic nào nên chuyển vào commonMain, phần nào tiếp tục thuộc native adapters.
9. Đề xuất thử nghiệm có giới hạn, theo dõi sau phát hành và điều kiện rollback.
10. Trình bày quyết định GO, CONDITIONAL GO, HOLD hoặc NO GO bằng evidence có thể kiểm tra lại.

Bài thuộc chương **Kotlin Multiplatform thực hành** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module bao gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ offline, tác vụ nền và đánh giá giải pháp đa nền tảng. Lab tập trung vào quyết định kỹ thuật có thể kiểm chứng: **có nên mở rộng phạm vi chia sẻ mã sau khi đo kích thước bản dựng, thời gian sửa lỗi và công sức bảo trì hay không?**

> **Nguyên tắc của lab:** Không mở rộng code sharing chỉ vì tỷ lệ dòng code dùng chung tăng. Chỉ mở rộng khi cùng một chức năng được so sánh công bằng, số đo có nguồn gốc rõ, lợi ích bảo trì đủ lớn và chi phí mới về binary, debugging, interop cùng lifecycle nằm trong giới hạn chấp nhận.

**Phạm vi và giả định:** Không có fixture nghiệp vụ bổ sung được cung cấp. Toàn bộ tên dự án, số đo, số lần phát hành, thời gian, incident và kết quả quyết định dưới đây là dữ liệu tổng hợp giả lập cho bài tập, không phải kết quả đo của một ứng dụng đang chạy. `SPECIAL_NOTE` được cung cấp rỗng; không có ràng buộc riêng nào được tự bổ sung. Không có build, thiết bị hay hệ thống phát hành thực tế nào được chạy trong quá trình soạn bài.

## 1. Bối cảnh: có nên chia sẻ thêm logic FieldNotes?

### 1.1. Dự án giả lập

FieldNotes là ứng dụng ghi chú công việc hiện trường:

- Android app dùng Kotlin, Jetpack Compose và WorkManager.
- iOS app dùng Swift, SwiftUI và background scheduling của iOS.
- Hai app có cùng nghiệp vụ: tạo ghi chú offline, validation, phát hiện revision conflict và đồng bộ.
- Mỗi nền tảng giữ UI, permission, storage driver, secure credential, notification và background scheduler.
- Shared KMP module hiện có một số model và validator; nhóm đang cân nhắc chuyển thêm conflict policy và sync use case vào commonMain.

Nhóm cần trả lời ba câu hỏi trước khi tăng phạm vi chia sẻ:

1. Binary có tăng đến mức ảnh hưởng download/install hoặc giới hạn phân phối không?
2. Thời gian điều tra và sửa lỗi có giảm khi logic chỉ còn một implementation, hay interop tạo thêm loại lỗi mới?
3. Công sức bảo trì định kỳ có giảm sau khi tính cả native adapters, contract tests và nâng cấp Kotlin/Xcode không?

### 1.2. Hai phương án so sánh

| Phương án | Mô tả |
| --- | --- |
| **NATIVE-DUP** | Android và iOS giữ hai implementation nghiệp vụ tương đương; mỗi app có test và release pipeline riêng |
| **KMP-CANDIDATE** | Chuyển model, validation, conflict policy và sync orchestration thuần sang commonMain; UI, storage, network engine, permission và background scheduler vẫn native |

Không giả định KMP luôn nhỏ hơn hoặc nhanh hơn. Framework, runtime, linker, dependency và symbol export có thể làm binary tăng; một shared bug có thể tác động cả hai nền tảng; native adapter và toolchain interop cũng có thể tăng thời gian debug.

### 1.3. Phạm vi tính năng được khóa

Để so sánh có ý nghĩa, hai phương án phải cùng cung cấp:

- Tạo và sửa ghi chú offline.
- Validate title/body theo cùng business rules.
- Lưu pending edit bền vững.
- Dùng server revision để ngăn stale write.
- Merge field độc lập và giữ conflict cùng field để người dùng quyết định.
- Retry idempotent sau timeout.
- Hiển thị trạng thái saved locally, syncing, conflict và synced.
- Account isolation và authorization ở backend.

Không được so baseline thiếu conflict handling với candidate đã có conflict handling rồi kết luận binary tăng do KMP hoặc debug nhanh hơn nhờ shared code.

### 1.4. Đơn vị so sánh

- Binary: mỗi nền tảng được đo riêng trên cùng device profile và cùng cách tính.
- Debugging: cùng loại incident, cùng định nghĩa thời gian và cùng mức độ nghiêm trọng.
- Maintenance: giờ công thực tế trong các chu kỳ có độ dài tương đương, phân loại cùng quy tắc.
- Release quality: cùng acceptance criteria, crash/error telemetry và test coverage.

### 1.5. Dữ liệu tổng hợp của lab

| Nhóm dữ liệu | Cỡ mẫu giả lập | Mục đích |
| --- | ---: | --- |
| Release size | 3 release builds/target/phương án | Median download và installed size |
| Debug incidents | 6 cặp incident tương đương | Active time đến verified fix |
| Maintenance | 2 chu kỳ 4 tuần/phương án | Giờ công định kỳ đã chuẩn hóa |
| Platforms | 2 | Android và iOS |
| Decision dimensions | 3 | Size, debugging, maintenance |

Cỡ mẫu nhỏ đủ để thực hành phép tính và cách đọc trade-off; không đủ để khẳng định quan hệ nhân quả hoặc dự báo chắc chắn cho mọi sản phẩm.

## 2. Thiết kế phép đo công bằng

### 2.1. Khóa biến trước khi đo

Trước khi tạo baseline/candidate, ghi lại:

- Git commit và dependency lock state.
- Kotlin, Kotlin Gradle Plugin, Gradle, Android Gradle Plugin, JDK.
- Xcode, Swift, iOS deployment target và Android min/target SDK.
- Build type/flavor, optimization, minification, stripping và signing mode.
- Danh sách tính năng, API schema, assets, localization và feature flags.
- Device profile: model/OS/ABI/architecture và cấu hình App Thinning.
- Test suite, symbol files, build pipeline và cache policy.

Nếu candidate đổi Kotlin/Xcode version đồng thời đổi logic, kết quả khó chỉ ra nguyên nhân. Có thể chạy một thí nghiệm riêng cho nâng cấp toolchain, nhưng phải ghi rõ đó là biến độc lập.

### 2.2. Chia hai nhóm build

**Release measurement** dùng artifact được cấu hình như bản phát hành:

- Cùng release flavor và optimization.
- Cùng resource/assets và feature flags.
- Cùng kiến trúc thiết bị mục tiêu.
- Cùng signing policy hoặc cấu hình tương đương.
- Build từ clean checkout/clean output theo quy trình đã thống nhất.

**Debugging measurement** dùng symbolication và debug information tương ứng với incident:

- Giữ mapping file/dSYM của đúng build.
- Không so stack trace đã symbolicate với stack trace chưa symbolicate.
- Không dùng debug build ở một nhóm và release build ở nhóm còn lại nếu loại incident khác nhau.

### 2.3. Lặp đo và chọn thống kê

Với kích thước artifact, tạo ba release builds độc lập trên cùng pipeline và lấy median. Ghi cả ba giá trị để thấy độ dao động. Không chỉ giữ giá trị nhỏ nhất.

Với debugging, dùng các incident tương đương theo cặp. Ghi active hours từng incident, sau đó tính median và mức thay đổi theo cặp. Một incident bất thường cần được giải thích, không tự loại bỏ để làm đẹp kết quả.

Với maintenance, ghi time log theo task và chu kỳ. Tính tổng giờ công trên cùng số tuần; không quy đổi một sprint 3 tuần với một sprint 5 tuần thành tổng tuyệt đối rồi so trực tiếp.

### 2.4. Không trộn ba loại thời gian

| Loại | Bao gồm | Không bao gồm |
| --- | --- | --- |
| Build measurement | Thời gian pipeline cần để tạo artifact và số byte output | Giờ người debug incident |
| Debugging | Active engineering time từ triage đến verified fix | Thời gian chờ người dùng, store review, network hoặc CI queue nếu không có kỹ sư xử lý |
| Maintenance | Giờ công cho routine change, review, test upkeep, dependency/toolchain upgrade | Sáu incident đã tính riêng trong debug sample |

Nếu cùng một task có cả debug và maintenance, chỉ phân bổ một lần theo mục đích chính đã thống nhất; ghi chú cách xử lý trong measurement log.

### 2.5. Điều kiện dừng phép đo

Không công bố kết quả nếu:

- Baseline/candidate có chức năng khác nhau.
- Một target dùng build Release còn target kia dùng Debug.
- Missing symbols làm thời gian debugging không so sánh được.
- Một nhóm không có đủ incident tương đương.
- Maintenance time log không tách được feature work khỏi chờ đợi hoặc support.
- Một thay đổi lớn về dependency/toolchain chưa được ghi nhận.

Trong trường hợp thiếu evidence, ghi **BLOCKED/NOT MEASURED**, không tự điền số 0.

## 3. Đo kích thước bản dựng

### 3.1. Ba khái niệm khác nhau

**Artifact size** là kích thước file build đầu ra mà nhóm lưu trữ hoặc upload. Nó hữu ích cho CI/artifact storage nhưng không nhất thiết là kích thước người dùng tải.

**Delivered/download size** là lượng dữ liệu phân phối tới cấu hình thiết bị cụ thể sau khi store/bundle system chọn architecture, resources và splits phù hợp. Đây là số gần nhất để đánh giá trải nghiệm tải về.

**Installed footprint** là dung lượng ứng dụng chiếm trên thiết bị sau cài đặt. Nó có thể khác download size do giải nén, framework, resources và dữ liệu cài đặt.

Không so trực tiếp AAB với IPA hoặc universal APK với thinned iOS variant. So cùng loại số đo trong từng nền tảng; sau đó trình bày Android và iOS song song.

Trong fixture, MB dùng đơn vị thập phân (1 MB = 1.000.000 bytes). Installed footprint được đo sau fresh install trước khi tạo user content; báo riêng app data/cache nếu muốn phân tích storage runtime. Không gộp cache hoặc user files vào installed app size nếu baseline và candidate không cùng trạng thái.

### 3.2. Android measurement

Với Android:

1. Tạo AAB Release cùng flavor/manifest/resources.
2. Sinh device-specific APK set bằng cùng device specification hoặc dùng báo cáo phân phối tương ứng.
3. Ghi download size của split APK set dành cho cùng ABI, density và SDK.
4. Cài trên cùng device profile, đo installed footprint sau khi hoàn tất cài đặt.
5. Lưu APK Analyzer output, bundletool/device spec và artifact hash.

Không lấy kích thước AAB làm download size mặc định. AAB là định dạng publish; Google Play có thể tạo split khác nhau cho từng thiết bị.

### 3.3. iOS measurement

Với iOS:

1. Archive Release cùng deployment target và cấu hình signing.
2. Dùng App Store Connect/App Thinning hoặc quy trình xuất thinned variant phù hợp để xác định delivered size.
3. Cài cùng app variant trên cùng model/OS và đo installed footprint.
4. Lưu archive/build number, thinned size report và dSYM UUID.
5. Không cộng dSYM vào app download size; giữ symbols riêng để phục vụ debugging.

IPA lưu trong CI có thể không bằng kích thước app sau App Store thinning. Ghi rõ đang báo archive, IPA, thinned download hay installed footprint.

### 3.4. Fixture kích thước Android

Các giá trị sau là median giả lập của ba Release builds cho cùng device profile:

| Chỉ số | NATIVE-DUP | KMP-CANDIDATE | Chênh lệch tuyệt đối | Chênh lệch % |
| --- | ---: | ---: | ---: | ---: |
| Delivered/download | 42.0 MB | 43.4 MB | +1.4 MB | +3.33% |
| Installed footprint | 96.0 MB | 97.2 MB | +1.2 MB | +1.25% |

### 3.5. Fixture kích thước iOS

Các giá trị sau là median giả lập của ba Release builds đã chọn cùng App Thinning/device profile:

| Chỉ số | NATIVE-DUP | KMP-CANDIDATE | Chênh lệch tuyệt đối | Chênh lệch % |
| --- | ---: | ---: | ---: | ---: |
| Delivered/download | 38.5 MB | 39.2 MB | +0.7 MB | +1.82% |
| Installed footprint | 82.0 MB | 82.8 MB | +0.8 MB | +0.98% |

### Raw observations tạo ra median

Để phép tính có thể kiểm tra lại, fixture giả lập dùng các lần đo sau:

| Platform/metric | NATIVE-DUP runs (MB) | Median | KMP-CANDIDATE runs (MB) | Median |
| --- | --- | ---: | --- | ---: |
| Android delivered | 41.9, 42.0, 42.1 | 42.0 | 43.3, 43.4, 43.5 | 43.4 |
| Android installed | 95.8, 96.0, 96.2 | 96.0 | 97.0, 97.2, 97.4 | 97.2 |
| iOS delivered | 38.4, 38.5, 38.6 | 38.5 | 39.1, 39.2, 39.3 | 39.2 |
| iOS installed | 81.8, 82.0, 82.2 | 82.0 | 82.6, 82.8, 83.0 | 82.8 |

Các raw observations chỉ là fixture toán học để học cách tính median. Trong thí nghiệm thật, lưu byte count chính xác và report gốc; làm tròn MB chỉ ở lớp trình bày.

### 3.6. Công thức chênh lệch

Với baseline là B và candidate là C:

$$
\Delta_{abs}=C-B
$$

$$
\Delta_{\%}=\frac{C-B}{B}\times100
$$

Giá trị dương nghĩa là candidate lớn hơn; giá trị âm nghĩa là candidate nhỏ hơn. Không gọi một mức tăng là “nhẹ” nếu chưa đối chiếu giới hạn sản phẩm, thị trường và ngân sách binary.

### 3.7. Ví dụ tính Android download

$$
\Delta_{abs}=43.4-42.0=1.4\ MB
$$

$$
\Delta_{\%}=\frac{1.4}{42.0}\times100\approx3.33\%
$$

KMP candidate tăng 1.4 MB, tương đương khoảng 3.33% so với native baseline trên device profile của fixture.

### 3.8. Ví dụ tính iOS download

$$
\Delta_{abs}=39.2-38.5=0.7\ MB
$$

$$
\Delta_{\%}=\frac{0.7}{38.5}\times100\approx1.82\%
$$

KMP candidate tăng 0.7 MB, tương đương khoảng 1.82%.

### 3.9. Diễn giải

- Download size tăng ở cả hai nền tảng.
- Mức tăng giả lập vẫn dưới guardrail 5% và dưới 2 MB cho từng target.
- Installed footprint tăng dưới 1.3%.
- Chỉ từ các số đo này chưa thể kết luận KMP là lựa chọn tốt; cần đọc cùng debug time, maintenance effort, startup/memory và quality gates.

### 3.10. Những yếu tố làm binary tăng

- Kotlin/Native runtime hoặc framework support.
- Transitive dependencies được đưa vào shared framework.
- Linker không loại được symbol/dead code như kỳ vọng.
- Duplicate resource hoặc localization được đóng gói nhiều lần.
- Static/dynamic linkage và framework packaging.
- Debug symbols bị tính nhầm vào archive.
- Architecture slices không được thinning.
- Asset/font/media không được tối ưu.

### 3.11. Những yếu tố làm phép đo sai

- So universal APK với device-specific split.
- So AAB size với thinned iOS download size.
- So build có symbols với build đã strip.
- Một app bật minification, app kia tắt.
- Asset/locale/feature flag khác nhau.
- Build cache hoặc compression pipeline khác nhau.
- Lấy giá trị thấp nhất trong ba lần thay vì median.

### 3.12. Artifact evidence bundle

Mỗi build measurement cần:

~~~text
project / commit / variant / build number
platform / device model / OS / ABI / density
Kotlin / KGP / Gradle / AGP / Xcode / Swift versions
artifact type / artifact SHA-256
delivered size / installed footprint / unit
thinning or split report
symbols location / dSYM UUID / mapping file reference
measurement date / pipeline / operator
~~~

Không ghi “download size” nếu evidence chỉ có kích thước archive hoặc file upload.

## 4. Đo thời gian sửa lỗi

### 4.1. Định nghĩa debugging time

Trong lab, debugging time là **active engineering hours** từ lúc kỹ sư bắt đầu triage một incident đủ thông tin đến khi fix đã được xác minh bằng test/reproduction. Ghi riêng:

- Triage và tái hiện.
- Thu thập log, stack trace và symbolication.
- Khoanh vùng nguyên nhân.
- Sửa code/configuration.
- Viết hoặc cập nhật regression test.
- Chạy verification và review cần thiết để xác nhận fix.

Không tính thời gian chờ CI, chờ người dùng gửi thêm thông tin, chờ store review hoặc chờ thiết bị nếu kỹ sư không làm việc trong khoảng đó. Nếu có người làm việc song song, cộng person-hours, không lấy elapsed wall-clock làm giờ công.

### 4.2. Vì sao cần matched incidents?

So tổng số giờ debug trong hai tháng không công bằng nếu một tháng có nhiều crash nghiêm trọng hơn. Tạo các cặp incident cùng nhóm nguyên nhân và mức độ:

- Validation mismatch.
- Offline merge duplicate.
- Stale revision conflict.
- Background retry.
- Swift/Kotlin interop crash.
- Account switch/stale callback.

Mỗi cặp cần có severity, điều kiện tái hiện, scope chức năng và tiêu chí “verified fix” tương đương. Nếu candidate có incident mới do KMP boundary, không được loại khỏi mẫu chỉ vì nó bất tiện.

### 4.3. Fixture debugging

Đơn vị là giờ công kỹ sư. Các cặp incident dưới đây là dữ liệu tổng hợp:

| Incident pair | Nhóm lỗi | NATIVE-DUP (h) | KMP-CANDIDATE (h) | Chênh lệch C - B (h) |
| --- | --- | ---: | ---: | ---: |
| DBG-01 | Validation mismatch | 2.0 | 1.5 | -0.5 |
| DBG-02 | Offline merge duplicate | 1.5 | 1.3 | -0.2 |
| DBG-03 | Stale revision conflict | 2.5 | 1.8 | -0.7 |
| DBG-04 | Background retry | 1.8 | 1.6 | -0.2 |
| DBG-05 | Swift/Kotlin interop crash | 2.2 | 2.7 | +0.5 |
| DBG-06 | Account switch/stale callback | 1.7 | 1.4 | -0.3 |

Số âm nghĩa là candidate cần ít giờ hơn. Số dương nghĩa là candidate cần nhiều giờ hơn.

### 4.4. Phân biệt time-to-diagnose và time-to-verified-fix

Có thể ghi thêm hai mốc:

- **Time to diagnose:** từ lúc bắt đầu triage đến khi xác định nguyên nhân gốc và vị trí lỗi.
- **Time to verified fix:** từ lúc bắt đầu triage đến khi regression test/reproduction xác nhận lỗi đã được sửa.

KPI chính trong lab là time-to-verified-fix vì chỉ “đã tìm thấy dòng code” chưa làm incident kết thúc. Hai mốc phụ giúp xác định KMP giảm thời gian tìm nguyên nhân nhưng tăng thời gian sửa interop, hoặc ngược lại.

### 4.5. Quy tắc kết thúc incident

Chỉ đóng incident khi:

1. Có reproduction hoặc mô tả đủ cụ thể.
2. Root cause được ghi.
3. Fix đã được review.
4. Regression test hoặc kiểm chứng tương ứng pass.
5. Build/platform/version liên quan được ghi.
6. Nếu là lỗi cross-platform, cả target chịu ảnh hưởng đã được kiểm.

Không dừng đồng hồ khi mới có workaround chưa được kiểm chứng, trừ khi báo riêng thời gian workaround và thời gian permanent fix.

## 5. Tính toán debugging time

### 5.1. Tổng giờ và trung bình

NATIVE-DUP:

$$
2.0+1.5+2.5+1.8+2.2+1.7=11.7\ h
$$

$$
\bar{x}_{native}=11.7/6=1.95\ h/incident
$$

KMP-CANDIDATE:

$$
1.5+1.3+1.8+1.6+2.7+1.4=10.3\ h
$$

$$
\bar{x}_{KMP}=10.3/6\approx1.72\ h/incident
$$

Mức giảm trung bình:

$$
\frac{1.95-1.7167}{1.95}\times100\approx11.97\%
$$

Trên mẫu giả lập, candidate giảm khoảng 0.23 giờ công/incident, tương đương gần 12% theo trung bình.

### 5.2. Median của từng nhóm

Sắp xếp NATIVE-DUP: 1.5, 1.7, 1.8, 2.0, 2.2, 2.5. Median là trung bình hai giá trị giữa:

$$
Median_{native}=(1.8+2.0)/2=1.90\ h
$$

Sắp xếp KMP-CANDIDATE: 1.3, 1.4, 1.5, 1.6, 1.8, 2.7:

$$
Median_{KMP}=(1.5+1.6)/2=1.55\ h
$$

So median độc lập:

$$
\frac{1.90-1.55}{1.90}\times100\approx18.42\%
$$

Median riêng lẻ cho thấy mức giảm khoảng 18.4%. Tuy nhiên, đây không phải median của mức cải thiện theo từng cặp incident; không trộn hai cách tính.

### 5.3. Paired percentage improvement

Với từng incident:

$$
Improvement_i=\frac{B_i-C_i}{B_i}\times100
$$

| Incident | Tính toán | Cải thiện |
| --- | --- | ---: |
| DBG-01 | (2.0 - 1.5) / 2.0 | +25.00% |
| DBG-02 | (1.5 - 1.3) / 1.5 | +13.33% |
| DBG-03 | (2.5 - 1.8) / 2.5 | +28.00% |
| DBG-04 | (1.8 - 1.6) / 1.8 | +11.11% |
| DBG-05 | (2.2 - 2.7) / 2.2 | -22.73% |
| DBG-06 | (1.7 - 1.4) / 1.7 | +17.65% |

Sắp xếp: -22.73%, 11.11%, 13.33%, 17.65%, 25.00%, 28.00%. Median paired improvement:

$$
(13.33+17.65)/2\approx15.49\%
$$

Lab chọn **median paired improvement 15.49%** làm KPI debugging chính vì so từng loại incident tương ứng. Mean reduction 11.97% và median độc lập 18.42% được báo như thống kê bổ sung, không thay thế KPI chính.

### 5.4. Đọc incident ngoại lệ

DBG-05 mất 2.7 giờ với KMP so với 2.2 giờ ở native, tăng 0.5 giờ (+22.73% theo mức thời gian candidate so với baseline). Fixture ghi nhận nguyên nhân là thiếu context/correlation khi lỗi đi qua Swift facade và Kotlin exception mapping; kỹ sư phải lần theo generated API và native stack. Candidate được bổ sung error code ổn định, correlation ID và regression test sau incident. Thời gian xử lý vẫn được giữ trong mẫu để phản ánh chi phí thực của interop.

Không được bỏ DBG-05 khỏi báo cáo. Một cải thiện trung bình không xóa được loại lỗi mới có thể ảnh hưởng người dùng hoặc kéo dài xử lý production.

### 5.5. Phân biệt số đo và kết luận

- Số đo fixture cho thấy median paired improvement dương.
- Candidate có một incident interop cần nhiều thời gian hơn.
- Cỡ mẫu chỉ có sáu cặp, nên kết quả là tín hiệu để tiếp tục pilot, không phải bằng chứng thống kê mạnh.
- Cần theo dõi cùng nhóm incident trong các release tiếp theo.

### 5.6. Những sai lầm khi đo debug

- So crash P0 ở candidate với bug cosmetic ở baseline.
- Tính thời gian chờ CI/store vào active engineering hours.
- Không có dSYM/mapping file cho một nhóm.
- Đếm số bug thay cho thời gian xử lý.
- Loại incident mới của KMP khỏi sample.
- Dừng đồng hồ ở workaround, không chờ verified fix.
- Không ghi severity, root cause, build hash hoặc regression test.
- Gộp debug time với maintenance time rồi tính hai lần.

## 6. Đo công sức bảo trì

### 6.1. Maintenance effort là gì?

Maintenance effort trong lab là tổng **person-hours** dùng để giữ hai app có thể phát triển và phát hành an toàn trong chu kỳ vận hành:

- Cập nhật business rules và model.
- Sửa đổi native adapters.
- Cập nhật contract/unit/integration tests.
- Review và xử lý regression từ thay đổi định kỳ.
- Nâng cấp dependency, Kotlin/KGP/Gradle/Xcode/Swift.
- Cập nhật build pipeline, signing configuration và release automation.
- Đồng bộ API schema và tài liệu kỹ thuật.

Không tính thời gian chờ store review, chờ người khác phản hồi hoặc thời gian máy chạy tự động nếu không có kỹ sư tham gia. Không cộng lại sáu incident đã được đo trong debugging sample.

### 6.2. Chuẩn hóa chu kỳ

Fixture dùng hai chu kỳ 4 tuần cho mỗi phương án. Tổng giờ trong từng nhóm được chia theo cùng số tuần để ra giờ công trung bình mỗi 4 tuần. Nếu dự án có release cadence khác nhau, hãy báo cả:

- Giờ công mỗi chu kỳ.
- Giờ công mỗi tuần hoặc mỗi tháng chuẩn hóa.
- Số thay đổi/PR/release trong chu kỳ.
- Quy mô đội và tỷ lệ người tham gia.

Nếu KMP candidate xử lý nhiều feature hơn baseline, cần chuẩn hóa theo scope hoặc báo giờ/feature-point để tránh so tổng giờ không tương đương.

### 6.3. Fixture maintenance effort

Các số liệu là trung bình giả lập mỗi chu kỳ 4 tuần:

| Nhóm công việc | NATIVE-DUP (h) | KMP-CANDIDATE (h) |
| --- | ---: | ---: |
| Business logic và rule changes | 18 | 18 |
| Native adapters/platform integration | 27 | 19 |
| Contract/integration test upkeep | 11 | 6 |
| Dependency/toolchain/build pipeline | 8 | 6 |
| **Tổng** | **64** | **49** |

Diễn giải:

- Native duplication dành nhiều giờ hơn để giữ hai implementation đồng nhất.
- KMP candidate giảm phần adapter duplication và test upkeep trong fixture.
- Candidate vẫn cần thời gian bảo trì Kotlin toolchain, Swift interop và framework packaging.
- Không giả định phần shared logic có chi phí bằng 0; 18 giờ business rule vẫn được tính.

### 6.4. Công thức tiết kiệm giờ công

$$
HoursSaved=H_{baseline}-H_{candidate}
$$

$$
Saving_{\%}=\frac{H_{baseline}-H_{candidate}}{H_{baseline}}\times100
$$

Với fixture:

$$
HoursSaved=64-49=15\ h/4\ weeks
$$

$$
Saving_{\%}=\frac{15}{64}\times100\approx23.44\%
$$

Candidate tiết kiệm giả lập 15 giờ công mỗi chu kỳ 4 tuần, khoảng 23.44%.

### 6.5. Không chỉ nhìn tổng giờ

Kiểm tra từng nhóm:

| Nhóm | Native | KMP | Nhận xét |
| --- | ---: | ---: | --- |
| Business logic/rules | 18 h | 18 h | Shared logic vẫn cần thiết kế và review |
| Native adapters | 27 h | 19 h | Giảm 8 h trong fixture |
| Test upkeep | 11 h | 6 h | Giảm 5 h; cần xác minh coverage không giảm |
| Toolchain/build | 8 h | 6 h | Giảm 2 h trong kỳ đo; có thể tăng khi nâng cấp lớn |

Nếu test upkeep giảm vì bỏ test, đó không phải hiệu quả. Chỉ coi là tiết kiệm khi coverage, contract assertions và defect escape rate không xấu đi.

### 6.6. Định nghĩa công việc để không tính trùng

Mỗi time entry gắn với một task ID và một nhóm duy nhất:

- `DEBUG`: incident từ triage đến verified fix trong mẫu debug.
- `MAINT-RULE`: thay đổi định kỳ của business rule không thuộc incident sample.
- `MAINT-ADAPTER`: thay đổi native integration.
- `MAINT-TEST`: cập nhật test fixtures, contract suite và CI.
- `MAINT-TOOLCHAIN`: dependency/compiler/Gradle/Xcode/pipeline.

Nếu một incident dẫn đến refactor dùng chung, giờ điều tra/sửa lỗi thuộc DEBUG; refactor định kỳ độc lập sau đó thuộc maintenance và phải có task riêng.

### 6.7. Những việc phải ghi thêm

- Số PR và số lần review.
- Số regression sau mỗi release.
- Số lần phải sửa cả hai nền tảng.
- Thời gian nâng Kotlin/KGP/Xcode/Swift.
- Thời gian giải quyết generated API/interop breakage.
- Số test dùng chung và số test adapter.
- Tỷ lệ công việc bị chặn bởi toolchain hoặc môi trường native.

Các số liệu này giúp giải thích vì sao maintenance hours tăng hoặc giảm; không thay thế time log.

## 7. Scorecard ba chiều

### 7.1. Không gộp số liệu thô

MB, giờ debug và giờ maintenance không cùng đơn vị. Trước khi tính điểm, chuyển mỗi chiều thành score theo ngưỡng đã được thống nhất trước khi xem kết quả. Luôn báo cả số đo gốc cùng score.

### 7.2. Guardrails giả lập

Các ngưỡng sau là chính sách bài tập, không phải tiêu chuẩn chung cho mọi ứng dụng:

| Dimension | Guardrail của lab | Vì sao |
| --- | --- | --- |
| Delivered size | Mỗi platform tăng không quá 5% và không quá 2 MB | Giới hạn tác động tải về |
| Installed footprint | Tăng không quá 3% | Giới hạn dung lượng thiết bị |
| Debugging | Median paired improvement ít nhất 10%; không có P0/P1 unresolved | Đảm bảo khả năng chẩn đoán |
| Maintenance | Tiết kiệm ít nhất 15% mỗi chu kỳ chuẩn hóa | Lợi ích đủ bù interop overhead |
| Quality | Contract/security/offline tests không giảm; không có data-loss regression | Hard gate |
| Platform parity | Android và iOS cùng thực thi business contract | Ngăn policy drift |

Nếu sản phẩm có giới hạn download nghiêm ngặt hơn, dùng giới hạn sản phẩm. Không hạ guardrail sau khi nhìn thấy kết quả candidate.

### 7.3. Thang điểm kích thước

| Delivered size delta trên từng platform | Score |
| --- | ---: |
| Không tăng hoặc giảm | 100 |
| Tăng trên 0% đến 2% | 80 |
| Tăng trên 2% đến 5% | 60 |
| Tăng trên 5% đến 10% | 30 |
| Tăng trên 10% | 0 |

Nếu vượt hard guardrail 5% hoặc 2 MB, size gate fail dù weighted score tổng vẫn cao.

### 7.4. Thang điểm debugging

Dùng median paired improvement:

| Cải thiện | Score |
| --- | ---: |
| Từ 20% trở lên | 100 |
| Từ 10% đến dưới 20% | 80 |
| Từ 0% đến dưới 10% | 60 |
| Giảm hiệu quả trên 0% đến 10% (debug lâu hơn) | 30 |
| Debug lâu hơn trên 10% | 0 |

Incident P0/P1 chưa xử lý vẫn làm hard gate fail, không phụ thuộc điểm.

### 7.5. Thang điểm maintenance

| Mức tiết kiệm giờ công | Score |
| --- | ---: |
| Từ 25% trở lên | 100 |
| Từ 15% đến dưới 25% | 80 |
| Từ 5% đến dưới 15% | 60 |
| Từ 0% đến dưới 5% | 40 |
| Công sức tăng | 0 |

### 7.6. Trọng số

| Dimension | Weight |
| --- | ---: |
| Delivered size | 20% |
| Debugging | 30% |
| Maintenance | 50% |
| **Total** | **100%** |

Trọng số ưu tiên maintenance vì quyết định là có mở rộng shared logic hay không; size và debug vẫn là điều kiện quan trọng. Một tổ chức có giới hạn download khắt khe có thể đặt trọng số size cao hơn, nhưng phải công bố trước pilot.

### 7.7. Tính score cho fixture

- Android delivered delta +3.33% → 60 điểm.
- iOS delivered delta +1.82% → 80 điểm.
- Score size lấy điểm thấp hơn giữa hai target: 60. Đây là cách bảo thủ để không che rủi ro của một nền tảng.
- Median paired debug improvement +15.49% → 80 điểm.
- Maintenance saving +23.44% → 80 điểm.

Weighted score:

$$
Score=0.20(60)+0.30(80)+0.50(80)
$$

$$
Score=12+24+40=\mathbf{76/100}
$$

### 7.8. Đọc score cùng hard gates

Score 76/100 không tự động cho phép release. Fixture thỏa size guardrails, debug median improvement và maintenance saving. Tuy vậy, sample debug chỉ có sáu cặp, có một interop incident chậm hơn; cần tiếp tục theo dõi. Nếu test parity, security, offline persistence hoặc data integrity fail, kết quả vẫn NO GO.

### 7.9. Ma trận quyết định

| Weighted score | Hard gates | Decision |
| --- | --- | --- |
| ≥ 80 | Tất cả pass, evidence đủ | GO cho phạm vi đã thử |
| 70–79 | Tất cả hard gates pass, còn follow-up có owner | CONDITIONAL GO/pilot giới hạn |
| 50–69 | Chưa đủ lợi ích hoặc còn metric cần đo lại | HOLD, thu thập thêm evidence |
| < 50 | Bất kỳ | NO GO cho lần mở rộng này |
| Bất kỳ | Data loss/security/P0/P1 hoặc size hard gate fail | NO GO |
| Bất kỳ | Thiếu build/device/incident evidence thiết yếu | BLOCKED |

Không đổi BLOCKED thành HOLD chỉ để cho phép tiếp tục rollout. Thiếu dữ liệu là thiếu bằng chứng, không phải điểm trung bình.

## 8. Quyết định phạm vi chia sẻ

### 8.1. Chia sẻ theo capability, không theo phần trăm dòng code

Một module có thể có tỷ lệ code sharing cao nhưng vẫn tạo coupling không mong muốn. Quyết định dựa trên:

- Business semantics có thực sự giống nhau không?
- Logic có thể chạy độc lập với platform API không?
- Cùng input có tạo cùng output trên Android/iOS không?
- Native adapter có boundary rõ và test được không?
- Chi phí build, debug, upgrade và release có nằm trong guardrail không?

Không đặt mục tiêu “share 80% code” nếu con số đó khiến UI, permission hoặc lifecycle bị trừu tượng hóa sai.

### 8.2. Ma trận đề xuất cho FieldNotes

| Capability | Nên đặt ở đâu? | Lý do |
| --- | --- | --- |
| Note domain model | commonMain | Semantics giống nhau |
| Title/body validation | commonMain | Cùng business rules |
| Three-way conflict policy | commonMain | Cần deterministic parity |
| Sync state machine | commonMain | Cùng trạng thái và retry policy |
| Wire DTO mapping | commonMain nếu schema/semantics chung | Tránh mapping lệch; versioned contract |
| HTTP engine/config | Native adapter hoặc KMP networking abstraction đã kiểm | Platform/network constraints |
| Local database driver/transaction | Native adapter hoặc multiplatform database abstraction | Lifecycle, migration và driver |
| Keychain/Keystore | Native adapter | OS security APIs |
| Camera/file picker/permission | Native UI/adapter | Native user consent và resource ownership |
| Compose/SwiftUI screens | Native UI | Interaction/accessibility/navigation |
| WorkManager/BGTaskScheduler | Native adapter | OS background policy khác nhau |
| Store signing/distribution | Native release pipeline | Signing và store requirements |

### 8.3. Mở rộng theo từng vertical slice

Đề xuất trình tự:

1. Model + pure validation.
2. Conflict resolver và contract tests.
3. Sync state machine với repository ports.
4. Adapter integration cho local persistence và remote API.
5. Rollout giới hạn, đo lại size/debug/maintenance.
6. Chỉ sau khi ổn định mới đánh giá thêm capability khác.

Không chuyển cả UI, storage và background scheduler vào shared layer chỉ vì domain merge đã thành công.

### 8.4. Quyết định cho fixture

Score 76/100, size deltas dưới ngưỡng, median paired debug improvement 15.49%, maintenance saving 23.44%. Chọn **CONDITIONAL GO**:

- Mở rộng shared domain cho conflict policy và sync orchestration.
- Giữ native UI, local database adapter, secure storage, HTTP engine configuration và background scheduler.
- Bắt buộc theo dõi thêm ít nhất hai release cycles.
- Đo lại binary size trên các device profile đại diện, không chỉ một profile.
- Theo dõi interop incidents; DBG-05 phải có correlation/error mapping regression test.
- Nếu size vượt hard gate hoặc xuất hiện data-loss/security regression, dừng rollout và rollback shared feature theo compatibility plan.

Đây là kết luận cho fixture giả lập; một dự án thật phải thay bằng evidence đo trên artifact và incident thật.

### 8.5. Điều kiện để mở rộng bước tiếp theo

Chỉ xem xét thêm shared capability khi:

- KMP-CANDIDATE giữ được parity Android/iOS qua hai release cycles.
- Không có unresolved P0/P1 liên quan data integrity, security hoặc account isolation.
- Debugging median không xấu đi quá guardrail.
- Maintenance effort vẫn thấp hơn baseline sau khi tính toolchain/interop.
- Upgrade Kotlin/KGP/Xcode/Swift có quy trình và owner.
- Native adapters không phình thành lớp chuyển tiếp khó hiểu.

## 9. Measurement playbook

### 9.1. Chuẩn bị baseline

1. Chọn commit baseline đại diện production.
2. Ghi chức năng, feature flags và backend contract.
3. Khóa build configuration và device profiles.
4. Xác minh release signing, minification, stripping và symbol retention.
5. Ghi ba lần build size độc lập cho từng target.
6. Lấy incident list có mức độ tương đương.
7. Chuẩn hóa time tracking trong hai chu kỳ 4 tuần.

### 9.2. Chuẩn bị candidate

1. Tạo candidate commit có đúng phạm vi shared logic được đánh giá.
2. Giữ UI/native adapters và tính năng tương đương baseline.
3. Ghi toàn bộ dependency mới/transitive dependencies.
4. Ghi framework/linkage/export configuration.
5. Chạy cùng release measurement và device profiles.
6. Chạy cùng contract tests và cùng incident reproduction.
7. Theo dõi maintenance task theo cùng taxonomy.

### 9.3. Bảng log build size

| Run ID | Platform | Variant | Device profile | Delivered bytes | Installed bytes | Artifact hash |
| --- | --- | --- | --- | ---: | ---: | --- |
| SIZE-AND-01 | Android | Release | Pixel-class / arm64 | Record | Record | SHA-256 |
| SIZE-AND-02 | Android | Release | Pixel-class / arm64 | Record | Record | SHA-256 |
| SIZE-AND-03 | Android | Release | Pixel-class / arm64 | Record | Record | SHA-256 |
| SIZE-IOS-01 | iOS | Release | iPhone-class / arm64 | Record | Record | SHA-256 |
| SIZE-IOS-02 | iOS | Release | iPhone-class / arm64 | Record | Record | SHA-256 |
| SIZE-IOS-03 | iOS | Release | iPhone-class / arm64 | Record | Record | SHA-256 |

Đây là schema log; chữ Record là ô cần điền khi chạy thí nghiệm, không phải số đo. Ghi riêng baseline và candidate, không tái sử dụng hash.

### 9.4. Bảng log debugging

| Field | Ý nghĩa |
| --- | --- |
| incident_id | ID không trùng |
| platform/build | Target và artifact bị ảnh hưởng |
| severity | Mức độ theo quy ước đội |
| symptom/reproduction | Triệu chứng và bước tái hiện |
| start_active_at | Bắt đầu active triage |
| diagnosis_complete_at | Xác định root cause |
| verified_fix_at | Regression test/reproduction pass |
| active_hours | Person-hours, loại thời gian chờ |
| root_cause | Domain, adapter, interop, toolchain, backend |
| regression_test | Test chứng minh fix |
| symbols/build_hash | dSYM/mapping/artifact provenance |

### 9.5. Bảng log maintenance

| Field | Ý nghĩa |
| --- | --- |
| cycle_id | Chu kỳ chuẩn hóa |
| task_id | ID task/PR |
| category | Rule, adapter, test, toolchain/build |
| active_person_hours | Tổng giờ người tham gia |
| scope | Số feature/change/target liên quan |
| rework_hours | Giờ sửa lại do regression/review |
| blocked_hours | Báo riêng, không cộng active effort |
| release_id | Release được task hỗ trợ |

### 9.6. Kiểm tra tính tương đương

Trước khi tính score, reviewer ký xác nhận:

- [ ] Cùng chức năng và backend contract.
- [ ] Cùng release configuration.
- [ ] Cùng device profiles.
- [ ] Cùng cách lấy delivered/installed size.
- [ ] Cùng mức symbolication.
- [ ] Incident được ghép theo severity/complexity.
- [ ] Debug active hours không gồm waiting time.
- [ ] Maintenance hours loại trừ incident đã đo riêng.
- [ ] Cùng thời lượng và scope chuẩn hóa.
- [ ] Không loại outlier mà không có lý do được ghi.

### 9.7. Khi số liệu không đủ

Nếu một platform chưa có build artifact hoặc thiếu device profile, score size không được suy ra từ platform còn lại. Nếu chỉ có hai incident, báo cỡ mẫu hai và không tuyên bố kết quả đại diện. Nếu maintenance time log không đủ, ghi NOT MEASURED và decision là BLOCKED hoặc HOLD tùy hard gate.

## 10. Phân tích rủi ro khi mở rộng KMP

### 10.1. Binary và cold start

Binary size chỉ là một phần chi phí runtime. Cần xem thêm:

- Framework initialization và cold start.
- Memory footprint khi load shared runtime/framework.
- CPU/allocations trong hot paths.
- App launch và time-to-interactive.
- Native library/framework duplication.

Không suy luận cold start từ MB. Nếu app có startup budget, đo riêng trên thiết bị thật cùng điều kiện thermal/process state.

### 10.2. Debugging qua boundary

KMP có thể giảm lỗi do hai bản business rule khác nhau, nhưng thêm boundary cần debug:

- Kotlin exception/typed error mapping.
- Swift generated API và nullability.
- Suspend/coroutine cancellation.
- Flow/listener lifecycle.
- Thread/dispatcher/MainActor.
- Symbolication qua framework boundary.
- Version mismatch giữa app và shared framework.

Giảm số implementation không đảm bảo giảm mọi loại debugging time. Phải phân loại incident theo domain/native/interop/toolchain.

### 10.3. Maintenance và upgrade

Shared module giảm duplicate business logic nhưng tạo thêm dependency chung:

- Một breaking change có thể tác động hai app.
- KMP plugin/Kotlin version cần nâng cấp đồng bộ.
- Xcode/Swift interoperability có thể thay đổi generated API.
- Framework packaging/signing có thể làm release pipeline phức tạp hơn.
- Native app release cadence có thể khác nhau.

Giải pháp là versioning, API compatibility check, consumer compile tests và rollout có kiểm soát.

### 10.4. Bus factor và ownership

Nếu chỉ một kỹ sư hiểu shared build pipeline, giảm duplication có thể đổi thành rủi ro ownership. Mỗi shared module cần:

- Owner chính và reviewer backup.
- Runbook build/debug.
- API contract và dependency map.
- Upgrade cadence.
- Test strategy cho cả Android/iOS.
- Người chịu trách nhiệm release shared framework.

### 10.5. Test coverage không được hy sinh

Số giờ maintenance thấp hơn có thể do:

- Ít code trùng lặp thật.
- Test fixtures được tái sử dụng tốt.
- Nhưng cũng có thể do bỏ test platform-specific hoặc giảm review.

Đối chiếu contract coverage, adapter tests, regression escapes, crash rate và support tickets. Tiết kiệm giờ nhưng làm tăng lỗi production không phải cải thiện.

### 10.6. API surface và coupling

Không expose toàn bộ shared internals sang Swift chỉ để tiện gọi. Giữ facade nhỏ, DTO ổn định và tránh leak:

- Database entities.
- Platform controllers/views.
- Coroutine implementation details.
- Internal exception hierarchy.
- Mutable collections dùng chung không có ownership rõ.

Một public API nhỏ giúp nâng cấp và debugging dễ kiểm soát hơn.

### 10.7. Privacy và telemetry

Debug/maintenance metrics không cần thu thập note body hoặc nội dung cá nhân. Dùng:

- Incident ID.
- App/build version.
- Error code.
- Correlation ID.
- Platform/OS/toolchain version.
- Duration và status.

Không ghi access token, private key, nội dung ghi chú hoặc dữ liệu nhạy cảm vào dashboard đo lường.

## 11. Case study: quyết định mở rộng shared domain

### 11.1. Tóm tắt kết quả giả lập

| Metric | Android | iOS | Kết quả |
| --- | ---: | ---: | --- |
| Delivered size delta | +3.33% | +1.82% | Cả hai dưới 5% |
| Installed footprint delta | +1.25% | +0.98% | Cả hai dưới 3% |
| Debug median paired improvement | — | — | +15.49% trên 6 cặp |
| Maintenance saving | — | — | 23.44% mỗi chu kỳ 4 tuần |
| Weighted score | — | — | 76/100 |

### 11.2. Đọc từng chiều

**Kích thước:** Candidate tăng download size ở cả hai target, nhưng nằm trong hard gate của fixture. Cần theo dõi thêm device profiles có ABI/density khác; số đo một profile không đại diện mọi thiết bị.

**Debugging:** Candidate giảm active debug time ở năm trong sáu incident. Một lỗi interop mới cần nhiều thời gian hơn; root cause và regression test đã được ghi. Cỡ mẫu còn nhỏ, nên giữ theo dõi.

**Maintenance:** Candidate tiết kiệm 15 giờ công mỗi 4 tuần trong fixture. Phần test upkeep giảm phải được đối chiếu với coverage; toolchain/interoperability vẫn cần 6 giờ công mỗi chu kỳ.

### 11.3. Decision record

~~~text
PROJECT: FieldNotes (synthetic lab)
BASELINE: NATIVE-DUP
CANDIDATE: KMP-CANDIDATE
SCOPE: model, validation, conflict policy, sync orchestration

SIZE:
  Android delivered: 42.0 -> 43.4 MB (+3.33%)
  Android installed: 96.0 -> 97.2 MB (+1.25%)
  iOS delivered: 38.5 -> 39.2 MB (+1.82%)
  iOS installed: 82.0 -> 82.8 MB (+0.98%)

DEBUG:
  matched incidents: 6
  native mean: 1.95 h
  candidate mean: 1.72 h
  median paired improvement: 15.49%
  outlier: DBG-05 interop +0.5 h, regression added

MAINTENANCE:
  native: 64 h / 4 weeks
  candidate: 49 h / 4 weeks
  saving: 15 h / 4 weeks (23.44%)

SCORE:
  size: 60 x 20% = 12
  debugging: 80 x 30% = 24
  maintenance: 80 x 50% = 40
  total: 76 / 100

DECISION: CONDITIONAL GO
FOLLOW-UP:
  - monitor at least two release cycles
  - track interop error/correlation metrics
  - retain native storage/UI/background adapters
  - remeasure more device profiles
  - stop rollout on data-loss/security/size gate failure
~~~

### 11.4. Vì sao không chọn GO tuyệt đối?

- Sáu incident chưa đủ đại diện mọi loại lỗi production.
- Candidate có một incident interop lâu hơn baseline.
- Hai maintenance cycles chỉ là cửa sổ ngắn.
- Size measurement hiện chỉ có một device profile mỗi platform.
- Cần xác nhận các regression tests thực sự chạy trên đúng release artifacts.

CONDITIONAL GO nghĩa là mở rộng có giới hạn và có follow-up owner, không phải miễn trừ release gates.

Fixture giả định không còn P0/P1 chưa xử lý, contract tests parity pass và không có data-loss/security regression. Nếu các điều kiện đó chưa được xác minh trên dự án thật, decision phải là BLOCKED hoặc NO GO theo loại evidence thiếu/lỗi.

### 11.5. Điều gì sẽ đổi quyết định?

| Evidence mới | Hành động |
| --- | --- |
| Android delivered tăng lên 5.8% | Fail size gate; HOLD/NO GO cho mở rộng |
| Median paired debug improvement giảm xuống -4% | Không đạt debug guardrail; HOLD |
| Maintenance saving chỉ còn 4% | Dưới ngưỡng lợi ích; HOLD |
| Một data-loss P1 xuất hiện | NO GO ngay, dừng rollout |
| iOS build/symbolication chưa xác minh | BLOCKED |
| Hai release cycles tiếp theo giữ gate và maintenance benefit | Có thể chuyển CONDITIONAL GO thành GO cho scope đã thử |

## 12. Mẫu báo cáo phép đo

### 12.1. Metadata

~~~text
PROJECT:
OWNER:
BASELINE_COMMIT:
CANDIDATE_COMMIT:
FEATURE_SCOPE:
MEASUREMENT_WINDOW:
ANDROID_DEVICE_PROFILE:
IOS_DEVICE_PROFILE:
ANDROID_TOOLCHAIN:
IOS_TOOLCHAIN:
KMP_TOOLCHAIN:
BACKEND_CONTRACT_VERSION:
~~~

### 12.2. Size report

~~~text
PLATFORM:
ARTIFACT_TYPE:
DEVICE_PROFILE:
BASELINE_RAW_RUNS:
CANDIDATE_RAW_RUNS:
BASELINE_MEDIAN_BYTES:
CANDIDATE_MEDIAN_BYTES:
ABSOLUTE_DELTA_BYTES:
PERCENT_DELTA:
INSTALLED_BASELINE_BYTES:
INSTALLED_CANDIDATE_BYTES:
THINNING_OR_SPLIT_EVIDENCE:
ARTIFACT_HASHES:
SIZE_GATE: PASS / FAIL / BLOCKED
~~~

### 12.3. Debug report

~~~text
INCIDENT_ID:
SEVERITY:
PLATFORM:
MATCHED_PAIR_ID:
BASELINE_ACTIVE_HOURS:
CANDIDATE_ACTIVE_HOURS:
ROOT_CAUSE:
DIAGNOSIS_HOURS:
VERIFIED_FIX_HOURS:
REGRESSION_TEST:
SYMBOLS_AND_BUILD_HASH:
FOLLOW_UP:
~~~

### 12.4. Maintenance report

~~~text
CYCLE_ID:
CYCLE_LENGTH:
BASELINE_ACTIVE_PERSON_HOURS:
CANDIDATE_ACTIVE_PERSON_HOURS:
FEATURE_SCOPE_OR_CHANGE_COUNT:
RULE_HOURS:
ADAPTER_HOURS:
TEST_HOURS:
TOOLCHAIN_HOURS:
REWORK_HOURS:
BLOCKED_HOURS_REPORTED_SEPARATELY:
~~~

### 12.5. Decision and sign-off

~~~text
SIZE_SCORE:
DEBUG_SCORE:
MAINTENANCE_SCORE:
WEIGHTED_SCORE:
HARD_GATES:
OPEN_P0_P1:
EVIDENCE_GAPS:
DECISION: GO / CONDITIONAL GO / HOLD / NO GO / BLOCKED
SHARED_SCOPE_APPROVED:
NATIVE_SCOPE_RETAINED:
FOLLOW_UP_OWNER:
NEXT_REVIEW_DATE:
ROLLBACK_TRIGGER:
APPROVER:
~~~

Không điền số đo giả vào báo cáo sản phẩm thật. Nếu chưa đo, ghi NOT MEASURED; nếu không thể đo vì thiếu artifact/device, ghi BLOCKED cùng lý do.

## 13. Bài tập thực hành

### 13.1. Đề bài

Tự làm trước khi xem phần tự đối chiếu.

**Bài A — Kích thước**

Một candidate Android có delivered size 51.0 MB, baseline 48.0 MB; installed footprint lần lượt 112 MB và 108 MB.

1. Tính absolute delta và percent delta cho cả hai metric.
2. Với guardrail lab, size gate pass hay fail?
3. Nêu hai điều cần kiểm tra trước khi kết luận KMP là nguyên nhân tăng.

**Bài B — Debugging**

Ba incident tương đương có active hours:

| Incident | Baseline | Candidate |
| --- | ---: | ---: |
| A | 2.0 | 1.6 |
| B | 1.0 | 1.2 |
| C | 3.0 | 2.1 |

1. Tính paired improvement cho từng incident.
2. Tính median paired improvement.
3. Incident nào candidate chậm hơn? Có nên loại incident đó khỏi sample không?

**Bài C — Maintenance**

Một chu kỳ 4 tuần ghi nhận baseline 80 giờ và candidate 68 giờ:

1. Tính giờ tiết kiệm và phần trăm.
2. Maintenance score theo thang lab là bao nhiêu?
3. Nếu candidate giảm test upkeep 10 giờ nhưng contract coverage giảm, có được tính là tiết kiệm không?

**Bài D — Quyết định phạm vi**

Candidate có score 82 nhưng một P1 data-loss vẫn đang mở. Chọn GO, CONDITIONAL GO, HOLD hay NO GO? Giải thích vì sao weighted score không thể ghi đè hard gate.

### 13.2. Tự đối chiếu Bài A

Delivered:

$$
\Delta_{abs}=51.0-48.0=3.0\ MB
$$

$$
\Delta_{\%}=\frac{3.0}{48.0}\times100=6.25\%
$$

Installed:

$$
\Delta_{abs}=112-108=4\ MB
$$

$$
\Delta_{\%}=\frac{4}{108}\times100\approx3.70\%
$$

Delivered size vượt 5%, installed footprint vượt 3%, nên fail cả hai hard gates. Trước khi quy nguyên nhân cho KMP, kiểm tra assets/features, minification/linking, symbols, dependency graph, device split và cách đo.

### 13.3. Tự đối chiếu Bài B

| Incident | Tính toán | Improvement |
| --- | --- | ---: |
| A | (2.0 - 1.6) / 2.0 | +20% |
| B | (1.0 - 1.2) / 1.0 | -20% |
| C | (3.0 - 2.1) / 3.0 | +30% |

Sắp xếp -20%, +20%, +30%; median paired improvement là +20%. Incident B candidate chậm hơn. Không loại B chỉ vì kết quả bất lợi; phân tích nguyên nhân và giữ trong mẫu nếu điều kiện matched hợp lệ.

### 13.4. Tự đối chiếu Bài C

$$
HoursSaved=80-68=12\ h
$$

$$
Saving_{\%}=\frac{12}{80}\times100=15\%
$$

Maintenance score là 80 điểm theo thang lab (từ 15% đến dưới 25%). Nếu test coverage giảm, chưa thể coi là tiết kiệm hợp lệ; phải giữ hard quality gate và bổ sung test trước khi chấm.

### 13.5. Tự đối chiếu Bài D

**NO GO** cho rollout candidate khi P1 data-loss còn mở. Weighted score chỉ hỗ trợ so sánh trade-off trong trường hợp hard gates pass; nó không bù cho lỗi mất dữ liệu.

## 14. Phản mẫu khi đánh giá code sharing

### 14.1. Đếm dòng code dùng chung làm KPI chính

Tỷ lệ shared lines không đo chất lượng boundary, maintenance, performance hay correctness. Dùng capability ownership và số đo vận hành.

### 14.2. So AAB với IPA

Hai artifact có packaging và thinning khác nhau. Đo delivered size theo device profile từng platform, không so file container khác loại.

### 14.3. Tính dSYM vào download size

Debug symbols phục vụ symbolication, thường được lưu riêng. Ghi riêng symbols/artifact storage; không cộng vào delivered app size trừ khi thực tế được phân phối cùng app.

### 14.4. Chỉ chọn lần build nhỏ nhất

Một run có thể dao động do compression/cache. Lặp ba lần và dùng median; giữ raw values để audit.

### 14.5. Đo debug bằng số lượng ticket

Một P0 có thể cần nhiều giờ hơn mười ticket nhỏ. Ghép incident theo severity/complexity và đo active time đến verified fix.

### 14.6. Bỏ incident interop khỏi mẫu

Interop overhead là một phần chi phí của KMP. Giữ incident matched, phân loại và giải thích; chỉ loại khi chứng minh được điều kiện đo không hợp lệ, ghi lý do và báo sensitivity.

### 14.7. Tính giờ chờ vào engineering effort

Waiting time làm metric phụ thuộc lịch CI/store/network. Báo riêng elapsed lead time và active person-hours.

### 14.8. Maintenance giảm vì bỏ test

Giảm test không phải tăng năng suất. Đối chiếu coverage, escaped defects, crash và parity trước khi ghi nhận saving.

### 14.9. Không tính toolchain upgrade

KMP có compiler/plugin/framework và Swift interop dependencies. Bỏ thời gian upgrade sẽ đánh giá thấp maintenance cost.

### 14.10. Gộp debugging và maintenance hai lần

Một incident có thể xuất hiện trong hai bảng nếu không có task taxonomy. Mỗi giờ công phải thuộc một bucket và task ID duy nhất.

### 14.11. Lấy trung bình che mất outlier

Báo mean, median, paired differences và từng incident. Điều tra regression mới; không chỉ chọn một con số thuận lợi.

### 14.12. Weighted score thay thế hard gates

Data loss, authorization bypass, P0/P1 hoặc size limit fail vẫn là NO GO. Điểm tổng không thể “bù” một lỗi nghiêm trọng.

### 14.13. Chuyển UI/lifecycle vào commonMain chỉ để tăng share ratio

UI, permission, navigation, background scheduling và resource ownership chịu quy tắc OS riêng. Chỉ chia sẻ khi semantics thực sự chung và boundary đã được kiểm chứng.

### 14.14. Rollout toàn bộ cùng lúc

Chuyển từng vertical slice, giữ feature flag/rollback plan và kiểm hai nền tảng trước khi mở rộng. Một shared regression có thể ảnh hưởng đồng thời Android và iOS.

## 15. Checklist nghiệm thu thí nghiệm

### 15.1. Thiết kế thí nghiệm

- [ ] Baseline và candidate có cùng chức năng.
- [ ] Scope code sharing được ghi rõ.
- [ ] Commit và dependency versions được pin.
- [ ] Build variants/optimization/signing tương đương.
- [ ] Device profiles và OS versions được chọn trước.
- [ ] Incident matching criteria được thống nhất trước.
- [ ] Maintenance cycle length và task taxonomy được thống nhất.

### 15.2. Binary size

- [ ] Android delivered size đo bằng device-specific split/report.
- [ ] iOS delivered size đo theo thinned/device variant.
- [ ] Installed footprint đo trên cùng device profile.
- [ ] Có ba raw runs và median.
- [ ] dSYM/mapping không bị tính nhầm vào download.
- [ ] Có artifact hash và report provenance.
- [ ] Delta tuyệt đối và phần trăm được tính đúng.
- [ ] Mỗi platform qua size hard gate.

### 15.3. Debugging

- [ ] Incident được ghép theo severity/complexity.
- [ ] Active hours tách khỏi waiting time.
- [ ] Symbols/mapping của đúng build.
- [ ] Root cause và verified fix được ghi.
- [ ] Incident mới do interop vẫn được tính.
- [ ] Median paired improvement được tính đúng.
- [ ] P0/P1 không còn mở.

### 15.4. Maintenance

- [ ] Time log có task ID và category.
- [ ] Chu kỳ được chuẩn hóa cùng thời lượng.
- [ ] Có giờ adapter, test và toolchain.
- [ ] Không tính trùng incident debug.
- [ ] Test coverage và defect escapes không giảm.
- [ ] Saving được tính từ baseline/candidate tương đương.

### 15.5. Quyết định và rollout

- [ ] Score và trọng số được công bố.
- [ ] Hard gates được kiểm độc lập.
- [ ] Evidence gaps ghi rõ.
- [ ] Có owner cho follow-up và rollback.
- [ ] Android và iOS parity được xác nhận.
- [ ] Shared scope/native scope được ghi cụ thể.
- [ ] Có mốc review sau phát hành.

## 16. Tài liệu tham khảo kỹ thuật

- [Android Developers — Analyze your build with APK Analyzer](https://developer.android.com/studio/build/apk-analyzer) — phân tích nội dung và kích thước APK/AAB output.
- [Android Developers — bundletool](https://developer.android.com/tools/bundletool) — tạo và kiểm tra APK set từ Android App Bundle theo device specification.
- [Android Developers — App size](https://developer.android.com/topic/performance/reduce-apk-size) — các yếu tố và cách giảm kích thước app.
- [Apple — Reducing your app's size](https://developer.apple.com/documentation/xcode/reducing-your-app-s-size) — tối ưu kích thước app.
- [Apple — App Thinning](https://developer.apple.com/documentation/xcode/app-thinning) — slicing và thinning theo tài liệu Xcode.
- [Apple — Debugging and symbolication](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report) — symbolication crash report.
- [Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform.html) — source sets, targets và chia sẻ code.
- [Kotlin/Native Objective-C interop](https://kotlinlang.org/docs/native-objc-interop.html) — generated framework API và interop behavior.
- [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — cache behavior và build reproducibility considerations.

Tài liệu tham khảo là điểm bắt đầu. Xác minh nội dung theo phiên bản Android Gradle Plugin, Kotlin/KGP, Gradle, Xcode và Swift thực tế. Tên report và quy trình phân phối có thể thay đổi theo toolchain/store; ghi đúng report đã dùng thay vì suy ra từ một file archive.

## 17. Kết luận

### 17.1. Khung ra quyết định

~~~mermaid
flowchart TD
    A["Define equivalent native baseline and KMP candidate"] --> B["Measure delivered and installed size"]
    B --> C["Measure matched active debug time"]
    C --> D["Measure normalized maintenance hours"]
    D --> E["Calculate scores and inspect raw evidence"]
    E --> F{"Any hard gate fail?"}
    F -->|Yes| G["NO GO / BLOCKED"]
    F -->|No| H{"Weighted score"}
    H -->|80 or more| I["GO for tested scope"]
    H -->|70 to 79| J["CONDITIONAL GO pilot"]
    H -->|50 to 69| K["HOLD and measure again"]
    H -->|Below 50| L["NO GO"]
    J --> M["Monitor releases and rollback triggers"]
    I --> M
~~~

### 17.2. Những điểm phải nhớ

1. Đo cùng chức năng và cùng điều kiện; nếu khác scope, kết quả không công bằng.
2. Delivered size, installed footprint và artifact size là ba metric khác nhau.
3. Debugging đo active engineering time đến verified fix, theo incident tương đương.
4. Maintenance tính cả native adapters, tests và toolchain upgrades; không tính trùng debug.
5. Báo raw values, median, paired deltas và outlier; không chỉ chọn một con số tổng.
6. Weighted score hỗ trợ quyết định nhưng hard gates về data integrity, security, size và quality luôn ưu tiên.
7. Mở rộng từng vertical slice; giữ UI, storage, permissions và background scheduling native khi đó là ranh giới phù hợp.
8. Rollout phải có owner, telemetry, review date và rollback trigger.

### 17.3. Kết luận

Quyết định mở rộng Kotlin Multiplatform cần dựa trên ba nhóm bằng chứng có thể kiểm tra lại: kích thước app được đo theo device-specific delivered/installed footprint, thời gian debug của các incident tương đương và giờ bảo trì đã chuẩn hóa theo chu kỳ. Fixture của FieldNotes cho thấy candidate tăng download size nhưng nằm trong ngưỡng giả lập, cải thiện median paired debugging time và giảm maintenance effort; score 76/100 dẫn đến CONDITIONAL GO với phạm vi shared domain rõ ràng và yêu cầu theo dõi tiếp. Bài học quan trọng là không dùng tỷ lệ code sharing hoặc một weighted score để che hard gate. **Chỉ mở rộng phần logic dùng chung khi lợi ích vận hành được chứng minh, chi phí mới được ghi nhận và Android/iOS vẫn giữ chất lượng, quyền sở hữu native cùng khả năng rollback.**
