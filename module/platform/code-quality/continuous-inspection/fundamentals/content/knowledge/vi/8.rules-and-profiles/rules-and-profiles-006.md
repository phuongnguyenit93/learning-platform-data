# Kế thừa, tùy chỉnh và tái sử dụng cấu hình giữa dự án

Khi một tổ chức có nhiều kho mã hoặc nhiều nhóm phát triển, việc cấu hình quy tắc phân tích riêng cho từng dự án dễ tạo ra khác biệt khó kiểm soát. Một dự án có thể bật quy tắc bảo mật, dự án khác lại bỏ qua; cùng một lỗi có thể được phân loại với mức độ khác nhau; khi tiêu chuẩn chung thay đổi, quản trị viên phải cập nhật nhiều cấu hình thủ công.

**Kế thừa, tùy chỉnh và tái sử dụng cấu hình** giúp giải quyết vấn đề này bằng cách xây dựng một bộ quy tắc nền dùng chung, sau đó cho phép từng nhóm bổ sung những yêu cầu phù hợp với ngôn ngữ, kiến trúc và rủi ro của dự án. Trong đánh giá chất lượng mã liên tục, cách tổ chức này giúp rule và quality profile nhất quán qua commit, pull request (PR) và CI, đồng thời giữ được khả năng điều chỉnh có kiểm soát.

## 1. Phân biệt rule và quality profile

Trước khi thiết kế kế thừa, cần phân biệt hai khái niệm nền tảng:

- **Rule (quy tắc):** mô tả một điều kiện hoặc mẫu cần kiểm tra trong mã, chẳng hạn biến không được sử dụng, tài nguyên không được giải phóng, truy vấn có nguy cơ không an toàn hoặc phương thức có độ phức tạp cao.
- **Quality profile (hồ sơ chất lượng):** tập hợp các rule được chọn và cấu hình để áp dụng cho một ngôn ngữ hoặc phạm vi phân tích. Profile quyết định những rule nào được kích hoạt và, tùy công cụ, có thể quy định tham số, mức độ hoặc cách xử lý của từng rule.

Một rule có thể tồn tại trong danh mục của nền tảng nhưng không được kích hoạt trong profile của một dự án. Ngược lại, cùng một rule có thể được dùng trong nhiều profile với cấu hình hoặc tham số khác nhau nếu nền tảng hỗ trợ.

Ví dụ, danh mục rule có thể chứa:

- `no-unused-vars`: phát hiện biến không được sử dụng.
- `avoid-hardcoded-credentials`: phát hiện mẫu thông tin xác thực được ghi cứng.
- `close-resources`: kiểm tra việc giải phóng tài nguyên.
- `method-complexity-limit`: cảnh báo phương thức vượt ngưỡng độ phức tạp.

Một profile nền có thể kích hoạt các rule quan trọng cho toàn tổ chức. Profile của một nhóm xử lý dữ liệu nhạy cảm có thể bổ sung rule liên quan tới logging hoặc validation. Profile của dự án khác có thể dùng cùng bộ rule nền nhưng điều chỉnh tham số phù hợp với đặc thù ngôn ngữ hoặc kiến trúc.

Tên rule trong ví dụ chỉ mang tính minh họa; ID, tham số và khả năng cấu hình thực tế phụ thuộc analyzer và nền tảng được sử dụng.

## 2. Vì sao cần kế thừa và tái sử dụng cấu hình?

Khi số lượng dự án tăng, cấu hình độc lập cho từng dự án có thể tạo ra một số vấn đề:

- **Lệch tiêu chuẩn:** các nhóm áp dụng rule khác nhau dù cùng chịu một chính sách kỹ thuật.
- **Khó cập nhật:** khi một rule bảo mật mới được yêu cầu, người quản trị phải tìm và sửa từng profile.
- **Khó giải thích:** cùng một loại finding có thể xuất hiện ở dự án này nhưng không xuất hiện ở dự án khác do cấu hình khác nhau.
- **Trùng lặp:** nhiều profile chứa gần như cùng một tập rule, khiến việc duy trì tốn công và dễ sai.
- **Khó kiểm soát ngoại lệ:** nhóm có thể tắt rule chung để xử lý một tình huống riêng, vô tình làm giảm tiêu chuẩn của toàn dự án.
- **Khó so sánh chất lượng:** kết quả coverage, issue hoặc mức độ tuân thủ giữa các dự án có thể không tương đương nếu rule set khác nhau mà không được ghi nhận.

Tái sử dụng cấu hình tạo ra một tiêu chuẩn nền nhất quán. Kế thừa cho phép nhóm nhận thay đổi chung mà không phải sao chép toàn bộ profile. Tùy chỉnh có kiểm soát vẫn cho phép dự án đáp ứng yêu cầu đặc thù mà không làm mất khả năng truy vết.

## 3. Các mô hình tổ chức profile

Không phải nền tảng nào cũng hỗ trợ kế thừa profile theo cùng một cách. Một số công cụ có profile cha/con; một số chỉ cho phép sao chép hoặc gán profile; một số khác quản lý cấu hình qua file trong kho mã. Cần chọn mô hình dựa trên khả năng thực tế của công cụ.

### 3.1. Một profile dùng chung

Tất cả dự án cùng ngôn ngữ sử dụng một profile chung do nhóm nền tảng hoặc nhóm chất lượng quản lý.

**Ưu điểm:** dễ duy trì, ít lệch cấu hình và đơn giản khi áp dụng thay đổi rule.

**Hạn chế:** có thể quá tổng quát nếu các dự án có rủi ro, framework hoặc giai đoạn trưởng thành khác nhau. Một thay đổi chung cũng có thể ảnh hưởng đồng thời tới nhiều nhóm.

Mô hình này phù hợp khi các dự án có tiêu chuẩn tương đối giống nhau và tổ chức muốn kiểm soát tập trung.

### 3.2. Profile cha và profile con

Profile cha chứa tiêu chuẩn nền. Profile con kế thừa các rule được kích hoạt từ cha rồi bổ sung hoặc tùy chỉnh phần riêng nếu nền tảng hỗ trợ.

```mermaid
flowchart TD
    A[Profile nền của tổ chức] --> B[Profile nhóm dịch vụ]
    A --> C[Profile nhóm ứng dụng]
    B --> D[Profile dự án xử lý dữ liệu]
    B --> E[Profile dự án API]
    C --> F[Profile dự án web]
```

Ví dụ:

- Profile nền: các rule bắt buộc về lỗi tiềm ẩn, bảo mật và chuẩn mã.
- Profile nhóm dịch vụ: bổ sung rule về xử lý API, logging và quản lý tài nguyên.
- Profile dự án: điều chỉnh tham số hoặc bổ sung rule cho một framework cụ thể.

Mô hình cha/con giúp chia sẻ chính sách theo tầng. Tuy nhiên, nhóm cần hiểu cách nền tảng xử lý rule kế thừa, rule bị vô hiệu hóa, tham số và mức độ. Có công cụ chỉ cho phép kế thừa một phần hoặc không cho phép profile con ghi đè một số thuộc tính.

### 3.3. Sao chép profile làm điểm khởi đầu

Nếu công cụ không hỗ trợ kế thừa động, nhóm có thể sao chép một profile chuẩn làm cơ sở cho dự án. Sau đó, profile mới được quản lý riêng.

Ưu điểm là dự án có quyền kiểm soát độc lập. Hạn chế là thay đổi ở profile gốc không tự động lan sang bản sao. Theo thời gian, các bản sao có thể lệch nhau và khó đồng bộ.

Nếu chọn cách sao chép, cần lưu nguồn gốc, phiên bản hoặc mốc tạo bản sao, người chịu trách nhiệm và lịch rà soát để biết khi nào cần đồng bộ lại.

