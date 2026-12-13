# Gắn mọi bằng chứng với đúng phiên bản mã và cấu hình

Kết quả đánh giá chất lượng mã chỉ có ý nghĩa khi nhóm biết chính xác kết quả đó được tạo ra từ phiên bản mã nào và bằng cấu hình nào. Một báo cáo coverage, danh sách cảnh báo hay trạng thái quality gate đứng riêng lẻ không đủ để chứng minh chất lượng của một pull request (PR). Khi mã nguồn, bộ kiểm thử, rule, quality profile, phiên bản công cụ hoặc điều kiện CI thay đổi, kết quả phân tích cũng có thể thay đổi.

Vì vậy, mỗi lần kiểm tra cần tạo ra một bộ bằng chứng có thể truy ngược về đúng commit, lần chạy CI và cấu hình đã sử dụng. Việc gắn kết này giúp reviewer xác minh kết quả của PR, giúp nhóm so sánh chất lượng qua thời gian và giúp tái hiện một vấn đề khi cần điều tra hoặc khắc phục.

## 1. Vì sao phải gắn bằng chứng với phiên bản mã và cấu hình?

Hãy hình dung một PR được đánh giá là đạt quality gate vào buổi sáng. Buổi chiều, một thành viên cập nhật quality profile để bật thêm rule, hoặc CI chạy lại trên một commit mới sau khi PR được rebase. Kết quả mới có thể khác kết quả cũ dù nội dung thay đổi rất ít. Nếu báo cáo không ghi rõ phiên bản mã và cấu hình, nhóm khó trả lời kết quả nào thuộc về lần đánh giá nào.

Có hai nhóm yếu tố chính quyết định kết quả:

- **Đầu vào mã và kiểm thử:** commit được phân tích, nội dung PR, các file nguồn, cấu hình build, dependency, test và dữ liệu kiểm thử có liên quan.
- **Cấu hình phân tích:** phiên bản công cụ, analyzer hoặc plugin, rule được bật, quality profile, quality gate, tham số phân tích và cách xác định phạm vi mã mới.

Có thể mô tả kết quả phân tích như sau:

\[
\text{Kết quả} = f(\text{phiên bản mã},\ \text{đầu vào build/test},\ \text{cấu hình phân tích},\ \text{môi trường})
\]

Đây là mô hình khái niệm: cùng mã nguồn nhưng đổi cấu hình có thể tạo ra cảnh báo hoặc điểm số khác; cùng cấu hình nhưng đổi commit cũng có thể làm kết quả thay đổi. Do đó, không nên gắn một báo cáo chỉ với tên nhánh hoặc tên PR vì những tên này có thể tiếp tục trỏ đến phiên bản khác.

### Những tình huống dễ làm mất dấu bằng chứng

- PR được cập nhật hoặc rebase sau khi CI đã chạy, nhưng reviewer vẫn xem báo cáo cũ.
- Nhánh mặc định thay đổi, làm phạm vi so sánh hoặc baseline của mã mới thay đổi.
- Rule hoặc quality profile được cập nhật giữa hai lần phân tích.
- Phiên bản scanner, plugin ngôn ngữ hoặc runtime thay đổi mà báo cáo không ghi nhận.
- Pipeline chạy lại trên cùng commit nhưng dùng biến môi trường, dependency hoặc lệnh build khác.
- Báo cáo coverage được tạo từ một lần chạy test khác với lần phân tích mã được lưu.

Những tình huống này có thể khiến nhóm so sánh hai kết quả không tương đương hoặc đưa ra quyết định dựa trên bằng chứng đã lỗi thời.

## 2. Xác định danh tính của một lần đánh giá

Một lần đánh giá chất lượng nên có định danh đủ rõ để phân biệt với những lần chạy khác. Nhóm có thể sử dụng mã định danh của hệ thống CI kết hợp với thông tin commit và cấu hình.

