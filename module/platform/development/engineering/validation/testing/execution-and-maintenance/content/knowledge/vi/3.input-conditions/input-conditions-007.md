# Phân biệt lỗi sản phẩm, lỗi triển khai và lỗi cấu hình

## Mục tiêu và phạm vi

Trong một đợt kiểm thử, cùng một biểu hiện như API trả về lỗi 500, trang không tải được hoặc dữ liệu hiển thị sai có thể bắt nguồn từ mã nguồn sản phẩm, quá trình triển khai hoặc cấu hình môi trường. Nếu phân loại ngay theo biểu hiện, nhóm dễ tạo defect sai, chuyển nhầm đầu mối hoặc tiếp tục chạy test trên một môi trường không đáp ứng điều kiện đầu vào.

Bài học này hướng dẫn cách phân biệt ba nhóm nguyên nhân trong quá trình chuẩn bị và thực thi kiểm thử:

- **Lỗi sản phẩm (product defect):** hành vi của sản phẩm không đáp ứng yêu cầu khi chạy đúng phiên bản và điều kiện cấu hình hợp lệ.
- **Lỗi triển khai (deployment error):** quá trình đưa một phiên bản hoặc thành phần lên môi trường không hoàn tất đúng cách, hoặc môi trường đang chạy không đúng artifact và trạng thái triển khai dự kiến.
- **Lỗi cấu hình (configuration error):** các tham số vận hành thực tế không khớp cấu hình được phê duyệt cho môi trường hoặc kịch bản kiểm thử.

Mục tiêu của việc phân loại là xác định đúng chủ sở hữu, bảo vệ tính hợp lệ của kết quả kiểm thử và lưu đủ bằng chứng để tái hiện. Một biểu hiện có thể liên quan đến nhiều nhóm nguyên nhân; vì vậy cần ghi nhận nguyên nhân chính, yếu tố góp phần và mức độ chắc chắn thay vì ép mọi sự cố vào một nhãn duy nhất.

## 1. Phân biệt ba nhóm nguyên nhân

### Lỗi sản phẩm

Lỗi sản phẩm xuất hiện khi mã nguồn, thiết kế hoặc xử lý nghiệp vụ tạo ra hành vi khác với yêu cầu đã thống nhất, trong khi phiên bản và điều kiện chạy đều hợp lệ.

Ví dụ:

- API tính tổng tiền sai với dữ liệu đầu vào hợp lệ.
- Người dùng có quyền phù hợp nhưng vẫn bị từ chối truy cập do logic kiểm tra quyền sai.
- Ứng dụng không xử lý đúng trường hợp biên được nêu trong tiêu chí chấp nhận.
- Sau khi lưu thành công, giao diện hoặc API trả về dữ liệu không nhất quán vì lỗi trong logic sản phẩm.

Dấu hiệu có giá trị là lỗi có thể tái hiện trên artifact đúng, với cấu hình hợp lệ và dữ liệu được kiểm soát. Tuy nhiên, không nhất thiết lỗi phải xuất hiện trên mọi môi trường: khác biệt về dữ liệu, tải hoặc nền tảng có thể làm lỗi chỉ xuất hiện trong một điều kiện nhất định.

**Đầu mối xử lý:** Developer hoặc Component Owner của thành phần liên quan. QA cung cấp bước tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng.

### Lỗi triển khai

Lỗi triển khai xảy ra trong quá trình phân phối, cài đặt, khởi động hoặc cập nhật phiên bản lên môi trường. Khi đó, trạng thái thực tế của môi trường có thể khác trạng thái mà kế hoạch kiểm thử yêu cầu.

Ví dụ:

- Pipeline triển khai nhầm artifact hoặc nhầm tag của image.
- Một phần instance đã cập nhật nhưng phần còn lại vẫn chạy phiên bản cũ.
- Pod hoặc service mới không khởi động được sau rollout.
- Migration cơ sở dữ liệu chưa chạy, chạy sai thứ tự hoặc không hoàn tất.
- Package, static asset hoặc service phụ thuộc cần thiết không được đưa lên môi trường.
- Pipeline báo thành công ở một bước nhưng bước xác minh sau triển khai không đạt.

Lỗi triển khai thường có liên hệ thời gian với một lần release, rollout, restart hoặc migration. Bằng chứng quan trọng gồm lịch sử pipeline, artifact digest, trạng thái rollout, phiên bản đang chạy trên từng instance, log khởi động và lịch sử migration.

**Đầu mối xử lý:** nhóm DevOps, Platform, Release Engineering hoặc người sở hữu quy trình triển khai. Developer cần tham gia nếu nguyên nhân nằm trong package hoặc yêu cầu khởi động của ứng dụng.

### Lỗi cấu hình

Lỗi cấu hình xảy ra khi giá trị cấu hình thực tế không phù hợp với baseline hoặc yêu cầu của môi trường. Ứng dụng có thể vẫn khởi động và health check vẫn đạt, nhưng một số chức năng hoạt động sai vì đang sử dụng endpoint, quyền, feature flag hoặc tham số không phù hợp.

Ví dụ:

- URL của dịch vụ xác thực trỏ sang endpoint cũ.
- Feature flag của chức năng cần kiểm thử đang tắt.
- Ứng dụng kết nối nhầm cơ sở dữ liệu hoặc sai schema.
- Timeout, connection pool hoặc giới hạn tài nguyên được đặt quá thấp.
- Chứng thư, trust store hoặc cấu hình TLS không phù hợp.
- Tài khoản dịch vụ thiếu quyền cần thiết.
- Biến môi trường bị thiếu, sai tên hoặc có giá trị khác với cấu hình được phê duyệt.

**Đầu mối xử lý:** Environment Owner, Configuration Owner hoặc nhóm quản lý nền tảng tương ứng. Nếu cấu hình được đóng gói và áp dụng tự động trong pipeline, cần phối hợp với nhóm triển khai để xác định lỗi nằm ở nội dung cấu hình hay bước áp dụng cấu hình.

### Bảng so sánh nhanh

| Tiêu chí | Lỗi sản phẩm | Lỗi triển khai | Lỗi cấu hình |
|---|---|---|---|
| Nguồn gốc chính | Logic, thiết kế hoặc mã nguồn | Phân phối, cài đặt, rollout, migration | Giá trị tham số và thiết lập môi trường |
| Điều kiện thường thấy | Build đúng, môi trường hợp lệ nhưng hành vi sai | Artifact hoặc trạng thái chạy không đúng kế hoạch | Ứng dụng có thể chạy nhưng nhận thiết lập sai |
| Bằng chứng ưu tiên | Bước tái hiện, request/response, log ứng dụng, test assertion | Pipeline, artifact digest, rollout, trạng thái instance, migration log | Baseline, giá trị cấu hình hiệu lực đã che bí mật, feature flag, endpoint, quyền |
| Chủ sở hữu chính | Developer / Component Owner | DevOps / Platform / Release Engineering | Environment Owner / Configuration Owner |
| Hướng xác minh | Tái hiện với điều kiện đầu vào hợp lệ và đối chiếu yêu cầu | Đối chiếu artifact và trạng thái triển khai với kế hoạch | Đối chiếu cấu hình hiệu lực với baseline được duyệt |

Bảng này định hướng điều tra ban đầu. Nhãn cuối cùng phải dựa trên bằng chứng về nguyên nhân, không chỉ dựa trên tên nhóm hoặc nơi đầu tiên phát hiện sự cố.

## 2. Những trường hợp dễ nhầm lẫn

Ba nhóm có thể tạo ra cùng một triệu chứng. Ví dụ, API đăng nhập trả về 503 có thể do logic sản phẩm xử lý phụ thuộc sai, service xác thực chưa được triển khai, hoặc URL của service bị cấu hình nhầm.