### 3.4. Cấu hình dưới dạng mã (configuration as code)

Một số hệ thống cho phép lưu cấu hình analyzer, linter hoặc rule set trong kho mã. Khi đó, cấu hình có thể được review, kiểm soát phiên bản và triển khai qua CI giống như mã ứng dụng.

Ví dụ, một repository dùng file cấu hình chung và file bổ sung theo dự án:

```text
quality-config/
  organization-baseline.yml
  language-typescript.yml
  language-java.yml
  teams/
    data-services.yml
  projects/
    orders-api.yml
```

Đây là cách tổ chức minh họa, không phải cấu trúc bắt buộc. Cần xác định rõ thứ tự nạp cấu hình, cách hợp nhất các file và cách xử lý xung đột. Nếu công cụ không hỗ trợ import hoặc composition, việc đặt nhiều file trong cùng repository không tự tạo ra quan hệ kế thừa.

## 4. Cách hiểu quan hệ kế thừa

Trong mô hình profile cha/con, profile con thường nhận một phần hoặc toàn bộ cấu hình từ profile cha. Phần cấu hình có thể được chia thành:

- **Inherited rules:** rule được kích hoạt từ profile cha.
- **Local rules:** rule được profile con bổ sung riêng.
- **Overrides:** thay đổi thuộc tính của rule kế thừa, chẳng hạn tham số hoặc mức độ, nếu nền tảng cho phép.
- **Disabled/excluded rules:** rule bị tắt hoặc loại khỏi phạm vi, theo quyền và chính sách của nền tảng.

Không nên giả định mọi công cụ đều hỗ trợ đầy đủ bốn loại thao tác. Một số công cụ chỉ cho phép profile con thêm rule; một số cho phép thay đổi tham số nhưng không cho phép tắt rule bắt buộc; một số không có quan hệ cha/con mà chỉ cung cấp chức năng clone. Cần kiểm tra tài liệu và thử nghiệm trên profile mẫu trước khi thiết kế quy trình quản trị.

### Ví dụ hợp nhất cấu hình

Giả sử profile nền kích hoạt các rule sau:

| Rule | Cấu hình nền |
|---|---|
| Phát hiện lỗi tiềm ẩn | Bật |
| Kiểm tra bí mật ghi cứng | Bật |
| Biến không sử dụng | Bật |
| Độ phức tạp phương thức | Ngưỡng 12, minh họa |

Một profile nhóm dịch vụ bổ sung:

| Rule | Cấu hình nhóm |
|---|---|
| Kiểm tra dữ liệu log nhạy cảm | Bật |
| Kiểm tra timeout khi gọi dịch vụ ngoài | Bật |
| Độ phức tạp phương thức | Ngưỡng 10 nếu nền tảng cho phép override |

Kết quả mong muốn là profile nhóm nhận các rule nền và có thêm các rule phù hợp với nhóm. Với rule complexity, nhóm chỉ thay đổi ngưỡng khi có lý do kỹ thuật và được phép theo chính sách. Nếu nền tảng không hỗ trợ override, có thể phải chọn một profile riêng hoặc dùng cơ chế cấu hình khác.

## 5. Thiết kế bộ quy tắc nền

Profile nền cần đủ ổn định để mọi dự án có thể sử dụng, nhưng không nên chứa mọi rule có sẵn trong analyzer. Một baseline tốt tập trung vào các quy tắc có giá trị cao, ít phụ thuộc vào ngữ cảnh riêng và phù hợp với chính sách tổ chức.

Có thể phân chia rule theo nhóm:

| Nhóm rule | Mục đích | Ví dụ phạm vi |
|---|---|---|
| Correctness | Phát hiện hành vi sai hoặc lỗi tiềm ẩn | Null handling, tài nguyên, điều kiện không hợp lệ |
| Security | Giảm rủi ro bảo mật | Secret, input validation, thao tác nhạy cảm |
| Reliability | Tăng độ ổn định khi vận hành | Timeout, xử lý exception, lỗi tài nguyên |
| Maintainability | Hỗ trợ khả năng hiểu và sửa đổi | Complexity, duplication, code smell |
| Consistency | Thống nhất phong cách và quy ước | Naming, import, formatting |

Với mỗi rule nền, cần ghi rõ:

- Mục tiêu và vấn đề mà rule phát hiện.
- Ngôn ngữ, framework hoặc phiên bản áp dụng.
- Mức độ và tham số mặc định.
- Có được phép tùy chỉnh hay không.
- Cách xử lý false positive và quy trình xin ngoại lệ.
- Tác động dự kiến tới thời gian CI và số lượng finding.

Các rule bắt buộc nên có lý do rõ ràng và chủ sở hữu chính sách. Không nên đưa một quy tắc gây nhiều nhiễu vào baseline chỉ vì công cụ cung cấp sẵn; cần thử nghiệm trên codebase đại diện trước khi áp dụng rộng.

## 6. Tùy chỉnh theo dự án mà vẫn giữ chuẩn chung

Mỗi dự án có đặc điểm riêng: ngôn ngữ, framework, mức độ nhạy cảm dữ liệu, mô hình triển khai, yêu cầu hiệu năng và giai đoạn phát triển. Tùy chỉnh cần phản ánh những khác biệt có ý nghĩa đó.

Các trường hợp tùy chỉnh hợp lý có thể gồm:

- Dự án xử lý dữ liệu nhạy cảm bổ sung rule về logging, mã hóa và validation.
- Dự án API bổ sung kiểm tra timeout, xử lý lỗi và hợp đồng đầu vào.
- Dự án có mã sinh tự động xác định phạm vi loại trừ cụ thể.
- Module legacy cần baseline riêng để không chặn toàn bộ thay đổi bởi finding cũ, nhưng vẫn bắt buộc tuân thủ đối với mã mới.
- Dự án dùng framework đặc thù cần rule plugin hoặc tham số phù hợp.

Khi tùy chỉnh, nên áp dụng các nguyên tắc:

1. Giữ nguyên các rule bắt buộc của tổ chức, trừ khi có quy trình phê duyệt ngoại lệ.
2. Bổ sung rule theo nhu cầu đã được xác định bằng rủi ro hoặc vấn đề thực tế.
3. Giới hạn override ở đúng dự án hoặc nhóm có nhu cầu.
4. Ghi lý do, người phê duyệt và ngày xem xét lại cho mọi ngoại lệ.
5. Tránh tạo profile riêng chỉ để né một finding cụ thể.
6. Định kỳ so sánh profile con với baseline để phát hiện lệch cấu hình.

### Ví dụ: dự án legacy

Một dịch vụ cũ có nhiều finding về code smell và complexity từ trước. Nếu bật toàn bộ rule mới với quality gate chặn mọi finding, các PR nhỏ cũng có thể thất bại vì nợ kỹ thuật cũ.

Nhóm có thể:

- Giữ profile nền với các rule quan trọng về correctness và security.
- Thiết lập baseline cho finding hiện có theo khả năng nền tảng.
- Yêu cầu mã mới không tạo thêm finding thuộc nhóm bắt buộc.
- Lập kế hoạch xử lý dần các smell cũ theo mức độ ảnh hưởng và tần suất thay đổi.
- Xem lại baseline sau mỗi giai đoạn cải tiến để không biến ngoại lệ tạm thời thành vĩnh viễn.

Baseline không có nghĩa là bỏ qua rủi ro đã biết. Các lỗ hổng nghiêm trọng hoặc vấn đề có tác động lớn vẫn cần xử lý theo chính sách bảo mật và quản trị rủi ro.

## 7. Quản trị thay đổi rule và profile