| Thành phần | Thông tin cần ghi nhận | Vai trò |
|---|---|---|
| Repository | Tên hoặc định danh kho mã | Xác định nguồn chứa mã |
| Commit được phân tích | Commit SHA đầy đủ | Xác định chính xác nội dung mã tại thời điểm phân tích |
| PR và nhánh | Số PR, nhánh nguồn, nhánh đích | Đặt thay đổi vào đúng ngữ cảnh review |
| Commit cơ sở | Commit SHA của base hoặc baseline được dùng | Xác định phạm vi so sánh |
| CI run | Mã lần chạy, workflow hoặc pipeline | Liên kết báo cáo với lần thực thi cụ thể |
| Công cụ | Tên và phiên bản scanner, analyzer, plugin | Giải thích khác biệt do công cụ |
| Rule và profile | Định danh hoặc phiên bản bộ rule, quality profile | Xác định tiêu chí phát hiện vấn đề |
| Quality gate | Tên, phiên bản hoặc bản ghi điều kiện gate | Xác định tiêu chí đạt hoặc không đạt |
| Build và test | Lệnh chạy, kết quả, phiên bản runtime và dependency liên quan | Xác định đầu vào tạo ra bằng chứng kiểm thử |
| Môi trường | Image hoặc runner, hệ điều hành và tham số quan trọng | Hỗ trợ tái hiện các khác biệt do môi trường |
| Thời điểm | Thời gian bắt đầu và kết thúc | Đặt kết quả vào đúng dòng thời gian |

Commit SHA là điểm neo quan trọng vì nó định danh một trạng thái mã cụ thể. Tên nhánh như `feature/payment` có thể được cập nhật nhiều lần, nên chỉ lưu tên nhánh sẽ không đủ để xác định mã đã được kiểm tra. Với PR, nên lưu cả commit của nhánh nguồn được phân tích và commit cơ sở dùng để tính diff hoặc mã mới.

Không phải dự án nào cũng cần lưu mọi chi tiết môi trường. Hãy ghi nhận những yếu tố có khả năng ảnh hưởng đến build, test hoặc kết quả phân tích; giữ các thông tin định danh tối thiểu để reviewer có thể truy ngược và người vận hành có thể tái hiện khi cần.

## 3. Gắn các loại bằng chứng với cùng một lần chạy

Trong quy trình kiểm tra liên tục, nhiều loại bằng chứng được tạo ra ở các bước khác nhau. Chúng cần được liên kết với cùng một commit và lần chạy CI hoặc có quan hệ nguồn gốc rõ ràng.

### Kết quả kiểm thử và coverage

Kết quả test cần chỉ ra commit được kiểm thử, lệnh hoặc job thực thi, trạng thái thành công/thất bại và báo cáo liên quan. Báo cáo coverage cần chỉ rõ được tạo từ bộ test nào và áp dụng cho phiên bản mã nào.

Nếu coverage được tạo ở job A nhưng phân tích chất lượng ở job B, nhóm cần biết cả hai job có sử dụng cùng commit và cùng nội dung build hay không. Khi test chạy trên commit cũ còn scanner phân tích commit mới, không nên trình bày hai kết quả như thể chúng cùng mô tả một phiên bản.

Coverage cũng cần đi kèm cách đo. Line coverage, branch coverage và các loại coverage khác có thể cho góc nhìn khác nhau. Khi thay công cụ hoặc thay cấu hình thu thập coverage, hãy ghi lại thay đổi để tránh diễn giải chênh lệch như một cải thiện hoặc suy giảm thực sự của mã.

### Cảnh báo và kết quả phân tích tĩnh

Mỗi cảnh báo nên có đủ thông tin để tìm lại vị trí và quy tắc đã phát hiện nó, chẳng hạn:

- Định danh rule và mô tả ngắn của vấn đề.
- Đường dẫn file, vị trí dòng hoặc thành phần liên quan trong commit được phân tích.
- Mức độ nghiêm trọng và loại vấn đề theo cấu hình công cụ.
- Trạng thái mới, đã tồn tại, đã sửa hoặc được chấp nhận ngoại lệ.
- Phiên bản analyzer và quality profile đã áp dụng.

Đường dẫn và số dòng có thể thay đổi khi mã được sửa. Vì vậy, cảnh báo cần gắn với commit SHA và định danh rule; số dòng chỉ là vị trí tham chiếu trong phiên bản đó. Khi chuyển cảnh báo sang commit mới, cần xác minh lại vị trí và trạng thái thay vì mặc định rằng cảnh báo vẫn còn nguyên.

### Duplication và complexity

