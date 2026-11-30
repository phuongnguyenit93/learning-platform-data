# Theo dõi giới hạn xuất bản và mức sử dụng theo chính sách hiện hành

Maven Central theo dõi mức sử dụng xuất bản để duy trì hạ tầng dùng chung cho hệ sinh thái Java. Với publisher, việc vận hành tốt không chỉ là upload thành công từng release; nhóm còn cần theo dõi số file, tổng dung lượng và số lần publish trong tháng, hiểu phạm vi organization/namespace, nhận biết grace period và xác định khi nào cần tối ưu hoặc trao đổi với Sonatype.

Chính sách này thay đổi theo thời gian. Tại thời điểm biên soạn bài học (30-11-2026), Sonatype đã triển khai các publishing limits từ ngày 1-10-2026. **Usage Center trong Central Portal là nguồn chuẩn để xem ngưỡng đang áp dụng cho organization và namespace của mình.** Bảng percentile trong tài liệu công khai chỉ mô tả phân bố hoạt động của publisher; không được dùng các giá trị percentile đó như quota cố định cho mọi tài khoản.

Bài học thuộc chương **Vận hành và hạn mức** của module quản lý artifact Maven Central. Module giúp người học nắm quy trình sử dụng và xuất bản thư viện JVM: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact, kiểm chứng bản phát hành và tích hợp Maven, Gradle cùng CI/CD để phân phối thư viện có nguồn gốc rõ ràng.

Sau bài học, bạn có thể:

- Giải thích ba metric xuất bản được Sonatype theo dõi theo tháng.
- Phân biệt phạm vi organization, namespace và giới hạn được điều chỉnh.
- Đọc Usage Center, cảnh báo 75%/90% và biểu đồ xu hướng.
- Hiểu grace period 30 ngày, điều kiện reset và phạm vi enforcement.
- Phân biệt giới hạn usage tháng với giới hạn 1 GB cho mỗi bundle upload và thời hạn lưu deployment.
- Tối ưu số file, dung lượng và tần suất release mà vẫn đáp ứng nhu cầu consumer.
- Xác định khi nào cần yêu cầu higher limit/exemption hoặc Maven Central Publisher Pro.

## 1. Ba metric xuất bản cần theo dõi

Sonatype theo dõi ba metric chính theo tháng:

| Metric | Cách hiểu | Đơn vị |
|---|---|---|
File Count | Tổng số file được publish qua các release trong tháng | File |
Release Size | Tổng dung lượng của tất cả file được publish trong tháng | Byte (Usage Center có thể hiển thị dạng MB/GB) |
Release Count | Số sự kiện release; mỗi lần publish riêng biệt được ghi nhận là một release event | Lần publish |

Các metric này được tính trên hoạt động trong **tháng dương lịch hiện tại**. Khi sang tháng mới, mức usage của tháng trước vẫn có thể xem trong lịch sử/trend, nhưng không cộng dồn vào metric enforcement của tháng mới.

### File Count

Mỗi file được publish đều đóng góp vào File Count. Ví dụ một component JAR có thể có:

- JAR chính.
- POM.
- Sources JAR.
- Javadoc JAR.
- Chữ ký GPG tương ứng.
- Các file bổ sung hoặc checksum được công cụ publish tạo ra.

Một release có nhiều module, classifier hoặc biến thể nền tảng có thể tạo ra nhiều file. Đừng chỉ đếm số GAV; hãy kiểm tra inventory file thực tế trong bundle.

Maven Central yêu cầu các thành phần phát hành tiêu chuẩn như artifact chính, POM, sources JAR, Javadoc JAR và chữ ký GPG theo yêu cầu hiện hành. Khi tối ưu File Count, tập trung loại bỏ file trùng hoặc file bổ sung không có giá trị cho consumer; không bỏ file bắt buộc để giảm quota.

### Release Size

Release Size là tổng kích thước của các file được publish trong kỳ. Một JAR lớn, sources archive chứa nhiều dữ liệu hoặc Javadoc đóng gói nhiều tài nguyên tĩnh có thể làm tăng metric này.

Ví dụ minh họa:

| Thành phần | Kích thước |
|---|---:|
JAR chính | 18 MB |
Sources JAR | 7 MB |
Javadoc JAR | 12 MB |
POM, chữ ký và file phụ trợ | 1 MB |
**Tổng release** | **38 MB** |