Một thay đổi profile có thể ảnh hưởng tới nhiều dự án, làm tăng hoặc giảm số finding và thay đổi kết quả quality gate. Vì vậy, cần có quy trình quản trị thay đổi rõ ràng.

Một quy trình tham khảo:

```mermaid
flowchart TD
    A[Đề xuất thay đổi rule/profile] --> B[Phân tích lý do và phạm vi ảnh hưởng]
    B --> C[Thử trên dự án đại diện]
    C --> D{Kết quả phù hợp?}
    D -- Không --> E[Điều chỉnh rule hoặc tham số]
    E --> C
    D -- Có --> F[Review và phê duyệt]
    F --> G[Phát hành phiên bản profile]
    G --> H[Triển khai theo nhóm/dự án]
    H --> I[Theo dõi finding, CI và phản hồi]
    I --> J[Rà soát và cập nhật tiếp]
```

Các bước nên bao gồm:

1. **Đề xuất:** mô tả rule cần thêm, bỏ hoặc thay đổi, cùng vấn đề thực tế mà thay đổi giải quyết.
2. **Đánh giá:** xác định ngôn ngữ, dự án và nhóm chịu ảnh hưởng; ước lượng thay đổi về số finding, thời gian phân tích và chất lượng gate.
3. **Thử nghiệm:** áp dụng trên một số repository đại diện, gồm cả dự án mới và legacy nếu có.
4. **Review:** nhờ chủ sở hữu mã và nhóm liên quan xác minh false positive, tham số và tính khả thi.
5. **Phê duyệt:** người có thẩm quyền xác nhận thay đổi và thời điểm triển khai.
6. **Phát hành:** ghi phiên bản, lịch sử thay đổi, profile cha và các tùy chỉnh liên quan.
7. **Triển khai:** áp dụng theo đợt hoặc theo nhóm, theo dõi lỗi CI và phản hồi.
8. **Rà soát:** đánh giá lại hiệu quả sau khi triển khai, điều chỉnh nếu rule gây nhiễu hoặc bỏ sót vấn đề.

Không nên cập nhật đột ngột profile dùng chung mà không thông báo cho các nhóm đang sử dụng. Nếu thay đổi có thể làm nhiều PR thất bại, cần công bố trước tác động và hướng xử lý.

## 8. Quản lý phiên bản và khả năng truy vết

Để giải thích vì sao kết quả phân tích khác nhau giữa hai lần chạy, cần biết profile nào đã được áp dụng tại thời điểm đó.

Nên lưu hoặc truy xuất được các thông tin:

| Thông tin | Mục đích |
|---|---|
| Profile ID và tên | Nhận diện cấu hình được dùng |
| Phiên bản hoặc lịch sử thay đổi | Biết rule nào thay đổi theo thời gian |
| Profile cha | Truy vết nguồn kế thừa |
| Rule ID và trạng thái | Xác định rule được bật, tắt hoặc tùy chỉnh |
| Tham số và mức độ | Tái hiện điều kiện phát hiện |
| Dự án/nhóm được gán | Xác định phạm vi áp dụng |
| Analyzer và plugin version | Phân biệt thay đổi rule với thay đổi engine |
| Thời điểm hiệu lực | Giải thích kết quả theo thời gian |

Nếu nền tảng không lưu phiên bản profile theo cách cần thiết, nhóm có thể xuất cấu hình định kỳ hoặc lưu cấu hình dưới dạng mã trong kho kiểm soát phiên bản. Cần đảm bảo bản xuất có thể được tái áp dụng và không chứa token hay thông tin bí mật.

### Ví dụ cấu hình khai báo

Ví dụ dưới đây mô tả quan hệ profile bằng YAML giả định:

```yaml
profile:
  id: data-services-typescript
  language: typescript
  extends: organization-typescript-baseline
  additions:
    - rule: no-sensitive-data-in-logs
      enabled: true
    - rule: require-request-timeout
      enabled: true
  overrides:
    - rule: method-complexity-limit
      parameter:
        threshold: 10
  exceptions: []
```

