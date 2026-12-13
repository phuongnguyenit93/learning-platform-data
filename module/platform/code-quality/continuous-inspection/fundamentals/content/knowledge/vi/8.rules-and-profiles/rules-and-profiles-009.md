# Quản lý thay đổi hồ sơ để kết quả có thể giải thích

Kết quả phân tích chất lượng mã có thể thay đổi dù mã nguồn không đổi. Một nguyên nhân phổ biến là nhóm bật/tắt rule, thay đổi tham số, đổi mức độ ưu tiên hoặc cập nhật quality profile. Nếu những thay đổi này không được quản lý và ghi nhận, nhóm khó giải thích vì sao số issue, coverage của mã mới hoặc trạng thái quality gate thay đổi giữa hai lần chạy.

Trong module **Continuous Inspection Fundamentals**, rule xác định loại vấn đề cần phát hiện, quality profile quy định tập rule áp dụng cho một ngôn ngữ hoặc phạm vi mã, còn quality gate đánh giá kết quả theo các điều kiện chất lượng đã thống nhất. Quản lý thay đổi profile có kiểm soát giúp kết quả phân tích nhất quán, có thể truy vết và tái lập trong commit, pull request (PR) và CI.

## 1. Phân biệt rule, quality profile và quality gate

Ba khái niệm có liên quan nhưng giữ những vai trò khác nhau:

- **Rule (quy tắc):** mô tả một mẫu mã, điều kiện hoặc hành vi cần phát hiện. Rule có thể kiểm tra lỗi tiềm ẩn, lỗ hổng bảo mật, code smell hoặc quy ước của nhóm. Rule thường có định danh, mô tả, ngôn ngữ áp dụng, tham số và thông tin mức độ.
- **Quality profile (hồ sơ chất lượng):** tập hợp các rule được kích hoạt và cấu hình cho một ngôn ngữ hoặc phạm vi phân tích. Profile xác định analyzer cần kiểm tra những loại vấn đề nào và cách áp dụng các rule đó.
- **Quality gate (cổng chất lượng):** tập điều kiện đánh giá kết quả sau phân tích, ví dụ giới hạn issue mới, yêu cầu coverage trên mã mới hoặc điều kiện về duplication. Gate quyết định kết quả đạt hay không theo chính sách.

Ví dụ: rule phát hiện một API nguy hiểm có thể được bật trong profile bảo mật của Java. Sau khi scanner chạy và gửi kết quả, quality gate có thể yêu cầu không có vulnerability mới ở mức nghiêm trọng. Rule tìm vấn đề, profile quyết định rule đó có được áp dụng, còn gate đánh giá kết quả có đáp ứng điều kiện hay không.

Không nên dùng thay đổi quality profile để thay thế việc sửa quality gate. Tắt một rule có thể làm số issue giảm, nhưng không có nghĩa rủi ro đã được giải quyết. Tương tự, một profile nghiêm ngặt không tự bảo đảm merge bị chặn nếu CI không chờ và kiểm tra trạng thái gate.

## 2. Vì sao cần quản lý thay đổi profile?

Profile ảnh hưởng trực tiếp đến tập phát hiện mà scanner tạo ra. Một thay đổi nhỏ có thể làm số lượng và phân loại issue thay đổi đáng kể.

Ví dụ, một nhóm bật thêm rule kiểm tra xử lý ngoại lệ. Lần phân tích tiếp theo có thể xuất hiện nhiều code smell hơn dù commit không chứa thay đổi source. Nếu dashboard chỉ hiển thị số issue mà không ghi nhận profile đã thay đổi, người xem có thể kết luận nhầm rằng chất lượng mã vừa suy giảm.

Quản lý profile có kiểm soát giúp:

- Giải thích thay đổi kết quả giữa các lần phân tích.
- Giữ cách kiểm tra thống nhất giữa máy phát triển, CI và các nhánh.
- Tránh bật/tắt rule tùy tiện để làm quality gate đạt.
- Đánh giá tác động trước khi áp dụng rule mới trên toàn repository.
- Biết ai thay đổi profile, thay đổi khi nào, vì sao và ảnh hưởng đến phạm vi nào.
- Khôi phục cấu hình trước nếu thay đổi gây nhiễu hoặc không tương thích.
- Duy trì khả năng tái lập kết quả khi điều tra issue hoặc sự cố.

## 3. Những thành phần có thể thay đổi trong profile

Một lần cập nhật profile có thể bao gồm nhiều loại thay đổi. Nên ghi riêng từng loại vì tác động và rủi ro của chúng không giống nhau.

| Loại thay đổi | Ví dụ | Tác động có thể có |
|---|---|---|
| Kích hoạt rule | Bật rule phát hiện điều kiện luôn đúng | Xuất hiện thêm issue trong phạm vi rule |
| Vô hiệu hóa rule | Tắt rule không phù hợp với framework | Một số issue không còn được báo trong lần quét sau |
| Thay đổi tham số | Điều chỉnh ngưỡng độ dài hoặc pattern bị cấm | Thay đổi tập mã được rule nhận diện |
| Thay đổi mức độ | Nâng mức cảnh báo từ Minor lên Major | Thay đổi phân loại, ưu tiên và có thể ảnh hưởng gate |
| Thay rule bằng rule mới | Chuyển sang rule thay thế sau nâng cấp analyzer | Issue identity và kết quả lịch sử có thể thay đổi |
| Thay mô tả/metadata | Cập nhật hướng dẫn sửa hoặc nhãn | Cải thiện khả năng hiểu; có thể không đổi logic phát hiện |
| Thay ngôn ngữ/phạm vi áp dụng | Gán profile khác cho module | Thay đổi tập source được kiểm tra |

Một số sản phẩm phân biệt trạng thái active, inactive, deprecated, template hoặc inherited profile. Ý nghĩa và cách kế thừa phụ thuộc công cụ. Trước khi chỉnh sửa, cần hiểu profile đang được project sử dụng và profile nào chỉ là mẫu để tạo profile khác.

## 4. Xác định profile đang áp dụng

Trước khi thay đổi, cần biết project, ngôn ngữ, branch và scanner đang dùng profile nào. Một repository đa ngôn ngữ có thể dùng nhiều profile khác nhau.

Các thông tin nên xác minh:

1. Project key và phạm vi source được phân tích.
2. Ngôn ngữ mà analyzer nhận diện cho từng nhóm tệp.
3. Quality profile đang được gán cho từng ngôn ngữ hoặc project.
4. Danh sách rule active, inactive và tham số tương ứng.
5. Phiên bản scanner/analyzer và plugin liên quan.
6. Thời điểm profile được cập nhật gần nhất và người sở hữu.
7. Quality gate nào đang áp dụng cho project/branch/PR.

Không nên giả định tất cả project dùng cùng profile chỉ vì chúng nằm trong một tổ chức hoặc một monorepo. Một project có thể dùng profile mặc định, profile riêng hoặc profile được gán theo ngôn ngữ. Hãy xác nhận bằng giao diện, API hoặc cấu hình chính thức của sản phẩm.

### 4.1. Lập bản đồ profile theo ngôn ngữ và project

Ví dụ một sản phẩm có backend Java và frontend TypeScript:

| Project/module | Ngôn ngữ | Profile dự kiến | Chủ sở hữu |
|---|---|---|---|
| `order-api` | Java | `Java-Service-Profile` | Nhóm Backend |
| `customer-portal` | TypeScript | `Web-Application-Profile` | Nhóm Frontend |
| `shared-contracts` | Java/TypeScript hoặc schema | Profile phù hợp từng analyzer | Nhóm Platform |

Đây là bảng minh họa. Tên profile, cơ chế gán và số profile thực tế phụ thuộc công cụ. Mục tiêu là biết mỗi phần mã đang chịu quy tắc nào và ai chịu trách nhiệm review thay đổi.

### 4.2. Kiểm tra profile kế thừa hoặc dùng chung