Báo cáo duplication và complexity cần ghi rõ phạm vi mã, commit và phiên bản công cụ tạo ra chỉ số. Nếu báo cáo chỉ lưu một tỷ lệ tổng thể, nhóm có thể khó xác định phần trùng lặp hoặc hàm phức tạp nào làm chỉ số thay đổi.

Khi có thể, hãy giữ dữ liệu chi tiết theo file, module hoặc thành phần để reviewer xác định thay đổi nào làm phát sinh vấn đề. Cũng cần lưu chính sách loại trừ mã sinh tự động hoặc phần mã đặc biệt nếu chính sách đó ảnh hưởng đến cách tính chỉ số.

### Quality gate

Kết quả gate phải đi kèm điều kiện đã đánh giá và dữ liệu đầu vào tương ứng. Trạng thái `PASSED` hoặc `FAILED` mà không có thông tin về gate, cấu hình và commit sẽ khó kiểm chứng về sau.

Ví dụ, nếu gate yêu cầu không có lỗi nghiêm trọng mới và coverage trên mã mới đạt ngưỡng của dự án, bằng chứng nên thể hiện:

- Commit và phạm vi mã mới được đánh giá.
- Định danh gate hoặc bản ghi các điều kiện gate.
- Số lượng lỗi theo từng mức độ và trạng thái xử lý.
- Giá trị coverage cùng loại coverage được sử dụng.
- Thời điểm phân tích và mã CI run.

Khi gate hoặc profile thay đổi, hãy lưu lại cấu hình mới và thời điểm bắt đầu áp dụng. Nhờ vậy, nhóm có thể giải thích tại sao cùng một commit được đánh giá khác nhau ở hai thời điểm.

## 4. Lưu dấu cấu hình phân tích có thể kiểm chứng

Tên cấu hình có thể chưa đủ để tái hiện kết quả. Ví dụ, profile có tên `Default Quality Profile` nhưng nội dung rule đã được cập nhật. Nếu chỉ ghi tên profile, người xem không biết phiên bản rule nào đã được sử dụng.

Tùy công cụ, nhóm có thể lưu một hoặc nhiều dạng định danh sau:

- Phiên bản cấu hình được quản lý trong repository hoặc hệ thống quản lý cấu hình.
- Commit SHA của file cấu hình scanner, build, test hoặc pipeline.
- Phiên bản scanner, analyzer, plugin ngôn ngữ và runtime.
- Snapshot hoặc bản xuất cấu hình rule, quality profile và quality gate tại thời điểm phân tích.
- Hash của file cấu hình hoặc artifact để phát hiện nội dung đã thay đổi.
- Phiên bản dependency hoặc lockfile dùng để dựng và kiểm thử mã.

Nếu công cụ quản lý rule/profile ở một dịch vụ bên ngoài repository, cần có cách truy cập bản ghi lịch sử hoặc snapshot cấu hình. Một nhãn như `latest` không tạo ra bằng chứng ổn định vì nội dung được tham chiếu có thể thay đổi mà pipeline không đổi.

### Ví dụ về bản ghi bằng chứng

Đoạn JSON sau minh họa một bản ghi tối thiểu. Các giá trị chỉ là dữ liệu mẫu; dự án cần thay bằng thông tin thực từ hệ thống của mình.

```json
{
  "repository": "shop-service",
  "pull_request": 184,
  "source_commit": "8f31c4a2d5e6b7a90123456789abcdef01234567",
  "base_commit": "71aa902bc3d4e5f67890123456789abcdef012345",
  "ci": {
    "run_id": "build-5821",
    "workflow_revision": "c41b8d7"
  },
  "analysis": {
    "scanner_version": "5.4.0",
    "profile_revision": "quality-profile-v12",
    "gate_revision": "gate-v4"
  },
  "tests": {
    "status": "passed",
    "coverage_report": "artifacts/coverage.xml"
  },
  "quality_gate": {
    "status": "passed",
    "new_critical_issues": 0,
    "new_code_coverage_percent": 86.5
  },
  "completed_at": "2026-12-13T09:30:00Z"
}
```

Trong triển khai thực tế, cần bảo đảm đường dẫn artifact có thể truy cập trong thời hạn lưu trữ, giá trị commit là SHA thật và các trường phiên bản phản ánh cấu hình đã chạy. Không nên chép một giá trị cấu hình dự kiến vào báo cáo nếu pipeline thực tế đã sử dụng cấu hình khác.

