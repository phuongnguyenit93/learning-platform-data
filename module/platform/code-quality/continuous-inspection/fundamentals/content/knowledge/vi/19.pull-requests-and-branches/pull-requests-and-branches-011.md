# Giới hạn phân tích nhánh hoặc pull request theo nền tảng và gói sản phẩm

Khả năng phân tích nhánh và pull request (PR) phụ thuộc vào nhiều thành phần: nền tảng quản lý mã nguồn, hệ thống CI, dịch vụ phân tích chất lượng và gói sản phẩm hoặc giấy phép đang sử dụng. Một repository có thể tạo được pipeline cho mọi nhánh, nhưng dịch vụ phân tích chỉ hỗ trợ phân tích nhánh chính ở gói hiện tại. Ngược lại, dịch vụ có thể hỗ trợ phân tích PR nhưng nền tảng CI chưa cấp quyền, chưa cấu hình tích hợp hoặc chưa bật quy tắc bắt buộc kiểm tra trước khi merge.

Vì vậy, khi thiết kế đánh giá chất lượng mã liên tục, cần xác minh riêng năng lực của từng lớp. Không nên suy luận rằng có thể chạy CI trên một nhánh thì dịch vụ chắc chắn lưu được lịch sử phân tích nhánh đó; cũng không nên coi việc hiển thị một trạng thái trong PR là bằng chứng rằng phân tích PR đã chạy đúng phạm vi. Cần hiểu rõ loại phân tích được hỗ trợ, giới hạn theo edition/plan, điều kiện tích hợp và cách kết quả được dùng trong quality gate.

## 1. Phân biệt phân tích nhánh và phân tích pull request

Hai khái niệm này thường xuất hiện cùng nhau nhưng phục vụ mục đích khác nhau.

### Phân tích nhánh (branch analysis)

Phân tích nhánh chạy trên một nhánh Git cụ thể và lưu kết quả như một nhánh phân tích riêng trong dịch vụ chất lượng. Kết quả có thể bao gồm finding, coverage, duplication, complexity và xu hướng chất lượng của nhánh đó. Dịch vụ thường cần biết nhánh nào là nhánh chính (main branch) để xác định baseline và so sánh.

Phân tích nhánh hữu ích khi nhóm duy trì nhiều nhánh phát triển dài hạn, nhánh bảo trì hoặc release branch. Nó giúp theo dõi chất lượng của từng dòng phát triển độc lập. Cách dịch vụ giữ lịch sử, so sánh nhánh và giới hạn số nhánh được phân tích tùy sản phẩm.

### Phân tích pull request (PR analysis)

Phân tích PR tập trung vào thay đổi được đề xuất để hợp nhất vào một nhánh đích. Dịch vụ cần biết source commit, target branch hoặc base commit, phạm vi diff và baseline mã mới. Kết quả thường nhấn mạnh finding mới, coverage trên mã mới, duplication mới và điều kiện quality gate áp dụng cho PR.

PR analysis giúp reviewer trả lời: thay đổi này có đưa thêm vấn đề chất lượng vào repository không? Kết quả có thể được gửi trở lại nền tảng quản lý mã nguồn dưới dạng trạng thái kiểm tra, nhận xét hoặc báo cáo trên PR. Khả năng hiển thị đó thường được gọi là PR decoration hoặc pull request reporting.

### PR analysis và PR decoration không phải một tính năng duy nhất

Một số sản phẩm tách riêng khả năng phân tích PR và khả năng hiển thị kết quả trên giao diện PR. Scanner có thể chạy và tạo báo cáo trong CI, nhưng việc đăng trạng thái hoặc nhận xét lên PR cần kết nối ALM, quyền API và tính năng tương ứng của gói sản phẩm. Ngược lại, nền tảng Git có thể hiển thị một status check từ CI nhưng status đó không chứng minh dịch vụ phân tích đã đánh giá đúng phạm vi PR.