Một số hệ thống hỗ trợ profile kế thừa từ profile cha, profile template hoặc profile tổ chức. Khi thay đổi profile dùng chung, nhiều project có thể bị ảnh hưởng cùng lúc. Cần xác định phạm vi lan truyền trước khi cập nhật.

Nếu một profile được chia sẻ, nên thử thay đổi trên bản sao hoặc project thử nghiệm trước. Khi đã xác nhận tác động, mới đưa thay đổi vào profile dùng chung theo quy trình phê duyệt.

## 5. Quy trình đề xuất thay đổi profile

Mọi thay đổi profile nên bắt đầu bằng một vấn đề cụ thể và có bằng chứng. Không nên bật rule chỉ vì thấy tên rule có vẻ hữu ích, cũng không nên tắt rule chỉ vì nó tạo nhiều cảnh báo.

### 5.1. Xác định mục tiêu và lý do

Ghi rõ điều gì cần cải thiện. Ví dụ:

- Ngăn lỗi null pointer ở một nhóm API thường xuyên gặp sự cố.
- Phát hiện cách xử lý dữ liệu đầu vào không an toàn.
- Áp dụng quy ước về resource cleanup trong mã mới.
- Giảm cảnh báo không phù hợp với framework mà dự án đang dùng.
- Thay rule đã deprecated bằng rule được analyzer mới hỗ trợ.

Mục tiêu nên mô tả rủi ro hoặc hành vi cần kiểm soát, không chỉ nói “tăng số rule” hay “làm sạch dashboard”.

### 5.2. Đọc và đánh giá rule

Trước khi kích hoạt rule, cần xem:

- Rule ID và ngôn ngữ hỗ trợ.
- Loại vấn đề và mức độ nghiêm trọng mặc định.
- Mô tả điều kiện phát hiện và ví dụ mã vi phạm.
- Hướng dẫn sửa và trường hợp ngoại lệ.
- Tham số có thể cấu hình.
- Yêu cầu phiên bản analyzer hoặc plugin.
- Tác động hiệu năng khi phân tích nếu được công bố.

Đặc biệt, cần phân biệt bug, vulnerability, code smell và security hotspot. Một hotspot có thể yêu cầu review thủ công, không mặc nhiên là lỗ hổng đã được xác nhận. Hiểu sai loại rule sẽ dẫn đến quyết định bật/tắt và ưu tiên không phù hợp.

### 5.3. Ước lượng phạm vi ảnh hưởng

Xác định rule sẽ áp dụng cho project, ngôn ngữ, module và loại mã nào. Ước lượng số lượng issue có thể xuất hiện dựa trên một lần quét thử hoặc dữ liệu lịch sử. Nếu có thể, chạy thử trên branch hoặc project đại diện để tránh gây thay đổi đột ngột trên toàn tổ chức.

Nên kiểm tra cả mã cũ và mã mới. Một rule mới có thể phát hiện nhiều issue tồn tại từ lâu. Nhóm cần quyết định cách quản lý backlog và cách áp dụng gate cho mã mới để việc triển khai không làm gián đoạn toàn bộ quy trình.

### 5.4. Review và phê duyệt

Thay đổi profile cần có người đề xuất, người review và người sở hữu cấu hình. Với rule liên quan bảo mật hoặc rủi ro cao, nên có người phụ trách bảo mật tham gia đánh giá. Với rule ảnh hưởng nhiều project, cần đại diện các nhóm sử dụng profile xác nhận.

Một yêu cầu thay đổi nên chứa mục tiêu, rule ID, trạng thái trước/sau, phạm vi áp dụng, kết quả thử nghiệm, rủi ro và kế hoạch triển khai/rollback.

## 6. Quản lý phiên bản và lịch sử profile

Để giải thích kết quả theo thời gian, nhóm cần biết chính xác cấu hình nào đã được dùng trong từng lần phân tích. Cách lưu lịch sử phụ thuộc sản phẩm, nhưng nguyên tắc chung là mỗi thay đổi cần có dấu vết và định danh.