Một số trường hợp cần phân biệt kỹ:

- **Ứng dụng chạy phiên bản cũ:** nếu pipeline chọn nhầm artifact hoặc rollout không thay thế đủ instance, đây là lỗi triển khai. Nếu kế hoạch kiểm thử ghi sai phiên bản mục tiêu, đó là lỗi điều phối hoặc chuẩn bị đầu vào của lượt kiểm thử.
- **Feature flag tắt:** nếu baseline quy định flag phải bật nhưng giá trị hiệu lực đang tắt, đây là lỗi cấu hình. Nếu flag được bật đúng mà logic trong code vẫn bỏ qua flag, đó có thể là lỗi sản phẩm.
- **Thiếu migration:** nếu quy trình release bỏ qua migration bắt buộc, đây thường là lỗi triển khai. Nếu migration đã chạy đúng nhưng câu lệnh hoặc thiết kế schema sai, cần điều tra phần thay đổi sản phẩm hoặc migration.
- **Kết nối cơ sở dữ liệu thất bại:** endpoint, secret hoặc quyền sai thường là lỗi cấu hình; service hoặc migration không được triển khai đúng có thể là lỗi triển khai; code tạo kết nối sai dù cấu hình hợp lệ có thể là lỗi sản phẩm.
- **Chỉ một số instance trả kết quả khác nhau:** cần kiểm tra rollout không đồng nhất, cấu hình lệch giữa instance, cache hoặc dữ liệu. Chưa đủ căn cứ để kết luận lỗi sản phẩm.

Cũng cần phân biệt **nguyên nhân gốc** với **yếu tố góp phần**. Ví dụ, pipeline áp dụng nhầm ConfigMap khiến một endpoint sai. Nguyên nhân chính có thể là lỗi trong bước triển khai cấu hình; giá trị endpoint sai là biểu hiện trực tiếp. Báo cáo nên liên kết các sự kiện và ghi rõ cả hai thông tin.

Nếu cấu hình hợp lệ nhưng làm lộ ra một lỗi trong code, lỗi sản phẩm vẫn là nguyên nhân cần sửa. Một sản phẩm có thể cần xử lý an toàn hơn khi dịch vụ phụ thuộc chậm hoặc không khả dụng. Ngược lại, không nên ghi nhận defect sản phẩm chỉ vì môi trường đang trỏ đến một dịch vụ không đúng theo baseline.

## 3. Quy trình xác minh trước khi kết luận

Khi gặp một test case thất bại, hãy kiểm tra theo trình tự dưới đây. Trình tự này giúp xác định điều kiện đầu vào có hợp lệ hay không trước khi đánh giá hành vi sản phẩm.

### Bước 1 — Bảo toàn hiện trạng và ghi nhận biểu hiện

Ghi lại thời điểm, mã test case, mã lượt chạy, người thực thi, môi trường, build dự kiến, hành vi quan sát được và bằng chứng sẵn có. Nếu sự cố có thể biến mất sau restart hoặc rollout, cần lưu log và trạng thái trước khi thay đổi.

Mô tả điều quan sát được bằng dữ kiện. Ví dụ: “request đăng nhập trả HTTP 503, request ID abc..., xảy ra trên QA-02” hữu ích hơn kết luận “dịch vụ xác thực bị lỗi”.

Không đưa secret, token, mật khẩu hoặc dữ liệu cá nhân vào defect. Khi cần chia sẻ cấu hình, chỉ lưu tên tham số, trạng thái, fingerprint hoặc giá trị đã che theo quy định bảo mật.

### Bước 2 — Xác minh artifact và phiên bản đang chạy

Đối chiếu phiên bản yêu cầu với phiên bản thực tế:

- Build number, commit SHA, release tag hoặc image digest.
- Artifact được pipeline tạo và artifact được triển khai.
- Phiên bản trên từng instance, pod hoặc node.
- Thời điểm rollout và trạng thái hoàn tất.
- Thành phần phụ thuộc hoặc migration đi kèm release.

Không chỉ dựa vào nhãn hiển thị như latest hoặc tên môi trường. Ưu tiên định danh bất biến như digest hoặc commit SHA. Nếu các instance đang chạy nhiều phiên bản ngoài dự kiến, dừng việc kết luận lỗi sản phẩm cho đến khi trạng thái triển khai được làm rõ.

### Bước 3 — Xác minh trạng thái triển khai

Kiểm tra pipeline và trạng thái vận hành:

- Các stage build, package, deploy, migration và post-deploy check có hoàn tất không?
- Rollout có đủ replica và tất cả instance đã sẵn sàng không?
- Có restart loop, image pull error, lỗi mount volume hoặc lỗi khởi động không?
- Health check và smoke test sau triển khai có đạt không?
- Có thay đổi thủ công hoặc rollback nào sau pipeline không?

Pipeline màu xanh không tự động chứng minh môi trường đúng. Cần xác minh artifact và trạng thái runtime thực tế.

### Bước 4 — Đối chiếu cấu hình hiệu lực

So sánh cấu hình đang được ứng dụng sử dụng với baseline đã phê duyệt cho môi trường và kịch bản:

- Endpoint của API và dịch vụ phụ thuộc.
- Feature flag và tham số theo tenant hoặc nhóm người dùng.
- Kết nối cơ sở dữ liệu, cache, message broker.
- Timeout, retry, pool size và giới hạn tài nguyên.
- Quyền của service account, role và policy.
- TLS, chứng thư, DNS và proxy.
- Biến môi trường, ConfigMap, secret reference và cấu hình mount.

Kiểm tra giá trị hiệu lực tại runtime khi có thể; chỉ xem file cấu hình nguồn có thể bỏ sót override từ biến môi trường, secret store, tham số dòng lệnh hoặc hệ thống quản lý cấu hình. Không xuất giá trị bí mật vào log hoặc báo cáo.

### Bước 5 — Kiểm tra dữ liệu và dịch vụ phụ thuộc

Xác nhận dữ liệu kiểm thử đúng trạng thái, tài khoản có quyền cần thiết, dịch vụ phụ thuộc sẵn sàng và các thành phần dùng chung không bị thay đổi ngoài dự kiến. Kiểm tra đồng hồ hệ thống, DNS, chứng thư và kết nối mạng nếu triệu chứng có liên quan.

Đây là bước quan trọng vì lỗi dữ liệu hoặc phụ thuộc có thể bị nhầm với cả lỗi sản phẩm lẫn lỗi cấu hình. Nếu điều kiện đầu vào không đáp ứng, ghi nhận blocker hoặc incident phù hợp và tạm dừng phần kiểm thử chịu ảnh hưởng.

### Bước 6 — Tái hiện có kiểm soát và cô lập nguyên nhân

Khi môi trường đã được xác minh, chạy lại một trường hợp tối thiểu với dữ liệu và điều kiện được kiểm soát. Nếu có thể, so sánh:

- Cùng test case trên build đã biết là tốt và build đang kiểm thử.
- Cùng build trên môi trường có baseline hợp lệ và môi trường gặp sự cố.
- Cùng build, cùng dữ liệu nhưng thay đổi một tham số cấu hình đã được phê duyệt.
- Các instance khác nhau trong cùng một rollout.

Chỉ thay đổi một yếu tố trong mỗi lần so sánh. Ghi lại từng thay đổi và kết quả. Không tự ý sửa cấu hình hoặc restart trước khi thu thập bằng chứng; thao tác đó có thể xóa dấu vết và làm mất khả năng tái hiện. Mọi thay đổi phải theo quy trình kiểm soát môi trường.