| Khía cạnh | Branch analysis | PR analysis |
|---|---|---|
| Đối tượng | Một nhánh Git | Một thay đổi đề xuất hợp nhất |
| Mốc so sánh | Baseline hoặc lịch sử của nhánh | Merge base, target branch hoặc baseline PR theo công cụ |
| Trọng tâm | Chất lượng và xu hướng của nhánh | Vấn đề mới trong phần thay đổi |
| Kết quả thường thấy | Báo cáo theo nhánh, lịch sử metric | Finding mới, coverage mã mới, quality gate của PR |
| Tích hợp giao diện | Dashboard theo nhánh | Status, check, comment hoặc decoration trên PR |
| Giới hạn thường gặp | Số nhánh, lịch sử, baseline, dung lượng phân tích | Hỗ trợ PR, quyền API, số dòng mã, loại repository hoặc edition |

Không phải dịch vụ nào cũng triển khai hai tính năng theo cùng cách. Hãy dùng định nghĩa và thuật ngữ trong tài liệu của đúng sản phẩm.

## 2. Có nhiều lớp giới hạn độc lập

Khi một nhánh hoặc PR không có kết quả như mong đợi, nguyên nhân có thể nằm ở bất kỳ lớp nào sau đây:

1. **Nền tảng quản lý mã nguồn (VCS/ALM):** GitHub, GitLab, Bitbucket, Azure DevOps hoặc nền tảng khác có cung cấp sự kiện PR, API, quyền và cơ chế status check cần thiết không?
2. **Hệ thống CI:** runner có checkout đúng commit, fetch đủ Git history, nhận diện được source/target branch và chạy scanner không?
3. **Dịch vụ phân tích:** sản phẩm có hỗ trợ branch analysis, PR analysis, PR decoration và loại repository đang dùng không?
4. **Gói sản phẩm hoặc giấy phép:** edition, subscription, license hoặc feature entitlement hiện tại có mở tính năng cần thiết không?
5. **Cấu hình dự án:** project key, main branch, ALM binding, token, rule profile, quality gate và baseline có được cấu hình đúng không?
6. **Chính sách repository:** branch protection, required checks hoặc merge policy có yêu cầu đúng trạng thái phân tích không?

Các lớp này độc lập tương đối. Ví dụ, GitHub có thể phát sự kiện `pull_request`, CI chạy thành công và scanner tải báo cáo lên dịch vụ, nhưng gói dịch vụ không hỗ trợ PR analysis. Một trường hợp khác là dịch vụ có tính năng PR analysis nhưng token không có quyền ghi status về repository, nên kết quả không xuất hiện trên PR.

## 3. Nền tảng Git và CI cung cấp những gì?

Nền tảng quản lý mã nguồn chịu trách nhiệm lưu repository, nhánh, PR và quyền truy cập. CI thực thi các bước build, test, scan và công bố kết quả. Từng nền tảng có tên gọi và cách cấu hình khác nhau, nhưng cần xác minh các năng lực sau.

| Năng lực | Câu hỏi cần kiểm tra |
|---|---|
| Sự kiện PR | Pipeline có được kích hoạt khi tạo, cập nhật, đóng hoặc đồng bộ PR không? |
| Metadata PR | Job có nhận được PR number, source SHA, target branch và base SHA không? |
| Git history | Checkout có đủ history và merge base theo yêu cầu scanner không? |
| Token và quyền API | Job có quyền đọc repository và ghi status/comment nếu cần không? |
| Status checks | Nền tảng có nhận được trạng thái từ CI hoặc dịch vụ phân tích không? |
| Branch protection | Có thể yêu cầu đúng check phải đạt trước khi merge không? |
| Fork PR | Pipeline có chạy an toàn trên PR từ fork và tránh cấp secret nhạy cảm không? |
| Monorepo | Có xác định đúng project, module hoặc thư mục thuộc phạm vi PR không? |

Các nền tảng như GitHub, GitLab, Bitbucket và Azure DevOps đều có cơ chế CI/PR và tích hợp kiểm tra, nhưng tên quyền, API, sự kiện và chính sách bảo vệ nhánh khác nhau. Cần dùng tài liệu của nền tảng đang vận hành và xác minh quyền thực tế của token hoặc service connection.

### CI chạy được không có nghĩa là có PR analysis