### 6.1. Ghi nhận thay đổi

Một bản ghi thay đổi profile nên có:

| Trường | Nội dung cần lưu |
|---|---|
| Change ID | Mã yêu cầu hoặc commit cấu hình |
| Profile | Tên và định danh profile |
| Rule | Rule ID hoặc danh sách rule bị tác động |
| Before/after | Trạng thái, tham số, mức độ trước và sau |
| Reason | Lý do và mục tiêu thay đổi |
| Scope | Project, ngôn ngữ, module hoặc branch áp dụng |
| Evidence | Kết quả thử nghiệm, issue mẫu và dữ liệu liên quan |
| Approver | Người review/phê duyệt |
| Effective time | Thời điểm thay đổi có hiệu lực |
| Rollback | Cách khôi phục cấu hình trước |

Không chỉ ghi “profile updated”. Bản ghi phải đủ cụ thể để người khác hiểu rule nào thay đổi và vì sao.

### 6.2. Lưu cấu hình trong version control khi có thể

Nếu công cụ hỗ trợ export/import profile hoặc quản lý cấu hình bằng file, nên lưu bản xuất cùng repository cấu hình hoặc kho quản trị có version control. Việc này cho phép review diff, liên kết thay đổi với ticket/PR và phục hồi cấu hình trước.

Ví dụ một bản ghi cấu hình minh họa:

```yaml
profile:
  name: Java-Service-Profile
  language: java
  revision: 12
  changes:
    - rule: java:NullCheckRequired
      state: active
      reason: Prevent unsafe dereference in service code
    - rule: java:LegacyApiUsage
      state: inactive
      reason: Not applicable to the current framework baseline
```

Đây là cấu trúc mô tả để minh họa ý tưởng, không phải định dạng import chung cho mọi analyzer. Hãy dùng schema chính thức của công cụ nếu xuất/nhập profile bằng file.

Nếu profile chỉ được quản lý qua server, cần tận dụng lịch sử thay đổi hoặc API audit của sản phẩm. Có thể lưu bản export định kỳ để đối chiếu, nhưng phải bảo đảm export chứa đủ rule, tham số và metadata cần thiết.

### 6.3. Không giả định version number là cơ chế có sẵn

Một số nền tảng cung cấp revision hoặc lịch sử profile; nền tảng khác chỉ lưu sự kiện thay đổi. Nếu không có version number chính thức, nhóm có thể dùng commit cấu hình, Change ID hoặc checksum của bản export làm định danh nội bộ. Cần mô tả rõ cơ chế đó và tránh gọi nó là version của sản phẩm nếu không phải.

### 6.4. Ghi profile revision vào metadata phân tích

Mỗi lần phân tích nên có khả năng truy vết profile hoặc ít nhất trạng thái cấu hình được dùng. Nếu công cụ không tự lưu profile revision trong kết quả, CI hoặc quy trình vận hành có thể ghi nhận Change ID, thời điểm export hoặc checksum theo cơ chế phù hợp.

Khi so sánh hai lần chạy, hãy đối chiếu source commit và profile revision. Chỉ so sánh số issue mà không biết rule set đã thay đổi có thể dẫn đến kết luận sai.

## 7. Triển khai thay đổi theo từng giai đoạn

Thay đổi profile diện rộng nên được triển khai theo giai đoạn để quan sát tác động và giảm gián đoạn.

```mermaid
flowchart TD
    A[Xác định mục tiêu và rule] --> B[Đánh giá rule và phạm vi]
    B --> C[Tạo bản sao hoặc profile thử nghiệm]
    C --> D[Chạy phân tích trên project đại diện]
    D --> E[Review issue mới và tác động gate]
    E --> F{Kết quả chấp nhận được?}
    F -->|Chưa| G[Điều chỉnh tham số/phạm vi hoặc dừng]
    G --> C
    F -->|Có| H[Phê duyệt và ghi change record]
    H --> I[Triển khai theo nhóm project]
    I --> J[Theo dõi CI và phản hồi]
    J --> K{Ổn định?}
    K -->|Không| L[Rollback hoặc điều chỉnh]
    K -->|Có| M[Chuẩn hóa profile và tài liệu]
```