## 5. Thiết kế pipeline để giữ đúng mối liên kết

Pipeline nên tạo một định danh chung cho lần chạy và truyền nó qua các job tạo bằng chứng. Cách tổ chức cụ thể phụ thuộc vào nền tảng CI, nhưng luồng tổng quát có thể gồm các bước sau:

1. **Chốt đầu vào:** xác định repository, commit nguồn, commit cơ sở, PR và phiên bản cấu hình pipeline.
2. **Dựng mã:** dùng dependency đã được khóa hoặc phiên bản đã xác định; lưu trạng thái build và thông tin môi trường quan trọng.
3. **Chạy test:** thực thi bộ test trên commit đã chốt, xuất kết quả test và coverage thành artifact.
4. **Phân tích chất lượng:** chạy scanner với phiên bản và cấu hình đã xác định; tạo báo cáo cảnh báo, duplication, complexity và quality gate.
5. **Liên kết kết quả:** gắn mã CI run, commit SHA và metadata cấu hình vào báo cáo hoặc manifest chung.
6. **Lưu artifact:** lưu báo cáo và log cần thiết ở nơi có quyền truy cập, thời hạn lưu và khả năng truy vết phù hợp.
7. **Công bố trạng thái:** cập nhật PR bằng trạng thái của đúng lần chạy và đúng commit; nếu PR đã có commit mới, trạng thái cũ phải được nhận diện là thuộc phiên bản trước.

Sơ đồ luồng bằng chứng:

```mermaid
flowchart TD
    A[Chốt commit và commit cơ sở] --> B[Dựng mã với dependency đã xác định]
    B --> C[Chạy test và tạo coverage]
    B --> D[Phân tích tĩnh theo profile và rule]
    C --> E[Thu thập báo cáo test và coverage]
    D --> F[Thu thập cảnh báo và chỉ số chất lượng]
    E --> G[Liên kết với CI run và commit SHA]
    F --> G
    G --> H[Đánh giá quality gate]
    H --> I[Lưu artifact và metadata]
    I --> J[Cập nhật trạng thái PR]
```

Nếu test và phân tích chạy song song, cả hai job vẫn cần dùng cùng commit đã chốt. Không nên để mỗi job tự lấy trạng thái mới nhất của nhánh vì nhánh có thể được cập nhật trong khi pipeline đang chạy. Nếu hệ thống CI tạo nhiều job hoặc nhiều lần retry, manifest chung nên giữ quan hệ giữa các job và artifact thuộc cùng một lần đánh giá.

## 6. Xử lý commit mới, retry và thay đổi cấu hình

### Khi PR có commit mới

Mỗi commit mới cần có kết quả đánh giá tương ứng. Báo cáo của commit trước vẫn có thể hữu ích để truy vết, nhưng không đại diện cho trạng thái mới nhất của PR. Reviewer nên kiểm tra commit SHA trên báo cáo có trùng với commit đang được đề nghị hợp nhất hay không.

Nếu PR được rebase hoặc cập nhật nhánh cơ sở, phạm vi diff có thể thay đổi. Khi đó cần chạy lại các kiểm tra phụ thuộc vào commit cơ sở, đặc biệt là phân tích mã mới và điều kiện quality gate liên quan đến baseline.

### Khi CI chạy lại

Retry cùng commit có thể tạo ra một CI run mới. Hãy lưu mã run riêng và giữ mối liên hệ đến commit giống nhau. Nếu kết quả khác nhau, kiểm tra môi trường, dependency, dữ liệu test, tính ngẫu nhiên trong test và phiên bản công cụ trước khi chọn kết quả để công bố.

Nếu pipeline chỉ chạy lại một job, cần ghi rõ artifact mới được tạo bởi job nào và có sử dụng cùng đầu vào với các job còn lại hay không. Không ghép báo cáo coverage từ lần chạy này với báo cáo phân tích từ lần chạy khác nếu chưa xác minh chúng cùng mô tả một trạng thái mã và cấu hình tương thích.

### Khi rule, profile hoặc gate thay đổi

Thay đổi cấu hình phân tích có thể làm số lượng cảnh báo, mức độ nghiêm trọng hoặc trạng thái gate thay đổi dù commit không đổi. Nhóm nên ghi lại:

- Cấu hình cũ và cấu hình mới hoặc định danh phiên bản của từng cấu hình.
- Thời điểm thay đổi và thời điểm cấu hình mới bắt đầu có hiệu lực.
- Lý do thay đổi, phạm vi dự án bị ảnh hưởng và người chịu trách nhiệm.
- Kết quả phân tích lại nếu cần so sánh trước và sau thay đổi.

Khi so sánh xu hướng chất lượng qua nhiều tuần hoặc nhiều bản phát hành, hãy đánh dấu những mốc thay đổi cấu hình. Nếu không, một đợt tăng cảnh báo có thể bị hiểu nhầm là chất lượng mã suy giảm, trong khi nguyên nhân thực tế là profile vừa bật thêm rule.

## 7. So sánh chất lượng theo thời gian mà không làm sai lệch kết luận

Muốn đánh giá chất lượng đang cải thiện hay suy giảm, nhóm cần so sánh các kết quả có cơ sở tương đương. Ít nhất phải xác định được phiên bản mã, phạm vi mã, cách tính chỉ số và cấu hình phân tích của từng mốc.

| Khi so sánh | Cần xác minh | Rủi ro nếu bỏ qua |
|---|---|---|
| Coverage giữa hai commit | Cùng loại coverage, phạm vi mã và cách chạy test | Phần trăm tăng có thể do thay đổi cách đo hoặc phạm vi |
| Duplication giữa hai lần phân tích | Cùng chính sách loại trừ và cùng phạm vi file | Chỉ số có thể giảm do bỏ qua một nhóm file |
| Complexity giữa các bản phát hành | Cùng công cụ, phiên bản analyzer và đơn vị tổng hợp | Khác biệt cách tính có thể bị hiểu thành thay đổi chất lượng |
| Số lượng cảnh báo | Cùng rule, profile hoặc có ghi nhận thay đổi cấu hình | Rule mới có thể làm số cảnh báo tăng dù mã không đổi |
| Trạng thái quality gate | Cùng điều kiện gate và cùng định nghĩa mã mới | Hai trạng thái đạt/trượt có thể không cùng tiêu chuẩn |

Nếu cấu hình đã thay đổi đáng kể, có thể cần chạy lại phân tích trên một commit tham chiếu bằng cấu hình mới để tạo điểm so sánh. Nếu không thể chạy lại, hãy ghi rõ giới hạn và tránh kết luận định lượng quá mạnh.

### Phân biệt chất lượng mã mới và mã hiện có

Nhiều nhóm dùng baseline để theo dõi mã mới mà không yêu cầu toàn bộ mã cũ phải đạt ngay tiêu chuẩn mới. Khi đó, bằng chứng cần chỉ rõ baseline là commit nào, thời điểm hoặc quy tắc nào xác định mã mới, và phạm vi nào được tính trong coverage hoặc duplication của mã mới.

Nếu baseline đổi, cần lưu lý do và mốc áp dụng. Nếu không, cùng một PR có thể được đánh giá trên hai phạm vi mã mới khác nhau. Các cảnh báo cũ vẫn có thể quan trọng, nhất là khi thay đổi mới chạm vào cùng khu vực, nhưng cần phân biệt rõ chúng với cảnh báo được tạo bởi commit hiện tại.

## 8. Lưu trữ, truy cập và tính toàn vẹn của bằng chứng

Bằng chứng chỉ hữu ích khi người cần xem có thể truy cập và xác định nó chưa bị thay thế hoặc tách khỏi ngữ cảnh ban đầu. Nhóm nên xác định nơi lưu trữ, quyền truy cập và thời hạn giữ cho các loại artifact như:

- Báo cáo test, coverage và phân tích tĩnh.
- Log của job CI cần thiết để điều tra lỗi.
- Manifest liên kết commit, CI run và phiên bản cấu hình.
- Snapshot hoặc bản xuất rule, profile, gate và thông tin công cụ.
- Quyết định review, ngoại lệ và lý do chấp nhận rủi ro.

Có thể dùng kho artifact của CI hoặc hệ thống lưu trữ được dự án quản lý. Cần đặt quyền ghi phù hợp để tránh việc báo cáo đã công bố bị thay thế ngoài quy trình; nếu hệ thống hỗ trợ, có thể lưu hash artifact để kiểm tra nội dung có thay đổi hay không. Hash giúp phát hiện thay đổi nội dung, nhưng không tự chứng minh nguồn tạo ra artifact nếu thiếu metadata và kiểm soát quyền truy cập.