Đây là ví dụ khái niệm, không phải định dạng cấu hình chung của một sản phẩm cụ thể. Trường `extends`, `additions`, `overrides` và cách biểu diễn ngoại lệ phải được thay bằng cơ chế thực tế của nền tảng. Nếu hệ thống không hỗ trợ override hoặc profile cha, cần thực hiện tương đương qua API, file cấu hình hoặc quy trình đồng bộ riêng.

## 9. Gán profile và bảo đảm dự án dùng đúng cấu hình

Có profile tốt nhưng gán sai dự án vẫn tạo ra kết quả không nhất quán. Cần xác định cách gán profile theo ngôn ngữ, project key, repository hoặc nhóm sở hữu.

Một số nguyên tắc:

- Xác định profile mặc định cho mỗi ngôn ngữ được hỗ trợ.
- Gán profile đặc thù theo nhóm hoặc dự án khi có lý do rõ ràng.
- Kiểm tra dự án mới có nhận đúng profile ngay khi được tạo.
- Khi dự án chuyển ngôn ngữ hoặc framework, rà soát profile đang áp dụng.
- Theo dõi dự án không có profile, profile đã lỗi thời hoặc không còn tương thích với analyzer.
- Hạn chế quyền thay đổi profile dùng chung; chỉ người được phân công mới có thể sửa baseline.

Trong pipeline CI, kết quả phân tích nên ghi nhận profile hoặc phiên bản cấu hình đang sử dụng. Điều này giúp reviewer hiểu vì sao một rule xuất hiện ở PR này nhưng không xuất hiện ở PR khác.

## 10. Tác động tới quality gate và chỉ số chất lượng

Quality profile quyết định rule nào được kích hoạt. **Quality gate** quyết định kết quả phân tích phải đáp ứng điều kiện nào để được xem là đạt. Hai cấu hình có liên hệ nhưng không thay thế nhau.

Khi thay đổi profile, số lượng finding có thể tăng hoặc giảm. Điều này cũng có thể làm thay đổi các chỉ số như:

- Số bug, vulnerability, security hotspot hoặc code smell được nhận diện.
- Số finding mới trên mã mới.
- Duplication hoặc complexity nếu rule hoặc analyzer liên quan thay đổi.
- Trạng thái quality gate nếu điều kiện gate dựa trên loại finding hoặc mức độ.
- Thời gian phân tích và dung lượng báo cáo.

Coverage thường được thu thập từ công cụ kiểm thử và báo cáo coverage riêng; thay đổi profile không tự động làm coverage tăng hoặc giảm. Tuy nhiên, gate có thể kết hợp điều kiện coverage với các finding từ profile. Khi đọc kết quả, cần xác định chỉ số nào do analyzer đo, chỉ số nào do test tool tạo và điều kiện nào do gate đánh giá.

Khi một thay đổi rule làm số finding tăng, không nên lập tức kết luận mã vừa giảm chất lượng. Có thể analyzer mới phát hiện được vấn đề tồn tại từ trước. Cần phân biệt finding mới do mã thay đổi với finding mới do profile, phiên bản analyzer hoặc phạm vi quét thay đổi.

## 11. Theo dõi mức độ đồng nhất và chất lượng cấu hình

Nhóm quản trị có thể theo dõi:

- Tỷ lệ dự án đang dùng profile nền được phê duyệt.
- Số profile riêng và số profile trùng lặp gần như hoàn toàn.
- Số override hoặc ngoại lệ theo dự án, cùng lý do và thời hạn.
- Số rule bị tắt trong profile con nhưng được yêu cầu bởi chính sách nền.
- Thời gian từ khi phát hành profile mới tới khi các dự án áp dụng.
- Tỷ lệ false positive và phản hồi của nhóm đối với từng rule.
- Tác động của thay đổi profile tới thời gian CI và quality gate.
- Các dự án không còn tương thích với phiên bản analyzer hoặc rule set.