### 7.1. Thử nghiệm trên phạm vi nhỏ

Chọn một project hoặc nhóm module đại diện cho ngôn ngữ và framework. Chạy phân tích trước/sau khi đổi profile, so sánh số issue theo loại và mức độ, đồng thời xem các issue mẫu. Một rule có thể tạo nhiều cảnh báo hợp lệ nhưng không phù hợp với mã test hoặc generated code; cần kiểm tra scope trước khi áp dụng rộng.

### 7.2. Đánh giá tác động đến mã cũ và mã mới

Rule mới có thể phát hiện backlog trên toàn bộ codebase. Nếu ngay lập tức đưa tất cả issue cũ vào điều kiện merge, nhóm có thể không thể tích hợp PR dù thay đổi mới không tạo ra vấn đề.

Một cách triển khai là ghi nhận backlog cũ, áp dụng yêu cầu nghiêm ngặt cho mã mới và tạo kế hoạch xử lý dần mã hiện hữu. Cách này cần baseline new code chính xác và quy tắc branch nhất quán. Nếu profile thay đổi, cần ghi lại thời điểm để phân biệt issue mới do source với issue mới do rule vừa được kích hoạt.

### 7.3. Theo dõi sau triển khai

Sau khi profile mới có hiệu lực, theo dõi:

- Số issue mới theo rule và severity.
- Tỷ lệ false positive hoặc cảnh báo không phù hợp.
- Thời gian scanner và CI.
- Tác động đến quality gate và thời gian review PR.
- Phản hồi từ nhóm phát triển và nhóm sở hữu profile.
- Các thay đổi bất thường của coverage, duplication, complexity hoặc issue count.

Nếu phát hiện tác động ngoài dự kiến, hãy xác định đó là lỗi rule, cấu hình phạm vi, analyzer version hay hành vi mã thực tế trước khi rollback.

## 8. Ảnh hưởng của thay đổi profile đến kết quả phân tích

Khi so sánh hai lần phân tích, kết quả có thể thay đổi do source hoặc do phương pháp đo. Profile là một biến số quan trọng.

| Thay đổi | Kết quả có thể thay đổi | Cần kiểm tra |
|---|---|---|
| Bật rule mới | Tăng issue | Issue nào mới do rule, có hợp lệ không? |
| Tắt rule | Giảm issue | Rủi ro có được kiểm soát bằng rule khác hoặc quy trình khác không? |
| Đổi severity | Phân loại và thứ tự ưu tiên thay đổi | Gate có điều kiện theo severity bị ảnh hưởng không? |
| Đổi tham số | Vị trí được phát hiện thay đổi | Ngưỡng mới có phù hợp với ngữ cảnh mã không? |
| Nâng analyzer/plugin | Logic phát hiện hoặc fingerprint có thể thay đổi | Phiên bản và thay đổi tương thích là gì? |
| Đổi profile theo ngôn ngữ | Tập rule và số issue thay đổi | Source nào được gán profile mới? |
| Đổi exclusions | Số file và issue trong phạm vi thay đổi | Tệp nào được thêm/bớt và lý do? |

### 8.1. Phân biệt source change và configuration change

Khi issue count tăng, hãy đối chiếu ít nhất hai nhóm dữ liệu:

1. **Source metadata:** commit SHA, branch, changed files và new code baseline.
2. **Analysis configuration:** scanner/analyzer version, plugin, profile, rule activation, parameters, exclusions và project scope.

Nếu source commit không đổi nhưng issue tăng sau khi profile thay đổi, cần xem rule mới hoặc tham số mới trước khi quy kết cho chất lượng mã. Nếu profile không đổi nhưng source thay đổi, xem diff và vị trí issue mới.

### 8.2. So sánh công bằng theo thời gian