Thời hạn lưu cần đáp ứng nhu cầu review, điều tra sự cố, kiểm toán nội bộ và chi phí lưu trữ. Những báo cáo chỉ phục vụ phản hồi nhanh có thể có thời hạn ngắn hơn hồ sơ phát hành hoặc bằng chứng liên quan đến thay đổi có rủi ro cao. Dù chọn chính sách nào, nhóm cần biết artifact nào được giữ, trong bao lâu và cách truy xuất.

Không đưa secret, token, dữ liệu cá nhân hoặc nội dung nhạy cảm vào log và manifest. Chỉ lưu metadata cần thiết để tái hiện và kiểm chứng; thông tin xác thực phải được quản lý bằng cơ chế bí mật của CI.

## 9. Dùng bằng chứng để đưa ra quyết định review có thể truy vết

Khi xem PR, reviewer nên đánh giá cả nội dung thay đổi và bằng chứng gắn với nội dung đó. Một quy trình review có thể thực hiện theo thứ tự:

1. Xác nhận commit SHA trên báo cáo trùng với commit mới nhất của PR.
2. Kiểm tra commit cơ sở hoặc baseline dùng để xác định phạm vi mã mới.
3. Xác nhận test và coverage được tạo từ đúng phiên bản mã.
4. Kiểm tra phiên bản scanner, profile, rule và quality gate.
5. Xem cảnh báo mới, mức độ ảnh hưởng, vị trí mã và cách xử lý.
6. Đánh giá duplication, complexity và coverage trong phạm vi thay đổi.
7. Đọc các ngoại lệ, lý do chấp nhận rủi ro và người chịu trách nhiệm.
8. Ghi nhận quyết định review cùng liên kết đến CI run hoặc artifact tương ứng.

Nếu bằng chứng thiếu hoặc không khớp commit, nhóm cần tạo lại kết quả cho đúng phiên bản trước khi dựa vào nó để chấp nhận thay đổi. Nếu một điều kiện gate được miễn trừ, quyết định nên nêu rõ lý do, phạm vi, thời hạn hoặc điều kiện xem xét lại theo quy trình dự án.

Ví dụ: một PR báo coverage mã mới đạt 88% và quality gate thành công. Khi reviewer kiểm tra, báo cáo coverage thuộc commit trước khi PR được cập nhật, còn gate thuộc commit mới. Hai trạng thái không thể ghép thành bằng chứng cho cùng một phiên bản. Pipeline cần chạy lại test và phân tích trên commit mới, sau đó công bố các báo cáo cùng mã CI run hoặc manifest liên kết.

## 10. Checklist về khả năng truy vết bằng chứng

- [ ] Báo cáo ghi repository và commit SHA đầy đủ được phân tích.
- [ ] PR, nhánh nguồn, nhánh đích và commit cơ sở hoặc baseline được xác định.
- [ ] Mã CI run và phiên bản workflow/pipeline được lưu.
- [ ] Phiên bản scanner, analyzer, plugin và runtime quan trọng được ghi nhận.
- [ ] Rule, quality profile, quality gate và cấu hình liên quan có định danh hoặc snapshot.
- [ ] Test, coverage và phân tích chất lượng dùng cùng phiên bản mã hoặc có quan hệ nguồn gốc được giải thích.
- [ ] Duplication, complexity và cảnh báo có thể truy về file, rule và commit tương ứng.
- [ ] Retry, rebase và commit mới tạo ra kết quả riêng, không làm báo cáo cũ bị nhầm là mới nhất.
- [ ] Artifact và log được lưu ở nơi có quyền truy cập, thời hạn lưu và khả năng kiểm tra tính toàn vẹn phù hợp.
- [ ] Quyết định review và ngoại lệ có lý do, người chịu trách nhiệm và liên kết đến bằng chứng.

Gắn bằng chứng với đúng phiên bản mã và cấu hình giúp kết quả đánh giá có thể kiểm chứng, so sánh và tái hiện. Khi commit, lần chạy CI, cấu hình phân tích và artifact được liên kết rõ ràng, nhóm có cơ sở đáng tin cậy hơn để phân loại cảnh báo, đánh giá quality gate và cải tiến chất lượng mã theo thời gian.