Các số liệu này giúp phát hiện cấu hình đang bị phân mảnh hoặc baseline quá khó áp dụng. Không nên tối ưu chỉ bằng cách giảm số profile hoặc số finding; cần giữ khả năng đáp ứng rủi ro và nhu cầu kỹ thuật của từng dự án.

## 12. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Sao chép profile rồi không đồng bộ | Các dự án dần lệch tiêu chuẩn | Dùng kế thừa nếu có, hoặc quản lý nguồn gốc và lịch đồng bộ |
| Cho mọi dự án dùng cùng một cấu hình bất kể ngữ cảnh | Rule không phù hợp hoặc thiếu kiểm tra đặc thù | Giữ baseline chung và cho phép phần mở rộng có kiểm soát |
| Cho phép mọi nhóm tắt rule nền | Mất các kiểm soát quan trọng | Phân loại rule bắt buộc/tùy chọn và quản lý quyền override |
| Tạo profile riêng cho từng PR | Cấu hình phân mảnh, khó truy vết | Dùng profile ổn định theo nhóm hoặc dự án |
| Thay đổi profile mà không thử nghiệm | CI có thể thất bại hàng loạt hoặc phát sinh nhiễu | Thử trên dự án đại diện và triển khai theo đợt |
| Không lưu phiên bản profile | Khó giải thích khác biệt giữa các lần phân tích | Lưu lịch sử, metadata và cấu hình có thể tái tạo |
| Coi quality profile là quality gate | Nhầm lẫn giữa chọn rule và điều kiện đạt | Quản lý profile và gate như hai lớp cấu hình riêng |

## 13. Checklist thiết kế kế thừa và tái sử dụng profile

- [ ] Có danh mục rule và chủ sở hữu cho từng nhóm quy tắc quan trọng.
- [ ] Profile nền được xây dựng theo ngôn ngữ và tiêu chuẩn chung của tổ chức.
- [ ] Đã xác minh nền tảng hỗ trợ kế thừa, override, clone hay cấu hình dưới dạng mã ở mức nào.
- [ ] Profile con chỉ bổ sung hoặc tùy chỉnh khi có lý do kỹ thuật cụ thể.
- [ ] Rule bắt buộc không bị vô hiệu hóa ngoài quy trình phê duyệt.
- [ ] Ngoại lệ có phạm vi, lý do, owner và thời hạn xem xét lại.
- [ ] Thay đổi profile được thử nghiệm trên dự án đại diện trước khi triển khai rộng.
- [ ] Có lịch sử phiên bản, profile cha, rule, tham số và dự án được gán.
- [ ] Dự án mới được gán đúng profile theo ngôn ngữ và nhóm sở hữu.
- [ ] CI ghi nhận profile/analyzer version để kết quả có thể giải thích và tái hiện.
- [ ] Tác động tới finding, quality gate và thời gian CI được theo dõi sau thay đổi.
- [ ] Profile cũ, trùng lặp hoặc không còn sử dụng được rà soát định kỳ.

## Kết luận

Rule mô tả điều cần kiểm tra; quality profile chọn và cấu hình các rule được áp dụng. Kế thừa tạo ra quan hệ giữa tiêu chuẩn nền và phần mở rộng của nhóm hoặc dự án; tùy chỉnh đáp ứng ngữ cảnh riêng; tái sử dụng giúp tránh sao chép và lệch cấu hình. Để cách tổ chức này bền vững, nhóm cần quản trị rule bắt buộc, giới hạn override, lưu phiên bản, thử nghiệm thay đổi và theo dõi tác động tới finding cùng quality gate. Khi profile được gán đúng và kết quả CI ghi nhận cấu hình đã dùng, các dự án có thể duy trì tiêu chuẩn chung mà vẫn cải tiến theo rủi ro và bằng chứng thực tế.