Để phân tích xu hướng, có thể giữ một bộ profile ổn định trong một khoảng thời gian hoặc đánh dấu các mốc thay đổi trên dashboard. Khi thay đổi lớn, nên tạo baseline mới hoặc chạy lại phân tích lịch sử nếu hệ thống hỗ trợ và dữ liệu còn đủ.

Không nên nối hai chuỗi số liệu như thể cùng phương pháp nếu rule set hoặc phạm vi khác nhau. Nếu không thể tính lại dữ liệu cũ, hãy đánh dấu rõ mốc thay đổi và diễn giải xu hướng trước/sau một cách thận trọng.

## 9. Quản lý rule bị vô hiệu hóa, deprecated hoặc không phù hợp

Tắt rule là một thay đổi có ảnh hưởng đến bằng chứng chất lượng, nên cần lý do rõ ràng.

### 9.1. Khi nào có thể cân nhắc tắt rule?

- Rule không áp dụng cho ngôn ngữ, framework hoặc kiến trúc dự án.
- Rule bị thay thế bởi rule mới hoặc analyzer mới.
- Rule tạo cảnh báo sai có thể chứng minh và chưa có cách cấu hình phù hợp.
- Một quy tắc xung đột với tiêu chuẩn đã được tổ chức phê duyệt, có tài liệu giải thích.

Ngay cả trong các trường hợp này, cần xem xét giải pháp hẹp hơn như điều chỉnh tham số, giới hạn phạm vi hoặc đánh dấu ngoại lệ cho vị trí cụ thể nếu công cụ hỗ trợ. Tắt rule trên toàn project có thể làm mất khả năng phát hiện các vấn đề hợp lệ ở nơi khác.

### 9.2. Quản lý deprecated rule

Khi rule bị deprecated, hãy xác định rule thay thế, khác biệt trong logic phát hiện và tác động đến issue identity. Nên thử nghiệm rule mới trước khi bỏ rule cũ để tránh khoảng trống kiểm tra. Nếu có thể, chạy song song trên project thử nghiệm và so sánh kết quả.

### 9.3. Ngoại lệ theo vị trí

Nếu chỉ một đoạn mã có lý do hợp lệ để không áp dụng rule, ngoại lệ theo vị trí hoặc suppression có phạm vi hẹp thường dễ kiểm soát hơn việc tắt rule toàn profile. Ngoại lệ cần có lý do, chủ sở hữu và thời điểm review lại nếu phù hợp. Không dùng suppression để che cảnh báo chưa được điều tra.

## 10. Liên hệ profile với CI, PR và quality gate

Để CI tạo kết quả nhất quán, pipeline cần biết profile nào được áp dụng và có thể truy vết cấu hình đó.

Một luồng tích hợp khái niệm:

```yaml
steps:
  - checkout_revision
  - setup_runtime_and_scanner
  - build_and_test
  - generate_coverage_report
  - load_approved_analysis_configuration
  - run_scanner
  - submit_analysis
  - wait_for_server_processing
  - evaluate_quality_gate
  - publish_pr_status
```

Đây là pseudocode mô tả thứ tự, không phải tệp cấu hình chạy trực tiếp trên một nền tảng CI cụ thể. Tùy sản phẩm, scanner có thể tải profile từ server hoặc dùng cấu hình được phân phối sẵn. Hãy dùng cơ chế chính thức và tránh duy trì hai bộ rule khác nhau mà không biết bộ nào là nguồn có thẩm quyền.

### 10.1. Không để máy phát triển và CI dùng profile khác nhau

Máy phát triển có thể dùng scanner hoặc cấu hình cục bộ cũ trong khi CI dùng profile mới. Khi đó, lập trình viên có thể không tái hiện được cảnh báo trên PR. Nên thống nhất nguồn cấu hình, phiên bản scanner và cách xác thực project. Nếu local mode có giới hạn, hãy ghi rõ kết quả local chỉ để tham khảo.

### 10.2. Chờ kết quả gate sau khi server xử lý