### Bước 7 — Phân loại, chuyển giao và cập nhật trạng thái

Kết luận sơ bộ theo bằng chứng:

- Nếu artifact và cấu hình hợp lệ, điều kiện kiểm thử đáp ứng, nhưng hành vi vẫn vi phạm yêu cầu: tạo hoặc cập nhật defect sản phẩm.
- Nếu artifact, rollout, migration hoặc trạng thái runtime không đúng kế hoạch: mở incident triển khai và chuyển nhóm sở hữu release.
- Nếu cấu hình hiệu lực khác baseline: mở incident cấu hình và chuyển Environment Owner hoặc Configuration Owner.
- Nếu chưa đủ dữ kiện: giữ trạng thái đang điều tra, chỉ rõ thông tin cần thu thập và người chịu trách nhiệm tiếp theo.

Khi phát hiện nhiều nguyên nhân liên quan, tạo bản ghi chính cho sự cố điều phối và liên kết defect hoặc incident phụ. Không đóng báo cáo chỉ vì đã chuyển cho nhóm khác.

## 4. Cây quyết định phân loại

Sơ đồ sau là hướng dẫn triage ban đầu. Mỗi nhánh cần được xác nhận bằng dữ liệu của lượt chạy.

~~~mermaid
flowchart TD
    A["Test case có kết quả bất thường"] --> B["Ghi nhận biểu hiện và bảo toàn bằng chứng"]
    B --> C{"Artifact đúng phiên bản và digest?"}
    C -->|Không| D["Incident triển khai"]
    C -->|Có| E{"Rollout, instance và migration đúng trạng thái?"}
    E -->|Không| D
    E -->|Có| F{"Cấu hình hiệu lực khớp baseline?"}
    F -->|Không| G["Incident cấu hình"]
    F -->|Có| H{"Dữ liệu và dịch vụ phụ thuộc hợp lệ?"}
    H -->|Không| I["Incident dữ liệu hoặc phụ thuộc"]
    H -->|Có| J{"Hành vi vẫn vi phạm yêu cầu khi tái hiện?"}
    J -->|Có| K["Defect sản phẩm"]
    J -->|Không| L["Điều tra thêm, ghi rõ mức độ chưa chắc chắn"]
    D --> M["Khôi phục điều kiện và chạy lại test bị ảnh hưởng"]
    G --> M
    I --> M
    M --> N["Lưu kết quả mới và liên kết incident với test run"]
~~~

Sơ đồ không thay thế phán đoán kỹ thuật. Một lỗi triển khai có thể đồng thời làm cấu hình sai; một lỗi sản phẩm có thể chỉ xuất hiện khi cấu hình hợp lệ kích hoạt một nhánh code đặc biệt. Khi có nhiều bằng chứng, ghi nguyên nhân chính và mối liên hệ giữa các bản ghi.

## 5. Bằng chứng cần thu thập

Bằng chứng phải cho phép một người khác hiểu được điều kiện đã chạy, tái hiện hiện tượng và kiểm tra kết luận phân loại.

| Nhóm bằng chứng | Thông tin cần lưu | Mục đích |
|---|---|---|
| Test execution | Test case, run ID, bước chạy, expected/actual, thời điểm, người chạy | Liên kết triệu chứng với kịch bản |
| Artifact | Build, commit, release tag, image digest, package version | Xác nhận đúng phiên bản |
| Deployment | Pipeline run, rollout history, trạng thái instance, migration log | Phát hiện triển khai sai hoặc chưa hoàn tất |
| Configuration | Baseline/version cấu hình, tên tham số, giá trị đã che hoặc fingerprint, feature flag | Xác định cấu hình lệch |
| Runtime | Application log, platform log, metric, trace, request/correlation ID | Theo dấu luồng xử lý và phụ thuộc |
| Dependency và data | Health check, endpoint, trạng thái dữ liệu, quyền truy cập | Xác nhận điều kiện đầu vào |
| Thay đổi gần nhất | Release, config change, restart, rollback, thao tác thủ công | Liên hệ sự cố với thay đổi |