Đây là ví dụ tính toán, không phải giới hạn chính thức. Usage Center ghi nhận dung lượng thực tế của file được publish.

### Release Count

Release Count đếm các sự kiện publish riêng biệt, không đơn giản là số module hoặc số file. Nếu một deployment bundle được publish trong một thao tác và chứa nhiều component, hãy đối chiếu metric với định nghĩa release event trong Usage Center thay vì tự nhân số component.

Việc publish lại một release mới, kể cả khi chỉ thay đổi một module hoặc metadata, có thể tạo thêm một release event. Hãy tránh phát hành chỉ để thử pipeline hoặc cập nhật tài liệu không cần thiết; dùng staging/test repository cho các lần thử.

## 2. Phạm vi organization và namespace

Publishing limits mặc định được đánh giá ở cấp **organization**. Một organization có thể chứa một hoặc nhiều namespace (group ID). Hoạt động của các namespace trong cùng organization được tổng hợp để tính usage organization-level.

| Cấp | Vai trò trong theo dõi usage |
|---|---|
Organization | Phạm vi tổng hợp mặc định của ba metric và ngưỡng áp dụng |
Namespace | Bảng chi tiết để xác định project/group ID nào tạo ra usage |
Namespace có higher limit/exemption riêng | Được đánh giá theo ngưỡng riêng đã duyệt; usage của namespace đó không gộp vào usage/limit organization theo cách thông thường |

Điều này quan trọng với tổ chức có nhiều nhóm phát hành. Một namespace có nhiều file generated hoặc release thường xuyên có thể làm tăng usage tổng của organization dù các namespace khác ít hoạt động.

Nếu organization view có namespace lạ hoặc usage không khớp với cách nhóm quản lý dự án:

1. Kiểm tra danh sách namespace trong Usage Center.
2. Mở bảng namespace-level và xác định namespace tạo usage.
3. Kiểm tra organization grouping và quyền truy cập.
4. Nếu grouping sai hoặc số liệu vẫn không hợp lý, liên hệ Central Support với tên organization, namespace và mô tả vấn đề.

Không tự tạo nhiều organization hoặc namespace nhằm né usage limits. Việc phân nhóm phải phản ánh quyền sở hữu và cấu trúc quản trị thực tế; Sonatype có thể xem xét hoạt động và cách sử dụng Central theo điều khoản publisher.

## 3. Mở Usage Center và đọc các thẻ metric

Đăng nhập Central Portal và mở:

```text
Publishing -> Usage Center
https://central.sonatype.com/publishing/usage
```

Chọn organization cần kiểm tra ở danh sách phía trên. Tất cả số liệu trên trang được giới hạn theo organization đang chọn.

Usage Center cung cấp:

- Usage Overview tổng hợp cho organization trong tháng hiện tại.
- Các thẻ Total Release Size, File Count và Release Count.
- Relative Popularity để tham khảo mức độ được sử dụng của artifact.
- Bảng usage theo namespace.
- Tìm kiếm/sắp xếp namespace và export CSV.
- View Trends để xem xu hướng ba tháng gần nhất.

### Màu cảnh báo

Các thẻ metric hiển thị usage hiện tại, progress bar và trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
Xanh | Đang trong giới hạn |
Vàng từ 75% | Đang tiến gần giới hạn |
Đỏ từ 90% | Mức sử dụng đã tới vùng cảnh báo nghiêm trọng |

Màu cảnh báo là tín hiệu vận hành để nhóm hành động sớm. Không đợi tới khi bị từ chối publish mới tối ưu hoặc liên hệ Sonatype.

Relative Popularity là percentile rank về nhu cầu tải artifact so với publisher đang hoạt động trong ba tháng gần nhất. Đây là metric thông tin, không phải một trong ba publishing limits.

### Xem chi tiết theo namespace

Bảng namespace-level có thể hiển thị:

- Namespace/group ID.
- Release Size.
- File Count.
- Release Count.

Chỉ các namespace mà người dùng có quyền truy cập trong organization mới xuất hiện. Export CSV hữu ích khi cần phân tích riêng theo team, module, loại artifact hoặc thời gian.

### Xem xu hướng ba tháng

Nút View Trends trên từng thẻ cho phép xem xu hướng usage trong ba tháng gần nhất và các giới hạn tương ứng. Dùng biểu đồ này để nhận biết:

- Một đợt tăng đột biến do security release.
- Release frequency tăng đều theo thời gian.
- File count tăng do thêm classifier hoặc platform variant.
- Release size tăng do Javadoc/sources hoặc tài nguyên đóng gói.
- Usage lặp lại vượt ngưỡng, có nguy cơ bị enforcement.

Lưu ý: trend ba tháng chỉ phục vụ phân tích. Enforcement tính theo usage của tháng dương lịch hiện tại, không lấy trung bình ba tháng.

## 4. Ngưỡng hiện hành và cách đọc đúng

Sonatype có thể điều chỉnh threshold khi nhận thêm dữ liệu và phản hồi từ publisher. Vì vậy, ngưỡng thực tế của organization phải được đọc trong Usage Center; không nên copy một con số trong blog, bảng percentile hoặc tài liệu cũ rồi coi đó là quota áp dụng vĩnh viễn.

Tài liệu Publishing Limits công khai có bảng phân bố các mức usage theo percentile của publisher trong 90 ngày gần nhất. Bảng này giải thích cách Sonatype chọn nhóm publisher có volume cao để tập trung xem xét; nó **không phải bảng quota theo từng organization**.

Khi lập kế hoạch release:

1. Xem threshold hiện tại trên từng metric card.
2. Ghi lại usage hiện tại và phần capacity còn lại.
3. Ước lượng file count và dung lượng của release dự kiến từ bundle inventory.
4. Cộng dự kiến vào usage của tháng hiện tại.
5. Kiểm tra cả ba metric; một release có thể vượt một metric dù hai metric còn lại thấp.
6. Nếu dự kiến vượt ngưỡng, đánh giá tối ưu hoặc trao đổi với Sonatype trước khi publish.

Không lấy số liệu percentile 90th trong tài liệu công khai làm quota cá nhân. Threshold có thể khác do organization/namespace có approved increased limit hoặc exemption.

## 5. Grace period và enforcement

Vượt một threshold trong một tháng không làm Central chặn publish ngay lập tức. Theo chính sách hiện hành:

1. Khi vượt một threshold, organization/namespace liên quan bước vào **grace period 30 ngày**.
2. Usage Center hiển thị cảnh báo và số ngày grace period còn lại.
3. Nếu hết grace period mà metric vẫn vượt ngưỡng, các release mới làm usage tiếp tục vượt metric đó có thể bị từ chối.
4. Grace period được reset sau **hai tháng liên tiếp** có usage dưới giới hạn.
5. Nếu cần thêm thời gian để tối ưu hoặc chờ xét exemption, liên hệ Sonatype trước khi grace period kết thúc; việc gia hạn được xem xét từng trường hợp.

Enforcement áp dụng cho **metric và scope cụ thể** đã vượt ngưỡng. Đây không phải lệnh đình chỉ toàn bộ organization:

- Nếu File Count vượt ngưỡng, release mới làm File Count tiếp tục vượt có thể bị từ chối.
- Nếu Release Size vượt ngưỡng, release mới làm Release Size tiếp tục vượt có thể bị từ chối.
- Nếu Release Count vượt ngưỡng, release mới làm Release Count tiếp tục vượt có thể bị từ chối.

Namespace hoặc artifact có higher limit/exemption đã được duyệt được đánh giá theo threshold riêng. Artifact đã publish và việc consumer tải các artifact đã có không bị ảnh hưởng bởi publishing limits.

### Ví dụ grace period

Giả sử organization vượt File Count vào ngày 10 tháng 11:

- Central bắt đầu grace period 30 ngày.
- Nhóm rà soát file generated, classifier trùng và release plan.
- Nếu hết grace period mà File Count vẫn trên threshold, release mới làm số file tiếp tục vượt có thể bị từ chối.
- Nếu organization có hai tháng liên tiếp dưới threshold, một lần vượt trong tương lai sẽ bắt đầu grace period mới.

Đây là ví dụ minh họa cách vận hành, không phải lịch enforcement của một tài khoản cụ thể. Hãy dùng banner và ngày hiển thị trong Usage Center làm mốc thực tế.

### Security release khẩn cấp

Security fix khẩn cấp vẫn được tính vào usage tháng hiện tại. Nếu release dự kiến đẩy metric vượt threshold, liên hệ central-support@sonatype.com trước khi publish để Sonatype phối hợp. Một tháng vượt ngưỡng riêng lẻ kích hoạt grace period thay vì block ngay lập tức; đừng trì hoãn một bản vá bảo mật chỉ dựa trên suy đoán về quota.