Việc scanner gửi dữ liệu thành công chưa đồng nghĩa quality gate đã được tính. CI cần chờ đúng tác vụ phân tích và lấy trạng thái gate gắn với commit hiện tại. Nếu gate fail sau khi profile vừa thay đổi, người review cần biết thay đổi profile nào đã tạo ra điều kiện mới.

### 10.3. Thay đổi profile không được làm mất kiểm soát PR

Khi profile được cập nhật, PR đang mở có thể được phân tích lại theo rule set mới. Nhóm cần xác định cách xử lý PR đang chạy dở, kết quả gate cũ và các check bắt buộc. CI nên tránh dùng kết quả gate từ task hoặc revision trước.

## 11. Ví dụ quản lý thay đổi profile

Giả sử nhóm backend muốn bật rule `RequireSafeResourceHandling` cho Java để giảm nguy cơ rò rỉ tài nguyên.

**Bước 1 – Đề xuất:** nhóm ghi nhận sự cố liên quan đến việc đóng resource và đề xuất bật rule trên profile Java của các service.

**Bước 2 – Đánh giá:** người sở hữu profile đọc mô tả rule, kiểm tra phiên bản analyzer, ví dụ vi phạm, tham số và các trường hợp framework tự quản lý resource.

**Bước 3 – Thử nghiệm:** tạo bản sao profile hoặc dùng project thử nghiệm. Chạy phân tích và phân loại issue theo module, severity, mã cũ/mã mới và false positive.

**Bước 4 – Quyết định backlog:** nhóm ghi nhận issue cũ thành backlog, áp dụng gate cho issue mới theo chính sách đã thống nhất và tạo kế hoạch xử lý phần mã hiện hữu.

**Bước 5 – Phê duyệt và triển khai:** reviewer xác nhận phạm vi, lý do, kết quả thử nghiệm và cách rollback. Profile được cập nhật vào thời điểm đã thông báo.

**Bước 6 – Theo dõi:** CI chạy trên các PR mới. Nhóm kiểm tra issue mới, thời gian phân tích, gate status và phản hồi của lập trình viên.

**Bước 7 – Ghi lịch sử:** change record lưu rule ID, profile, phạm vi, người phê duyệt, thời điểm và kết quả sau triển khai.

Nếu rule tạo quá nhiều cảnh báo không phù hợp, nhóm xem lại từng trường hợp và điều chỉnh tham số hoặc phạm vi. Chỉ rollback khi có bằng chứng thay đổi làm giảm độ chính xác hoặc gây tác động không chấp nhận được; không tắt rule chỉ vì gate bắt đầu phát hiện vấn đề tồn tại.

## 12. Rollback và xử lý sự cố cấu hình

Rollback là khôi phục cấu hình profile về trạng thái trước đó. Cần có bản export hoặc lịch sử đủ để biết chính xác trạng thái cần phục hồi.

Trước khi rollback, hãy xác định:

- Thay đổi nào gây ra vấn đề và thời điểm bắt đầu.
- Profile/project/ngôn ngữ bị ảnh hưởng.
- Issue hoặc gate nào thay đổi ngoài dự kiến.
- Có thể sửa hẹp bằng cách điều chỉnh tham số hay scope không.
- Kết quả phân tích nào cần chạy lại sau khi rollback.

Sau khi rollback, chạy lại phân tích trên một revision đã biết để xác nhận cấu hình trở về trạng thái mong đợi. Ghi lại sự cố, lý do rollback và bài học để tránh lặp lại. Không xóa lịch sử thay đổi hoặc sửa trực tiếp log nhằm làm cho kết quả trông như chưa từng có cập nhật.