Một defect hoặc incident nên có liên kết đến run, test case, build và môi trường. Với lỗi chỉ xảy ra ngẫu nhiên, ghi số lần thử, số lần thất bại, khoảng thời gian và điều kiện mỗi lần chạy. Không chỉ đính kèm ảnh chụp màn hình nếu log hoặc request ID cần thiết để truy vết.

## 6. Ví dụ thực tế

### Ví dụ 1 — API trả lỗi sau khi cập nhật phiên bản

Một test case tạo đơn hàng nhận HTTP 500 sau lần release mới.

- QA ghi lại request ID, thời điểm, build và dữ liệu kiểm thử.
- Nhóm vận hành kiểm tra digest của image và nhận thấy một số instance vẫn chạy bản trước.
- Rollout chưa hoàn tất nên các request đi vào những instance có hành vi khác nhau.

**Phân loại:** lỗi triển khai. Trước khi môi trường đồng nhất, kết quả test không đủ điều kiện để kết luận logic tạo đơn hàng bị lỗi. Sau khi rollout hoàn tất, QA chạy lại test và kiểm tra xem lỗi còn tồn tại hay không.

### Ví dụ 2 — Đăng nhập không kết nối được dịch vụ xác thực

Smoke test đăng nhập thất bại trên QA-02 nhưng cùng build chạy được trên QA-01.

- Artifact và trạng thái rollout trên hai môi trường giống nhau.
- Cấu hình hiệu lực của QA-02 trỏ đến hostname xác thực cũ.
- Baseline của QA-02 quy định hostname mới.

**Phân loại:** lỗi cấu hình. Environment Owner sửa cấu hình qua quy trình được phê duyệt, xác minh kết nối rồi thông báo QA chạy lại. Nếu cấu hình được pipeline áp dụng sai, cần liên kết thêm incident triển khai để theo dõi nguyên nhân trong quy trình phát hành.

### Ví dụ 3 — Tính phí sai với cấu hình hợp lệ

Test case tính phí trả về số tiền cao hơn kết quả mong đợi. Nhóm xác minh build đúng, rollout hoàn tất, cấu hình thuế và tiền tệ khớp baseline, dữ liệu đầu vào đúng.

Khi chạy lại cùng request trên môi trường ổn định, kết quả sai vẫn tái hiện và log cho thấy logic làm tròn áp dụng sai quy tắc nghiệp vụ.

**Phân loại:** lỗi sản phẩm. QA tạo defect với dữ liệu đầu vào, kết quả mong đợi, kết quả thực tế và request ID; Developer điều tra logic tính phí. Sau khi có bản sửa, QA retest và chạy regression các trường hợp tính phí liên quan.

### Ví dụ 4 — Feature flag không bật sau triển khai

Chức năng xuất báo cáo không xuất hiện sau một release. Build đúng và toàn bộ instance đã sẵn sàng. Feature flag của môi trường đang tắt dù kịch bản kiểm thử yêu cầu bật.

**Phân loại ban đầu:** lỗi cấu hình. Nếu điều tra cho thấy pipeline release không áp dụng file cấu hình đã khai báo, ghi nhận thêm lỗi triển khai là nguyên nhân của việc cấu hình sai. Sau khi khôi phục baseline, QA xác minh chức năng và tiếp tục kiểm thử.

## 7. Quy tắc cập nhật trạng thái test và quản lý defect/incident

Không phải mọi test case có biểu hiện thất bại đều nên được ghi nhận là Failed do sản phẩm. Chọn trạng thái dựa trên điều kiện kiểm thử:

| Trạng thái | Khi sử dụng |
|---|---|
| Passed | Điều kiện đầu vào hợp lệ và kết quả thực tế đáp ứng expected result |
| Failed | Điều kiện đầu vào hợp lệ nhưng hành vi sản phẩm không đáp ứng yêu cầu |
| Blocked | Không thể thực thi đáng tin cậy do triển khai, cấu hình, dữ liệu hoặc phụ thuộc chưa sẵn sàng |
| Not Run | Chưa thực hiện test case |
| Inconclusive / Needs Investigation | Đã chạy nhưng bằng chứng chưa đủ để xác định kết quả theo quy tắc dự án |

Tên trạng thái có thể khác theo công cụ quản lý test. Điều quan trọng là không chuyển một test bị Blocked thành Passed chỉ vì chạy lại sau khi môi trường được sửa; lần chạy mới phải có kết quả và bằng chứng riêng. Giữ lịch sử lần chạy đầu để truy vết ảnh hưởng của sự cố.

Defect sản phẩm và incident triển khai/cấu hình có mục đích theo dõi khác nhau:

- **Defect:** ghi nhận hành vi sản phẩm không đáp ứng yêu cầu, có bước tái hiện và tiêu chí xác minh bản sửa.
- **Incident:** ghi nhận sự cố làm môi trường hoặc dịch vụ không đáp ứng trạng thái vận hành cần thiết, có phạm vi ảnh hưởng, người xử lý và điều kiện khôi phục.

Nếu một incident dẫn đến phát hiện defect, liên kết hai bản ghi. Không gộp chúng nếu có chủ sở hữu, hành động khắc phục hoặc điều kiện đóng khác nhau.

## 8. Phòng ngừa bằng kiểm tra điều kiện đầu vào và CI/CD

Phân loại chính xác bắt đầu từ việc chuẩn hóa môi trường trước khi chạy test. Test Lead và Environment Owner nên xác định một baseline có thể truy vết cho mỗi môi trường, bao gồm phiên bản, cấu hình, dịch vụ phụ thuộc và dữ liệu cần thiết.

Các kiểm tra trước khi chạy có thể tự động hóa trong pipeline:

1. **Artifact verification:** xác nhận build, commit và digest đúng với release được yêu cầu.
2. **Deployment verification:** kiểm tra rollout hoàn tất, replica sẵn sàng, migration thành công và health check đạt.
3. **Configuration validation:** kiểm tra schema, biến bắt buộc, endpoint, feature flag và phiên bản cấu hình. Không in secret ra log.
4. **Dependency readiness:** kiểm tra khả năng kết nối đến dịch vụ phụ thuộc, cơ sở dữ liệu, broker và các thành phần cần thiết.
5. **Smoke test:** chạy một tập test ngắn để xác nhận luồng quan trọng hoạt động trên môi trường vừa triển khai.
6. **Evidence capture:** lưu build, cấu hình đã che bí mật, trạng thái triển khai và log của bước kiểm tra.

Một preflight gate có thể chặn test suite khi artifact sai, rollout chưa ổn định hoặc cấu hình bắt buộc không hợp lệ. Pipeline cần trả về nguyên nhân và nhóm nhận xử lý để tránh cảnh báo chung chung.

Cấu hình nên được quản lý theo phiên bản và thay đổi qua quy trình có review. Mỗi lần thay đổi cần có người thực hiện, lý do, phạm vi, thời điểm và khả năng rollback. Phát hiện configuration drift định kỳ giúp tránh tình trạng hai môi trường cùng tên nhưng có hành vi khác nhau.

Đối với test tự động, có thể thêm bước kiểm tra điều kiện đầu vào trước khi chạy suite. Nếu điều kiện không đạt, pipeline nên đánh dấu suite bị chặn và lưu báo cáo preflight. Không dùng retry liên tục để che lỗi triển khai hoặc cấu hình; retry chỉ có ý nghĩa khi có chính sách rõ ràng cho lỗi tạm thời và vẫn giữ lại kết quả lần đầu.

## 9. Phân công và chuyển giao xử lý