Một pipeline có thể chạy lệnh scanner trên mọi commit và lưu báo cáo dạng artifact. Tuy nhiên, nếu scanner không nhận được metadata PR hoặc dịch vụ không có tính năng PR analysis, kết quả có thể chỉ là phân tích nhánh thông thường. Khi đó, finding có thể không được phân loại theo phần mã mới của PR và quality gate cũng có thể dùng baseline khác.

Do đó, kiểm tra log scanner và metadata đầu vào để xác định loại phân tích thực tế. Đừng chỉ dựa vào tên job như `pull-request-quality` hoặc việc pipeline được kích hoạt bởi sự kiện PR.

## 4. Gói sản phẩm và edition có thể giới hạn những tính năng nào?

Dịch vụ phân tích chất lượng có thể cung cấp nhiều edition hoặc plan. Các tính năng và giới hạn có thể khác nhau giữa sản phẩm cài đặt tại chỗ, dịch vụ cloud, gói miễn phí, gói trả phí hoặc giấy phép dành cho tổ chức.

Những nhóm năng lực thường cần xác minh gồm:

- **Branch analysis:** có hỗ trợ phân tích nhiều nhánh ngoài nhánh chính không?
- **PR analysis:** có thể phân tích thay đổi theo PR và tính finding mới không?
- **PR decoration:** có thể đăng trạng thái, nhận xét hoặc báo cáo trực tiếp lên PR không?
- **Repository visibility:** có hỗ trợ repository private, organization hoặc project theo loại tài khoản không?
- **Scale limits:** giới hạn theo dòng mã (LOC), project, số nhánh, số lần phân tích, dung lượng hoặc concurrency là gì?
- **History and retention:** giữ lịch sử metric, finding và kết quả nhánh trong bao lâu?
- **Advanced rules and governance:** có tính năng quản lý policy, portfolio, security reporting hoặc quality gate nâng cao không?
- **Integration support:** có hỗ trợ nền tảng ALM cụ thể, monorepo hoặc nhiều instance không?

Không nên mặc định rằng mọi sản phẩm đều dùng cùng một mô hình giới hạn. Có sản phẩm giới hạn tính năng theo edition hoặc license; sản phẩm cloud có thể dựa trên subscription, tổ chức, số dòng mã hoặc quota; một số giới hạn được tính theo số project hoặc số lần phân tích. Tên gói và ma trận tính năng cũng có thể thay đổi theo thời gian.

### Không suy đoán quyền lợi chỉ từ tên gói

Tên như Free, Community, Developer, Team, Enterprise hoặc Cloud không có ý nghĩa giống nhau giữa các nhà cung cấp. Ngay trong cùng một sản phẩm, cách tính giới hạn và tên edition có thể thay đổi theo phiên bản. Cần xác minh bằng:

1. Tài liệu chính thức về feature matrix của đúng sản phẩm và phiên bản.
2. Trang quản trị subscription, license hoặc entitlement của tổ chức.
3. Cấu hình server và plugin đang được triển khai.
4. Hợp đồng hoặc thông tin từ quản trị viên nếu tính năng phụ thuộc license tổ chức.
5. Một thử nghiệm trên project không ảnh hưởng production để xác nhận hành vi thực tế.

Không dùng kết quả của một sản phẩm hoặc edition khác làm bằng chứng cho gói đang sử dụng.

## 5. Ma trận kiểm tra năng lực trước khi thiết kế pipeline

Trước khi quyết định có thể đặt quality gate cho PR hay không, hãy lập ma trận cho đúng môi trường.

| Năng lực cần có | Nền tảng Git/CI | Dịch vụ phân tích/gói sản phẩm | Bằng chứng xác nhận |
|---|---|---|---|
| Kích hoạt theo PR | Sự kiện PR và metadata source/target | Scanner nhận diện đúng loại PR analysis | Log CI và tham số scanner |
| Xác định diff | Checkout đúng SHA, fetch base branch, đủ history | Dịch vụ hỗ trợ phân tích PR với baseline phù hợp | Source SHA, base SHA, merge base và danh sách file |
| Phân tích nhánh | Pipeline chạy trên nhánh cần theo dõi | Edition/plan hỗ trợ branch analysis | Project view hoặc log có branch key/name |
| PR analysis | CI có thể chạy scanner trên PR | Edition/plan hỗ trợ PR analysis | Kết quả PR riêng, finding mới và gate detail |
| PR decoration | Token có quyền ghi status/comment | Tính năng tích hợp ALM được cấp phép và cấu hình | Status hoặc comment được đăng trên PR |
| Required check | Branch protection/merge policy hỗ trợ check bắt buộc | Gate tạo ra trạng thái có ý nghĩa và ổn định | PR bị chặn khi check bắt buộc thất bại |
| Lịch sử và metric | Artifact/run history được lưu | Gói dịch vụ giữ lịch sử cần thiết | Xem lại được kết quả của các lần chạy trước |
| Quy mô | Runner và quota CI đáp ứng tải | LOC, project, branch hoặc analysis quota còn đủ | Trang usage, log quota và thời gian xử lý |