## 13. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Issue tăng dù source không đổi | Rule mới được bật, tham số hoặc analyzer thay đổi | So sánh profile revision, rule list và scanner version |
| Issue giảm mạnh sau cập nhật | Rule bị tắt, exclusions mở rộng hoặc profile gán sai | Kiểm tra active rules, project mapping và file inventory |
| Local và CI báo khác nhau | Scanner/profile/version hoặc branch metadata không đồng nhất | Đối chiếu cấu hình và metadata của hai lần chạy |
| Một ngôn ngữ không có cảnh báo | Profile chưa được gán hoặc analyzer không nhận diện source | Kiểm tra language detection và profile assignment |
| Quality gate fail sau đổi profile | Rule mới tạo issue hoặc thay severity làm thay đổi điều kiện | Xem issue mới và điều kiện gate chưa đạt |
| PR dùng kết quả gate cũ | CI đọc nhầm task hoặc revision | Đối chiếu task ID và commit SHA |
| Profile dùng chung ảnh hưởng ngoài dự kiến | Không xác định phạm vi kế thừa/assignment | Kiểm tra project sử dụng profile và rollout log |
| Không thể khôi phục cấu hình trước | Không lưu export hoặc change history | Thiết lập backup/versioning và thử quy trình rollback |

Khi điều tra, hãy so sánh source commit, scanner version, plugin, profile, active rule, tham số, exclusions và gate conditions. Thay đổi một yếu tố mỗi lần khi có thể để xác định nguyên nhân.

## 14. Checklist trước khi thay đổi profile

- [ ] Đã xác định profile đang được áp dụng cho project và từng ngôn ngữ.
- [ ] Có mục tiêu cụ thể và bằng chứng cho thay đổi.
- [ ] Đã đọc rule ID, mô tả, severity, tham số và yêu cầu analyzer.
- [ ] Đã xác định phạm vi project/module và các nhóm chịu ảnh hưởng.
- [ ] Đã xem xét tác động đến mã cũ, mã mới và quality gate.
- [ ] Đã thử nghiệm trên project hoặc profile đại diện nếu thay đổi có phạm vi lớn.
- [ ] Có người sở hữu, reviewer và phê duyệt phù hợp.
- [ ] Đã lưu trạng thái trước/sau, lý do và kết quả thử nghiệm.
- [ ] Có lịch sử hoặc bản export để truy vết và rollback.
- [ ] CI và local dùng nguồn cấu hình, scanner version phù hợp.
- [ ] Có cách nhận biết profile revision hoặc change ID trong lần phân tích.
- [ ] Đã thông báo thời điểm hiệu lực và cách xử lý PR đang mở.
- [ ] Có kế hoạch theo dõi issue, gate, thời gian CI và phản hồi sau triển khai.
- [ ] Ngoại lệ hoặc suppression có lý do và phạm vi hẹp.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Rule | Quy tắc phát hiện một mẫu vấn đề hoặc hành vi trong mã |
| Quality profile | Tập rule được kích hoạt và cấu hình cho ngôn ngữ/phạm vi |
| Quality gate | Tập điều kiện đánh giá kết quả chất lượng |
| Rule activation | Trạng thái bật/tắt rule trong profile |
| Rule parameter | Tham số điều chỉnh cách rule phát hiện vấn đề |
| Profile assignment | Việc gán profile cho project hoặc ngôn ngữ |
| Profile revision | Định danh phiên bản/trạng thái profile theo cơ chế của công cụ hoặc tổ chức |
| Change record | Bản ghi mục tiêu, nội dung, phạm vi và phê duyệt thay đổi |
| Deprecated rule | Rule đã bị đánh dấu cũ hoặc được khuyến nghị thay thế |
| Suppression | Cơ chế bỏ qua cảnh báo trong phạm vi được quy định |
| Rollback | Khôi phục cấu hình về trạng thái trước |
| New code baseline | Mốc dùng để xác định phần mã mới được đánh giá |

Quản lý thay đổi quality profile là một phần của quản trị chất lượng mã. Khi rule, tham số, phạm vi và phiên bản được ghi nhận rõ, nhóm có thể giải thích vì sao kết quả thay đổi, tái lập phân tích và áp dụng quality gate công bằng cho PR. Mỗi thay đổi cần có mục tiêu, bằng chứng, người chịu trách nhiệm, thử nghiệm và cách khôi phục để profile tiếp tục phản ánh chính sách chất lượng đã thống nhất.