| Vai trò | Trách nhiệm trong phân loại |
|---|---|
| Test Executor | Ghi nhận triệu chứng, điều kiện chạy, kết quả và bằng chứng; không tự kết luận nguyên nhân khi chưa đủ dữ kiện |
| Test Lead | Đánh giá phạm vi ảnh hưởng, quyết định tạm dừng hoặc tiếp tục nhóm test, bảo đảm có người nhận xử lý |
| Defect Triage Owner | Kiểm tra báo cáo, phân loại sơ bộ, phát hiện trùng lặp và chuyển defect đến Component Owner |
| Environment Owner | Xác minh baseline, cấu hình hiệu lực, phụ thuộc và trạng thái môi trường; điều phối khôi phục |
| DevOps / Release Owner | Điều tra artifact, pipeline, rollout, migration và quy trình phát hành |
| Developer / Component Owner | Điều tra lỗi logic hoặc hành vi sản phẩm sau khi điều kiện đầu vào đã được xác minh |

Mỗi lần chuyển giao cần có người nhận, thời điểm, mức độ ảnh hưởng, bằng chứng và hành động tiếp theo. Nếu chưa thể xác định chủ sở hữu cuối cùng, Defect Triage Owner hoặc Test Lead tiếp tục giữ đầu mối theo dõi cho đến khi có xác nhận tiếp nhận.

Sau khi khắc phục:

- Với lỗi triển khai, xác nhận artifact và trạng thái runtime đúng kế hoạch.
- Với lỗi cấu hình, xác nhận cấu hình hiệu lực khớp baseline và không làm lộ secret.
- Với lỗi sản phẩm, xác nhận bản sửa được triển khai và chạy retest cùng regression liên quan.
- Với mọi nhóm, cập nhật incident hoặc defect, liên kết kết quả test mới và lưu bằng chứng.

## 10. Checklist trước khi kết luận lỗi

**Xác nhận điều kiện đầu vào**

- [ ] Đúng môi trường, build, commit và artifact digest.
- [ ] Tất cả instance chạy đúng phiên bản và rollout đã hoàn tất.
- [ ] Migration và bước post-deploy cần thiết đã thành công.
- [ ] Cấu hình hiệu lực khớp baseline đã được phê duyệt.
- [ ] Feature flag, endpoint, quyền và dịch vụ phụ thuộc đúng với kịch bản.
- [ ] Dữ liệu kiểm thử và tài khoản hợp lệ.

**Xác minh hiện tượng**

- [ ] Đã ghi expected result và actual result.
- [ ] Có timestamp, test case, run ID và request/correlation ID khi phù hợp.
- [ ] Đã lưu log và bằng chứng trước khi thay đổi môi trường.
- [ ] Đã thử tái hiện trong điều kiện được kiểm soát.
- [ ] Đã kiểm tra thay đổi gần nhất và các yếu tố có thể gây nhiễu.

**Chuyển giao và theo dõi**

- [ ] Đã phân loại sơ bộ là product defect, deployment incident, configuration incident hoặc nhóm khác.
- [ ] Đã chỉ định người nhận và hành động tiếp theo.
- [ ] Test bị ảnh hưởng được đánh dấu Blocked hoặc trạng thái tương đương khi điều kiện không hợp lệ.
- [ ] Các bản ghi liên quan được liên kết với test run và build.
- [ ] Kết quả retest/regression sau khắc phục có bằng chứng riêng.

Một kết luận tốt cho biết điều gì đã xảy ra, điều kiện nào đã được xác minh, bằng chứng nào hỗ trợ phân loại và ai đang chịu trách nhiệm bước tiếp theo. Khi nhóm giữ được các thông tin này từ chuẩn bị môi trường đến thực thi và phân tích thất bại, kết quả kiểm thử sẽ có thể tái lập, truy vết và sử dụng đáng tin cậy trong chu trình CI/CD.