Ma trận này tránh nhầm giữa “có thể chạy scanner” với “được hỗ trợ phân tích PR đầy đủ”. Nếu một năng lực chưa có bằng chứng, hãy đánh dấu chưa xác minh và tìm đúng chủ sở hữu để xác nhận.

## 6. Cách đọc feature matrix của nhà cung cấp

Khi xem tài liệu edition hoặc plan, không chỉ tìm từ khóa “branch”. Hãy kiểm tra chính xác hành vi và điều kiện:

- Tính năng nói đến branch analysis, PR analysis hay chỉ PR decoration?
- Có hỗ trợ target branch khác main branch không?
- Có hỗ trợ PR từ fork hoặc repository private không?
- Có yêu cầu kết nối ALM bằng ứng dụng, webhook, OAuth hoặc token riêng không?
- Tính năng có giới hạn theo số LOC, số project, số nhánh hoặc thời gian lưu không?
- Tính năng có áp dụng cho phiên bản server đang cài hay chỉ dịch vụ cloud?
- Có yêu cầu phiên bản scanner, plugin hoặc server tối thiểu không?
- Có giới hạn concurrency hoặc quota làm chậm phản hồi PR không?

Một mô tả “supports pull requests” có thể chưa nói rõ liệu nó chỉ nhập trạng thái PR hay thực hiện phân tích mới trên diff. Hãy đọc phần cấu hình và kết quả mẫu để hiểu đầy đủ.

### Phân biệt ba loại xác nhận

1. **Feature availability:** nhà cung cấp công bố tính năng có trong edition/plan.
2. **Configuration readiness:** tổ chức đã kết nối ALM, cấp quyền, thiết lập project và scanner đúng cách.
3. **Operational verification:** một PR thực tế đã tạo kết quả đúng loại, đúng commit, đúng phạm vi và cập nhật trạng thái theo chính sách.

Chỉ khi cả ba đạt, nhóm mới nên dựa vào tính năng đó như một điều kiện bắt buộc trong quy trình merge.

## 7. Ví dụ về giới hạn theo nền tảng và gói sản phẩm

Các tình huống sau mang tính minh họa, không khẳng định ma trận edition của một nhà cung cấp cụ thể.

### Tình huống A: CI hỗ trợ PR nhưng dịch vụ chỉ phân tích nhánh chính

Git platform phát sự kiện PR và CI chạy build, test thành công. Scanner được gọi nhưng gói dịch vụ hiện tại chỉ hỗ trợ phân tích nhánh chính. Kết quả có thể được lưu thành artifact CI, trong khi dịch vụ không tạo PR analysis riêng hoặc không phân loại finding theo mã mới của PR.

Hướng xử lý:

- Xác minh tính năng branch/PR analysis của edition hoặc plan.
- Không coi báo cáo nhánh chính là kết quả PR analysis.
- Duy trì test, lint và các kiểm tra cục bộ có thể thực hiện trong CI.
- Nếu cần quality gate PR ở cấp dịch vụ, đánh giá nâng gói hoặc dùng giải pháp phân tích khác đã được tổ chức chấp thuận.

### Tình huống B: Dịch vụ hỗ trợ PR analysis nhưng thiếu quyền ghi trạng thái

Scanner phân tích đúng PR và quality gate đã có kết quả trong dịch vụ. Tuy nhiên, token chỉ có quyền đọc repository nên dịch vụ không thể đăng status hoặc comment lên PR.

Hướng xử lý:

- Kiểm tra kết nối ALM và quyền của ứng dụng/token.
- Cấp đúng quyền tối thiểu để ghi check/status theo tài liệu nền tảng.
- Kiểm tra sự kiện PR và định danh repository/project có khớp không.
- Chạy lại một PR thử nghiệm và xác nhận status được gắn với đúng commit.

Đây là vấn đề cấu hình/quyền, không nhất thiết là giới hạn edition.

### Tình huống C: Có branch analysis nhưng số nhánh hoặc dung lượng bị giới hạn

Nhóm muốn theo dõi nhiều nhánh release dài hạn. Dịch vụ có thể hỗ trợ branch analysis nhưng plan hoặc license đặt giới hạn về số nhánh, dung lượng mã hoặc số project. Khi vượt giới hạn, một số lần phân tích có thể bị từ chối, không được lưu hoặc không còn lịch sử như mong muốn.

Hướng xử lý:

- Kiểm tra quota và cách nhà cung cấp tính giới hạn.
- Ưu tiên nhánh chính và các nhánh bảo trì thực sự cần theo dõi.
- Xác định chính sách dọn nhánh đã kết thúc theo hướng dẫn sản phẩm.
- Không xóa project hoặc lịch sử nếu chưa hiểu ảnh hưởng đến báo cáo và truy vết.
- Lập dự báo sử dụng dựa trên LOC, số project, số nhánh và tần suất phân tích thực tế.

### Tình huống D: PR decoration có nhưng không có gate bắt buộc

PR hiển thị nhận xét hoặc báo cáo chất lượng, nhưng repository không yêu cầu status đó phải đạt trước khi merge. Reviewer có thể nhìn thấy finding nhưng quy trình vẫn cho phép merge.

Hướng xử lý:

- Xác minh status check nào được tạo và ai sở hữu nó.
- Cấu hình branch protection hoặc merge policy yêu cầu đúng check.
- Kiểm tra hành vi khi scanner lỗi, timeout hoặc không tạo báo cáo.
- Không để trạng thái “pending” hoặc “skipped” bị diễn giải thành “passed”.

## 8. Thiết kế quy trình khi tính năng không được gói hiện tại hỗ trợ

Nếu dịch vụ không hỗ trợ một loại phân tích, nhóm cần chọn một quy trình phù hợp và mô tả rõ giới hạn. Không nên giả lập kết quả PR bằng cách đổi tên một lần phân tích nhánh thông thường.

Các phương án có thể cân nhắc:

1. **Duy trì phân tích nhánh chính:** tiếp tục theo dõi chất lượng tổng thể của nhánh chính; dùng CI để chạy test và các kiểm tra độc lập trên PR.
2. **Dùng công cụ khác cho PR:** chọn một công cụ có khả năng phân tích diff hoặc PR phù hợp, sau khi kiểm tra khả năng tích hợp và chính sách bảo mật.
3. **Nâng edition/plan:** nếu PR analysis hoặc branch analysis là yêu cầu bắt buộc, đánh giá chi phí, quota và quyền lợi cần thiết.
4. **Giới hạn phạm vi nhánh:** chỉ phân tích các nhánh dài hạn thực sự cần theo dõi nếu số nhánh hoặc quota có giới hạn.
5. **Chuyển sang kiểm tra nội bộ có kiểm soát:** dùng lint, unit test, coverage và báo cáo CI để hỗ trợ review, đồng thời ghi rõ rằng đó chưa phải kết quả của dịch vụ phân tích PR.

Mỗi phương án cần xác định tiêu chí chấp nhận và chủ sở hữu. Nếu quality gate PR không khả dụng, branch protection vẫn có thể yêu cầu các check CI khác, nhưng không nên đặt tên hoặc mô tả chúng như thể đã thay thế hoàn toàn phân tích PR.

## 9. Quy trình xác minh tích hợp branch/PR end-to-end

Một lần thử nghiệm có kiểm soát giúp xác nhận toàn bộ luồng từ Git đến dịch vụ phân tích.