## 6. Phân biệt giới hạn usage tháng với giới hạn upload và thời hạn lưu

Một số giới hạn vận hành thường bị nhầm với publishing limits:

| Loại | Quy định hiện hành | Phạm vi |
|---|---|---|
Publishing usage | File Count, Release Size, Release Count theo tháng | Organization/namespace |
Bundle upload | Archive upload tối đa 1 GB cho một request | Mỗi lần upload bundle |
Số archive mỗi request | Một archive cho mỗi publishing request; archive có thể chứa nhiều component | Mỗi request |
Deployment history | Deployment trên tab Deployments được dọn sau 90 ngày | Lịch sử deployment trong Portal |
SNAPSHOT retention | SNAPSHOT hiện được dọn sau 90 ngày | Snapshot repository |

Các con số 1 GB và 90 ngày không phải monthly usage threshold. Ngược lại, một bundle nhỏ hơn 1 GB vẫn có thể khiến organization vượt File Count, Release Size hoặc Release Count trong tháng.

### Bundle upload tối đa 1 GB

Central Publisher Portal hỗ trợ archive như ZIP hoặc TAR.GZ theo Maven Repository Layout. Một request upload chỉ gửi một archive, nhưng archive đó có thể chứa nhiều component. Kích thước archive tối đa là 1 GB.

Nếu upload thất bại hoặc không tạo deployment:

- Kiểm tra archive nhỏ hơn 1 GB.
- Giải nén archive bằng công cụ local để xác nhận file không hỏng.
- Kiểm tra cấu trúc thư mục theo GAV/Maven Repository Layout.
- Nếu archive hợp lệ và dưới giới hạn nhưng vẫn không upload được, gửi Central Support log, screenshot và bước tái hiện.

### Deployment history 90 ngày

Deployments hiển thị trong tab Deployments được dọn sau 90 ngày. Nhóm cần lưu deployment ID, tên, PURL/GAV, thời điểm, bundle manifest, trạng thái validation/publish và bằng chứng hậu kiểm vào hệ thống nội bộ. Đừng dùng tab Deployments như kho audit lâu dài.

### SNAPSHOT retention 90 ngày

SNAPSHOT là bản phát triển có thể bị ghi đè và không có bảo đảm bất biến như release. Central Portal dọn SNAPSHOT sau 90 ngày và không chạy validation giống release cố định. Đây là chính sách riêng với deployment cleanup và monthly usage.

## 7. Tối ưu File Count

Mục tiêu là publish đúng các file consumer cần, không loại bỏ thành phần bắt buộc.

### Kiểm tra inventory trước release

Tạo danh sách file cho từng GAV:

```text
date-utils-1.2.0.jar
date-utils-1.2.0.pom
date-utils-1.2.0-sources.jar
date-utils-1.2.0-javadoc.jar
date-utils-1.2.0.jar.asc
date-utils-1.2.0.pom.asc
date-utils-1.2.0-sources.jar.asc
date-utils-1.2.0-javadoc.jar.asc
```

Đây là inventory minh họa. Số file thực tế phụ thuộc packaging, classifiers và cấu hình build. Các artifact tiêu chuẩn cùng chữ ký theo yêu cầu Central cần được giữ lại.

Kiểm tra và loại bỏ nếu không cần:

- Archive trùng nội dung nhưng khác đuôi file.
- Classifier phụ không có consumer sử dụng.
- Generated file không dành cho phân phối.
- JAR/Javadoc/sources archive lặp do nhiều plugin attach cùng nội dung.
- Checksum file cho chữ ký `.asc` được plugin tạo thêm nhưng không cần theo cấu hình hiện hành.
- Metadata hoặc documentation archive riêng không phục vụ consumer.

Không xóa `.asc` hoặc nguồn/Javadoc JAR chỉ để giảm số file nếu Central yêu cầu chúng cho component đó. Trước khi thay đổi plugin, đối chiếu publishing requirements mới nhất.

### Lưu ý Gradle

Một số cấu hình Gradle publishing tạo thêm checksum file cho chữ ký `.asc`. Những file checksum bổ sung này thường không cần cho Maven Central và có thể làm tăng File Count đáng kể với release có nhiều artifact.