1. Chọn repository thử nghiệm và một PR có thay đổi mã nhỏ, dễ quan sát.
2. Xác nhận edition/plan/license hiện tại và các tính năng được cấp.
3. Kết nối nền tảng ALM, kiểm tra project binding và quyền token.
4. Cấu hình CI nhận đúng PR number, source SHA, target branch và base SHA.
5. Checkout đủ Git history; xác minh merge base và danh sách file thay đổi.
6. Chạy scanner với chế độ PR hoặc branch đúng theo tài liệu của sản phẩm.
7. Kiểm tra log để biết loại phân tích thực tế, project key, branch/PR key và cấu hình đã dùng.
8. Mở dịch vụ phân tích và xác nhận kết quả thuộc đúng PR hoặc branch.
9. Kiểm tra finding mới, coverage, duplication, complexity và quality gate theo phạm vi.
10. Xác nhận PR nhận status hoặc decoration nếu tính năng đó được hỗ trợ.
11. Thử một trường hợp gate thất bại trong repository thử nghiệm và kiểm tra merge policy có chặn đúng không.
12. Lưu bằng chứng gồm commit SHA, CI run, phiên bản scanner, edition/plan và kết quả.

### Sơ đồ xác minh

```mermaid
flowchart TD
    A[Chọn repository và PR thử nghiệm] --> B{Gói hiện tại hỗ trợ PR analysis?}
    B -->|Không| C[Chọn phương án thay thế hoặc nâng gói]
    B -->|Có| D[Kiểm tra ALM binding và quyền]
    D --> E[CI checkout đúng commit và đủ Git history]
    E --> F[Chạy scanner ở chế độ PR]
    F --> G{Dịch vụ tạo kết quả PR đúng phạm vi?}
    G -->|Không| H[Kiểm tra metadata, cấu hình và log]
    H --> E
    G -->|Có| I{PR decoration được hỗ trợ và cấu hình?}
    I -->|Có| J[Xác nhận status/comment trên PR]
    I -->|Không| K[Đánh giá kết quả trong dashboard/CI]
    J --> L[Kiểm tra quality gate và merge policy]
    K --> L
    L --> M[Lưu bằng chứng và công bố phạm vi hỗ trợ]
    C --> M
```

## 10. Cấu hình scanner và pipeline theo đúng loại phân tích

Tên tham số khác nhau giữa các công cụ. Một số scanner nhận tham số như project key, branch name, pull request key, branch target và đường dẫn report; một số tích hợp tự đọc metadata từ CI provider. Hãy dùng tham số được tài liệu chính thức của phiên bản đang triển khai hỗ trợ.

Ví dụ cấu hình khái niệm:

```text
# Phân tích nhánh (tham số minh họa)
scanner \
  -Dproject.key=order-service \
  -Dbranch.name=release/2.x

# Phân tích pull request (tham số minh họa)
scanner \
  -Dproject.key=order-service \
  -Dpullrequest.key=247 \
  -Dpullrequest.branch=feature/payment \
  -Dpullrequest.base=main
```

Các tên tham số trên chỉ minh họa sự khác biệt giữa hai loại phân tích; không phải cú pháp dùng chung cho mọi scanner. Một số sản phẩm không cho phép khai báo branch analysis hoặc PR analysis ở mọi edition. Một số CI integration tự phát hiện metadata và yêu cầu không truyền thủ công. Truyền sai hoặc truyền đồng thời tham số không phù hợp có thể làm scanner tạo kết quả sai loại.

### Tránh trùng lặp project và branch key

Khi một sản phẩm hỗ trợ branch analysis, cần dùng định danh nhánh ổn định theo quy ước của công cụ. Khi PR analysis được hỗ trợ, nên dùng PR key do nền tảng cung cấp thay vì tự tạo tên nhánh giả. Tránh tạo nhiều project key cho cùng repository chỉ để vượt qua giới hạn edition; cách làm đó có thể làm phân mảnh lịch sử, metric và quyền quản trị.

## 11. Đánh giá tác động của giới hạn lên quality gate

Quality gate chỉ có ý nghĩa khi nó đánh giá đúng loại đối tượng và dữ liệu. Nếu dự án không có PR analysis, một gate trên nhánh chính không tự động chứng minh PR hiện tại đáp ứng điều kiện mã mới.

Trước khi đặt gate thành required check, xác minh:

- Gate được đánh giá trên PR, branch hay main branch?
- Điều kiện coverage áp dụng cho mã mới hay toàn bộ project?
- Finding được phân loại mới dựa trên baseline nào?
- Gate có được dịch vụ hỗ trợ ở edition/plan hiện tại không?
- Trạng thái được gửi về PR có phản ánh chính xác `passed`, `failed`, `pending`, `skipped` hay lỗi phân tích không?
- Branch protection có yêu cầu đúng check và đúng nguồn phát hành trạng thái không?
- Khi dịch vụ hết quota, hết hạn license hoặc mất kết nối, pipeline xử lý theo fail-closed hay fail-open?

Với check dùng để bảo vệ merge, nhóm cần định nghĩa rõ hành vi khi không có kết quả. Nếu một bước bắt buộc chưa chạy hoặc phân tích chưa hoàn tất, trạng thái không nên được hiểu thành pass. Chính sách fail-open/fail-closed phải cân nhắc tính sẵn sàng, mức độ rủi ro và quy trình xử lý sự cố của tổ chức.

## 12. Theo dõi thay đổi gói, license và quota

Quyền lợi sản phẩm có thể thay đổi khi tổ chức nâng cấp, hạ cấp, hết hạn license, thay đổi subscription hoặc vượt quota. Những thay đổi này có thể ảnh hưởng pipeline đang hoạt động mà không cần thay đổi source code.

Nên duy trì các thông tin:

- Tên sản phẩm, mô hình triển khai và phiên bản server/cloud.
- Edition, plan hoặc license hiện hành và thời hạn hiệu lực nếu có.
- Tính năng branch analysis, PR analysis và PR decoration được xác nhận.
- Giới hạn LOC, project, branch, analysis, concurrency và retention nếu áp dụng.
- Người quản trị hoặc nhóm sở hữu kết nối ALM và license.
- Ngày kiểm tra lại feature matrix và thời điểm gia hạn.
- Cảnh báo quota, license expiry hoặc thay đổi entitlement.

Khi có thay đổi plan, hãy kiểm tra lại các PR đang mở và pipeline của nhánh dài hạn. Không nên đợi đến lúc một release branch không còn được phân tích mới phát hiện tính năng đã bị giới hạn.

## 13. Checklist trước khi cam kết hỗ trợ branch hoặc PR analysis

- [ ] Đã xác định đúng Git platform, CI provider và dịch vụ phân tích.
- [ ] Đã phân biệt branch analysis, PR analysis và PR decoration.
- [ ] Edition/plan/license được xác minh từ feature matrix chính thức và trang quản trị.
- [ ] Đã kiểm tra hỗ trợ repository private, fork, monorepo và nền tảng ALM cụ thể.
- [ ] Đã kiểm tra quota về LOC, project, branch, analysis, concurrency và retention nếu có.
- [ ] CI nhận đúng source SHA, target branch, base SHA và PR key.
- [ ] Git history và merge base đủ để phân tích đúng phạm vi.
- [ ] Scanner log xác nhận đúng loại phân tích và project/branch/PR identity.
- [ ] ALM binding và token có quyền tối thiểu cần thiết.
- [ ] Finding, coverage, duplication, complexity và quality gate thuộc đúng đối tượng phân tích.
- [ ] PR decoration được kiểm tra riêng với khả năng phân tích.
- [ ] Branch protection yêu cầu đúng status check và không coi pending/skipped là passed.
- [ ] Có phương án vận hành khi thiếu entitlement, hết quota hoặc dịch vụ không sẵn sàng.
- [ ] Bằng chứng thử nghiệm và người chịu trách nhiệm quản lý tính năng được ghi nhận.

Giới hạn phân tích nhánh hoặc pull request phải được đánh giá trên toàn bộ chuỗi từ Git platform, CI đến dịch vụ phân tích và gói sản phẩm. Khi phân biệt đúng branch analysis, PR analysis và PR decoration; xác minh entitlement, quyền tích hợp, quota và phạm vi Git; nhóm có thể thiết kế quality gate đúng khả năng thực tế và tránh đưa ra quyết định merge dựa trên một kết quả chưa được hỗ trợ hoặc chưa được xác minh.