Kiểm tra task output và cấu hình signing/publishing plugin. Chỉ tắt checksum của signature nếu tài liệu công cụ và yêu cầu Central hiện hành xác nhận file đó không bắt buộc. Giữ checksum/signature bắt buộc cho artifact.

### Lưu ý Maven

Rà soát plugin tạo sources, Javadoc, assembly và attached artifacts. Tránh:

- Attach cùng một nội dung dưới nhiều classifier.
- Tạo archive documentation không dùng.
- Publish output trung gian hoặc test fixture.
- Chạy plugin generate archive hai lần trong cùng release.

## 8. Tối ưu Release Size

Release Size có thể giảm mà không làm thay đổi API hoặc nội dung cần phân phối:

- Loại bỏ tài nguyên không sử dụng khỏi JAR.
- Không nhúng ảnh, font, media hoặc fixture lớn nếu consumer không cần.
- Giữ sources/Javadoc tập trung vào nội dung công khai.
- Nén tài nguyên documentation phù hợp.
- Rà soát Javadoc để tránh bundle tài nguyên dư thừa.
- Tránh đóng gói cả thư mục build cache, test report hoặc file log vào artifact.

Trước khi loại bỏ file, xác nhận file không phải runtime resource, license, notice, schema hoặc dữ liệu mà consumer cần. Tối ưu dung lượng không được làm artifact thiếu chức năng hoặc metadata pháp lý.

## 9. Tối ưu Release Count

Release Count phản ánh tần suất publish. Nhóm có thể:

- Publish release-ready artifact thay vì publish mọi build trung gian.
- Gộp các thay đổi nhỏ vào một release khi không ảnh hưởng cadence sản phẩm.
- Tránh tạo release chỉ để sửa documentation/metadata không cần thiết.
- Dùng CI artifact hoặc repository staging nội bộ cho build kiểm thử.
- Dùng SNAPSHOT cho tích hợp phát triển khi phù hợp, hiểu rõ retention và không coi SNAPSHOT là release chính thức.
- Điều phối multi-module/BOM thành một release set hợp lý để giảm publish event trùng lặp.

Không trì hoãn bản vá bảo mật hoặc release cần thiết chỉ để tối ưu metric. Nếu một đợt release đặc biệt có thể đẩy usage qua threshold, chủ động trao đổi với Sonatype trước.

## 10. Xác định khi nào cần higher limit, exemption hoặc Publisher Pro

Publishing volume và commercial classification là hai yếu tố độc lập.

### Community open-source publishing

Maven Central vẫn miễn phí cho hoạt động community open-source thông thường. Dự án open-source có volume bất thường có thể yêu cầu higher limit hoặc exemption để Sonatype xem xét.

Khi gửi yêu cầu, chuẩn bị:

- Organization.
- Namespace/group ID.
- Mô tả dự án và mục đích community open-source.
- Giải thích mô hình publish và metric thường vượt.
- Usage là thường xuyên, đột biến hay do sự kiện cụ thể (ví dụ security fix).
- Lý do cần higher limit hoặc exemption.

### Company hoặc commercial publishing

Từ ngày **1-10-2026**, nếu artifact có tính chất thương mại — hỗ trợ adoption, integration hoặc operation của sản phẩm/dịch vụ thương mại — Maven Central Publisher Pro được yêu cầu, bất kể volume publish có nằm trong free thresholds hay không.

Các ví dụ Sonatype nêu gồm SDK, generated client, driver, agent, integration, platform component, developer tooling hoặc artifact được phát hành như một phần của commercial delivery model.

Một dự án open-source do công ty tài trợ không tự động bị xếp commercial. Yếu tố cần đánh giá là dự án có nằm trong commercial go-to-market motion hay phục vụ việc phân phối sản phẩm/dịch vụ thương mại hay không.

Nếu organization phát hành cả artifact thương mại và dự án community open-source thực sự độc lập, có thể yêu cầu xét miễn phân loại commercial theo từng artifact hoặc group ID. Hồ sơ cần nêu:

- Organization.
- Namespace/group ID hoặc artifact cần xét.
- Mô tả dự án và lý do không thuộc commercial go-to-market.
- Những artifact khác của organization vẫn có tính thương mại (nếu có).

Không suy luận commercial status chỉ từ việc repository là public hoặc source code có license open-source. Nếu chưa rõ, gửi mô tả use case cho Sonatype để được phân loại.

## 11. Lập kế hoạch usage theo tháng

Một quy trình theo dõi đơn giản:

1. **Đầu tháng:** chọn đúng organization trong Usage Center; lưu baseline ba metric và threshold hiện tại.
2. **Trước mỗi release:** tạo inventory file, tính tổng dung lượng bundle và xác định release event.
3. **Sau mỗi release:** kiểm tra Usage Center để cập nhật usage thực tế; lưu CSV nếu cần báo cáo.
4. **Khi đạt 75%:** cảnh báo owner, rà soát release plan và file generated.
5. **Khi đạt 90%:** lập kế hoạch tối ưu, xem xét release sắp tới và liên hệ Sonatype nếu có khả năng vượt threshold.
6. **Khi vượt threshold:** ghi nhận ngày bắt đầu grace period, owner xử lý và deadline hiển thị trong Portal.
7. **Trước khi hết grace period:** xác nhận usage đã dưới threshold, higher limit/exemption được duyệt hoặc Publisher Pro đã được thiết lập phù hợp.
8. **Cuối tháng:** lưu snapshot usage, CSV theo namespace và quyết định tối ưu cho tháng tiếp theo.

### Ví dụ bảng theo dõi nội bộ

| Metric | Usage hiện tại | Threshold trên Portal | Tỷ lệ | Dự báo cuối tháng | Owner |
|---|---:|---:|---:|---:|---|
File Count | 720 | Lấy từ Usage Center | Tính từ Portal | 910 | Release Engineering |
Release Size | 54 MB | Lấy từ Usage Center | Tính từ Portal | 70 MB | Build Engineering |
Release Count | 5 | Lấy từ Usage Center | Tính từ Portal | 7 | Release Manager |

Các số usage trong bảng là dữ liệu giả định để minh họa cách theo dõi; threshold phải lấy từ organization thực tế, không điền bằng bảng percentile công khai.

## 12. Xử lý khi số liệu Usage Center bất thường

Nếu usage không khớp với log phát hành nội bộ:

1. Chọn đúng organization ở Usage Center.
2. Kiểm tra bảng namespace để xác định namespace nào tạo ra file count, release size hoặc release count.
3. So sánh thời điểm publish trong Central Portal, release ledger và CI/CD.
4. Kiểm tra file inventory thực tế, gồm POM, artifact chính, sources/Javadoc, signatures và file phụ trợ.
5. Kiểm tra namespace được nhóm vào organization nào.
6. Export CSV và lưu ảnh/chú thích về metric bất thường.
7. Gửi Central Support organization, namespace, mô tả dự án, metric và lý do số liệu có vẻ sai.

Đừng tự kết luận rằng một deployment cũ bị dọn sau 90 ngày sẽ làm usage tháng trước biến mất. Deployment history retention và usage reporting là hai chức năng khác nhau; Usage Center có trend để xem dữ liệu lịch sử.

## 13. Checklist vận hành

### Theo dõi hàng tháng

- [ ] Chọn đúng organization trong Usage Center.
- [ ] Ghi lại threshold hiện hành cho File Count, Release Size và Release Count.
- [ ] Kiểm tra namespace-level usage và quyền truy cập.
- [ ] Xem View Trends ba tháng để nhận biết xu hướng.
- [ ] Theo dõi cảnh báo 75% và 90%.
- [ ] Lưu CSV và snapshot usage theo lịch vận hành.

### Trước release

- [ ] Đếm file từ bundle inventory, không chỉ đếm GAV.
- [ ] Tính tổng dung lượng file sẽ publish.
- [ ] Xác định số release event dự kiến.
- [ ] Loại bỏ file trùng/generated không cần thiết.
- [ ] Giữ artifact, POM, sources/Javadoc và chữ ký bắt buộc.
- [ ] Xác nhận archive dưới 1 GB cho một upload request.
- [ ] Nếu có nguy cơ vượt threshold, trao đổi với Sonatype trước khi publish.

### Khi vượt threshold

- [ ] Ghi ngày bắt đầu grace period và deadline trong Portal.
- [ ] Xác định metric và scope bị vượt.
- [ ] Lập kế hoạch giảm file count, release size hoặc release count tương ứng.
- [ ] Xem xét higher limit/exemption nếu là community open-source publishing hợp lệ.
- [ ] Đánh giá Publisher Pro nếu artifact có tính chất thương mại.
- [ ] Liên hệ Support trước khi grace period kết thúc nếu cần gia hạn/xem xét.
- [ ] Xác nhận trạng thái enforcement sau khi đã xử lý.

## 14. Bài tập tự kiểm tra

**Bài 1.** Một release có 3 module, mỗi module có JAR, POM, sources JAR, Javadoc JAR và chữ ký. Chỉ đếm ba GAV có đủ để ước lượng File Count không?

**Đáp án:** Không. File Count dựa trên số file thực tế được publish. Cần đếm từng artifact và chữ ký trong inventory; các file phụ trợ do build tool tạo ra cũng có thể làm tăng count.

**Bài 2.** Usage Center báo vàng ở 75% File Count. Nhóm nên chờ tới 90% mới hành động không?

**Đáp án:** Không. 75% là cảnh báo đang tiến gần capacity. Nên rà soát classifier, file trùng, output generated và release plan ngay.

**Bài 3.** Một tháng có release lớn khiến organization vượt threshold. Central có block ngay lập tức không?

**Đáp án:** Không. Một lần vượt threshold kích hoạt grace period 30 ngày. Nếu hết grace period mà usage vẫn vượt, các release mới tiếp tục làm vượt metric đó có thể bị từ chối.

**Bài 4.** Organization có usage thấp hơn free thresholds nhưng publish SDK phục vụ sản phẩm thương mại. Có cần xét Publisher Pro không?

**Đáp án:** Có. Commercial classification độc lập với volume; từ 1-10-2026, artifact có tính chất thương mại yêu cầu Maven Central Publisher Pro theo chính sách hiện hành.

**Bài 5.** Bundle ZIP có 1.2 GB nhưng organization còn nhiều monthly capacity. Upload có được chấp nhận không?

**Đáp án:** Không theo giới hạn upload bundle hiện hành. Một archive upload tối đa 1 GB cho mỗi request. Monthly usage capacity không thay thế giới hạn kích thước request.

**Bài 6.** Deployment biến mất khỏi tab Deployments sau 90 ngày. Điều đó có nghĩa artifact đã publish bị xóa khỏi Maven Central không?

**Đáp án:** Không. Portal dọn lịch sử deployment cũ; artifact đã công khai vẫn tồn tại theo chính sách repository. Nhóm cần lưu deployment ID và hồ sơ release nội bộ.

## 15. Quy trình vận hành đề xuất

1. **Chọn organization.** Mở Usage Center và xác nhận organization/namespace được quản lý đúng.
2. **Đọc metric.** Theo dõi File Count, Release Size, Release Count và threshold hiện hành.
3. **Dự báo release.** Đếm file, tính dung lượng và xác định release event dự kiến.
4. **Tối ưu hợp lý.** Loại bỏ file trùng/generated không cần thiết, giảm tài nguyên dư và gộp release khi phù hợp.
5. **Kiểm tra loại hình publishing.** Xác định artifact là community open-source hay có tính chất commercial.
6. **Publish có kiểm soát.** Bảo đảm archive dưới 1 GB và tuân thủ yêu cầu artifact.
7. **Cập nhật usage.** Sau publish, xem metric thực tế và lưu bằng chứng.
8. **Xử lý cảnh báo.** Ở 75% rà soát; ở 90% lập kế hoạch; khi vượt threshold theo dõi grace period.
9. **Làm việc với Sonatype.** Yêu cầu higher limit/exemption hoặc Publisher Pro theo loại publishing.
10. **Lưu hồ sơ.** Lưu CSV usage, deployment ID, inventory, release size, approval và quyết định vận hành.

## Tài liệu tham khảo

- [Sonatype — Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/)
- [Sonatype — Usage Center](https://central.sonatype.org/publish/publish-portal-usage-center/)
- [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/)
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/)
- [Sonatype — Deployment History Cleanup](https://central.sonatype.org/faq/what-happened-to-my-deployments/)
- [Sonatype — Maven Central Publishing Limits Now in Effect (1 October 2026)](https://community.sonatype.com/t/maven-central-publishing-limits-are-now-in-effect/16675)

Theo dõi usage theo tháng giúp nhóm phát hiện sớm xu hướng publish bất thường, dự báo release và tránh bị động khi enforcement bắt đầu. Hãy lấy threshold từ Usage Center của organization, phân biệt volume limits với yêu cầu commercial Publisher Pro, và tối ưu file/dung lượng/tần suất mà vẫn giữ đầy đủ artifact cần thiết cho consumer.
