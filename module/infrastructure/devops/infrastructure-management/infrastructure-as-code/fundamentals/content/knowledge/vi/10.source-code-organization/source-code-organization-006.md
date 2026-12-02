# Quản lý thay đổi cấu hình bằng commit và yêu cầu xem xét

Mã Infrastructure as Code (IaC) có thể tạo, thay thế hoặc xóa tài nguyên đang phục vụ hệ thống. Một thay đổi nhỏ trong cấu hình mạng có thể làm mất kết nối; một thay đổi quyền có thể mở rộng phạm vi truy cập; một cập nhật module có thể ảnh hưởng nhiều môi trường. Vì vậy, mỗi thay đổi IaC cần có lịch sử rõ ràng, được kiểm tra trước khi áp dụng và có người chịu trách nhiệm xem xét tác động.

**Quản lý thay đổi IaC bằng commit và yêu cầu xem xét là quy trình ghi nhận từng thay đổi trong hệ thống quản lý phiên bản, đề xuất thay đổi qua nhánh riêng, kiểm tra tự động và yêu cầu người có trách nhiệm đánh giá trước khi hợp nhất hoặc triển khai.** Git cung cấp lịch sử và khả năng so sánh; commit ghi lại một đơn vị thay đổi; pull request hoặc merge request tập hợp phần diff, lý do, kế hoạch và kết quả kiểm tra để người khác đánh giá.

Quy trình này biến cấu hình hạ tầng thành một phần có thể review của vòng đời phần mềm. Nó giúp nhóm biết điều gì sẽ thay đổi, vì sao cần thay đổi, ai đề xuất, ai phê duyệt và lần triển khai nào đã áp dụng thay đổi đó. Tuy nhiên, việc merge một commit không tự động chứng minh hạ tầng đã được triển khai thành công; quá trình áp dụng và xác minh vẫn cần được quản lý riêng.

## Vì sao thay đổi IaC cần được quản lý qua Git?

Khi cấu hình được chỉnh trực tiếp trên máy cá nhân hoặc giao diện quản trị, nhóm khó xác định phiên bản nào đang phản ánh trạng thái mong muốn. Những thao tác không được ghi lại có thể tạo configuration drift, làm cho kết quả của lần chạy tiếp theo khác với dự kiến. Nếu không có lịch sử thay đổi, việc tìm nguyên nhân khi sự cố xảy ra cũng mất nhiều thời gian.

Đưa mã IaC vào Git mang lại các khả năng:

- **Lịch sử có thể truy vết:** commit ghi lại tác giả, thời điểm, nội dung và thông điệp mô tả thay đổi. Nhóm có thể xem lại hoặc so sánh với phiên bản trước.
- **Thay đổi có phạm vi:** nhánh riêng giúp tách công việc đang thực hiện khỏi phiên bản ổn định của nhánh chính.
- **Review trước khi hợp nhất:** pull request/merge request cho phép người khác đọc diff, hỏi về quyết định thiết kế và đánh giá tác động.
- **Kiểm tra tự động:** CI có thể chạy format, validate, lint, policy checks, unit test module và tạo Terraform plan để hỗ trợ review.
- **Phân công trách nhiệm:** CODEOWNERS, reviewer bắt buộc và quy tắc bảo vệ nhánh giúp xác định ai cần xem xét các vùng cấu hình nhạy cảm.
- **Khả năng tái tạo:** pipeline có thể lấy đúng commit đã được hợp nhất để tạo plan và triển khai, nhờ đó liên kết được mã nguồn với lần thay đổi hạ tầng.
- **Kiểm toán:** lịch sử commit, review, phê duyệt và log triển khai hỗ trợ điều tra sự cố và chứng minh quy trình kiểm soát.

Git không tự bảo đảm chất lượng cấu hình. Một commit vẫn có thể chứa lỗi, và một pull request được phê duyệt vẫn có thể dẫn tới thay đổi nguy hiểm nếu plan không được kiểm tra hoặc quyền triển khai quá rộng. Giá trị của quy trình nằm ở việc kết hợp lịch sử mã với kiểm thử, review có chuyên môn và kiểm soát khi áp dụng.

## Những đối tượng cần phân biệt

| Đối tượng | Ý nghĩa trong quy trình IaC |
|---|---|
| Working tree | Các thay đổi đang có trong thư mục làm việc nhưng chưa được ghi vào commit |
| Commit | Một ảnh chụp nội dung repository tại một thời điểm, có mã định danh và thông điệp mô tả |
| Branch | Con trỏ tới một chuỗi commit, thường dùng để phát triển một thay đổi độc lập |
| Diff | Phần khác biệt giữa hai phiên bản, cho biết dòng nào được thêm, sửa hoặc xóa |
| Pull request / Merge request | Yêu cầu hợp nhất thay đổi từ nhánh nguồn vào nhánh đích, kèm thảo luận và kết quả kiểm tra |
| Reviewer | Người đánh giá tính đúng đắn, tác động và mức độ phù hợp của thay đổi |
| CI check | Tác vụ tự động xác minh mã, dependency, policy hoặc kế hoạch thay đổi |
| Approval | Sự chấp thuận theo quy tắc của repository hoặc tổ chức; không nhất thiết đồng nghĩa với apply |
| Deployment record | Bằng chứng cho biết commit hoặc plan nào đã được áp dụng, ở môi trường nào và bởi danh tính nào |

Một thay đổi thường bắt đầu trong working tree, được chia thành một hoặc nhiều commit, sau đó được đề xuất qua pull request. Khi đủ kiểm tra và phê duyệt, thay đổi được merge vào nhánh đích. Pipeline triển khai có thể tạo plan từ commit đã merge, yêu cầu phê duyệt môi trường rồi áp dụng. Mỗi bước có mục đích và bằng chứng riêng.

## Quy trình thay đổi từ nhánh đến hạ tầng

Một quy trình tham khảo:

```mermaid
flowchart TD
    A[Nhánh ổn định] --> B[Tạo nhánh công việc]
    B --> C[Sửa mã IaC và tạo commit]
    C --> D[Mở pull request]
    D --> E[CI: format, validate, test và policy]
    E --> F[Tạo plan và đính kèm kết quả an toàn]
    F --> G[Reviewer đánh giá diff và plan]
    G --> H{Đủ điều kiện hợp nhất?}
    H -- Chưa --> I[Phản hồi và cập nhật commit]
    I --> E
    H -- Đạt --> J[Merge vào nhánh ổn định]
    J --> K[Tạo plan cho môi trường đích]
    K --> L[Phê duyệt triển khai]
    L --> M[Apply đúng plan được duyệt]
    M --> N[Kiểm tra sau triển khai và lưu audit]
```

Các bước có thể được tổ chức khác nhau tùy nền tảng Git và CI/CD, nhưng cần giữ được mối liên hệ giữa commit, plan, phê duyệt và lần apply.

1. **Tạo nhánh:** bắt đầu từ phiên bản nhánh chính đã cập nhật. Đặt tên nhánh thể hiện mục đích hoặc mã công việc.
2. **Thực hiện thay đổi:** sửa mã, biến, module hoặc policy cần thiết. Giữ phạm vi thay đổi tập trung và không đưa bí mật vào repository.
3. **Kiểm tra cục bộ:** format, validate, kiểm tra dependency và tạo plan nếu môi trường phát triển cho phép.
4. **Commit:** ghi lại các phần thay đổi có ý nghĩa bằng thông điệp rõ ràng.
5. **Mở pull request:** mô tả lý do, phạm vi, ảnh hưởng, cách kiểm thử và các điểm cần reviewer chú ý.
6. **CI và review:** chạy kiểm tra tự động, tạo plan, yêu cầu reviewer phù hợp đánh giá cả mã lẫn tác động.
7. **Hợp nhất:** chỉ merge khi các điều kiện bắt buộc đã đạt và thay đổi được chấp thuận.
8. **Triển khai:** tạo hoặc xác nhận plan cho đúng môi trường, phê duyệt theo mức rủi ro rồi áp dụng.
9. **Xác minh:** kiểm tra tài nguyên và dịch vụ, lưu kết quả, liên kết lần triển khai với commit đã áp dụng.

Với thay đổi khẩn cấp, tổ chức có thể dùng quy trình rút gọn nhưng vẫn cần ghi nhận người thực hiện, lý do, phạm vi và việc cập nhật mã sau đó. Không nên để thay đổi khẩn cấp trở thành một nhánh cấu hình ngoài Git kéo dài không có chủ sở hữu.

## Thiết kế commit dễ review

Commit là đơn vị lịch sử cơ bản của Git. Một commit tốt giúp người đọc hiểu một thay đổi có mục đích gì và giới hạn ở đâu. Với IaC, commit nên tập trung vào một ý định có thể đánh giá, chẳng hạn thêm subnet, cập nhật policy cho một role hoặc nâng phiên bản module.

### Giữ commit nhỏ và có mục đích

Một commit lớn có thể đồng thời đổi mạng, IAM, image, module và cấu hình nhiều môi trường. Khi đó reviewer khó xác định thay đổi nào tạo ra rủi ro, và việc khôi phục một phần trở nên phức tạp.

Nên:

- Nhóm các thay đổi liên quan chặt chẽ vào cùng một commit.
- Tách thay đổi định dạng hàng loạt khỏi thay đổi hành vi khi có thể.
- Tách nâng cấp provider/module khỏi thay đổi tài nguyên nghiệp vụ nếu việc đó giúp review rõ hơn.
- Không đưa tệp sinh tự động, log, state hoặc thư mục cache vào commit trừ khi repository có lý do cụ thể.
- Tránh trộn sửa lỗi không liên quan vào cùng một commit chỉ vì chúng nằm trong cùng working tree.

Không phải mọi commit đều cần đúng một tệp hoặc một resource. Tiêu chí là người review có thể giải thích được mục đích của commit và đánh giá đầy đủ tác động của nó.

### Viết thông điệp commit có ý nghĩa

Thông điệp nên trả lời được thay đổi này làm gì và vì sao. Có thể dùng cấu trúc ngắn gồm phần tóm tắt và phần mô tả bổ sung.

Ví dụ:

```text
feat(network): add private subnet for application workers

Create a dedicated subnet in the application VPC and associate it
with the private route table. This isolates worker nodes from the
public ingress tier.
```

Một số quy ước thường gặp:

- Dùng động từ mô tả kết quả: `add`, `restrict`, `update`, `remove`, `pin`, `split`.
- Nêu thành phần hoặc phạm vi bị ảnh hưởng: `network`, `iam`, `state`, `module`, `production`.
- Giải thích lý do hoặc yêu cầu liên quan trong phần thân khi thay đổi có tác động lớn.
- Liên kết mã ticket hoặc incident nếu tổ chức sử dụng hệ thống theo dõi công việc.
- Không ghi thông tin nhạy cảm, token hoặc dữ liệu khách hàng vào thông điệp commit.

Quy ước như Conventional Commits có thể giúp tự động phân loại thay đổi và tạo changelog, nhưng nhóm cần thống nhất một chuẩn và áp dụng nhất quán.

### Kiểm tra nội dung trước khi commit

Các lệnh Git cơ bản:

```bash
git status --short
git diff
git diff --check
git diff --staged
git add modules/network/main.tf
git diff --staged
git commit -m "feat(network): add private application subnet"
```

`git status` cho biết tệp nào thay đổi; `git diff` xem thay đổi chưa stage; `git diff --staged` xem chính xác nội dung sẽ được commit. `git diff --check` phát hiện một số lỗi khoảng trắng. Trước khi commit, cần kiểm tra không có state, plan, credential hoặc file tạm ngoài ý muốn.

Nếu một tệp chứa cả thay đổi liên quan và không liên quan, có thể stage từng phần bằng `git add -p`. Tuy nhiên, không nên tạo commit thiếu các phần phụ thuộc cần thiết chỉ để giữ commit nhỏ; tính đầy đủ của thay đổi vẫn quan trọng.

## Branch và cách cô lập công việc

Branch giúp người phát triển thực hiện thay đổi mà không ảnh hưởng trực tiếp tới nhánh ổn định. Một quy trình đơn giản thường dùng nhánh ngắn hạn cho từng công việc và hợp nhất sớm sau khi review.

Ví dụ:

```bash
git switch main
git pull --ff-only
git switch -c feat/private-app-subnet

# Chỉnh sửa cấu hình và kiểm tra
git status --short
git add modules/network
git commit -m "feat(network): add private application subnet"
git push -u origin feat/private-app-subnet
```

Tên nhánh nên dễ tìm và phản ánh phạm vi, chẳng hạn `feat/`, `fix/`, `chore/` hoặc mã ticket. Nhánh sống quá lâu dễ lệch khỏi nhánh chính, tích lũy xung đột và khiến plan được tạo từ một trạng thái đã cũ.

Khi cập nhật nhánh từ main, cần chú ý state và môi trường mục tiêu. Một plan được tạo trước khi merge hoặc trước khi cập nhật dependency có thể không còn phản ánh đúng cấu hình cuối cùng. CI nên tạo lại plan khi commit hoặc đầu vào liên quan thay đổi.

Với các nhóm làm việc song song trên cùng một state, branch cô lập mã nguồn nhưng không tự cô lập state. Hai pull request có thể cùng tạo plan trên một state và đề xuất các thay đổi xung đột. Cần điều phối plan/apply theo state hoặc môi trường, dùng backend locking khi hỗ trợ và tạo lại plan sau khi thay đổi trước đó đã được áp dụng.

## Pull request là hồ sơ xem xét thay đổi

Pull request (PR) hoặc merge request (MR) tập hợp diff, thông điệp, thảo luận và kết quả kiểm tra trước khi thay đổi được hợp nhất. Với IaC, PR nên giúp reviewer trả lời bốn câu hỏi:

1. **Vì sao thay đổi?** Yêu cầu nghiệp vụ, sự cố, cải thiện bảo mật hoặc mục tiêu vận hành nào dẫn tới thay đổi?
2. **Thay đổi gì?** Tài nguyên, thuộc tính, module, môi trường và dependency nào bị ảnh hưởng?
3. **Tác động ra sao?** Plan có tạo, cập nhật, thay thế hoặc xóa tài nguyên nào? Có gián đoạn, thay đổi quyền hoặc tác động dữ liệu không?
4. **Đã xác minh thế nào?** Kiểm tra tự động, thử nghiệm, plan, phê duyệt và phương án khôi phục nào đã được thực hiện?

### Nội dung nên có trong mô tả PR

Một mô tả PR có chất lượng thường gồm:

- **Mục tiêu:** vấn đề hoặc yêu cầu mà thay đổi giải quyết.
- **Phạm vi:** module, resource, account/project, region và môi trường bị ảnh hưởng.
- **Thiết kế:** quyết định quan trọng và lý do chọn cách triển khai.
- **Kiểm tra:** lệnh hoặc job đã chạy, kết quả và giới hạn của kiểm tra.
- **Plan:** tóm tắt số lượng tài nguyên tạo, cập nhật, thay thế hoặc xóa; liên kết tới artifact được bảo vệ nếu cần.
- **Rủi ro:** gián đoạn, thay đổi quyền, thay đổi định tuyến, chi phí, dữ liệu hoặc tương thích.
- **Triển khai và phục hồi:** thứ tự apply, điều kiện phê duyệt, bước xác minh và phương án xử lý nếu thất bại.

Không cần lặp lại toàn bộ log CI trong phần mô tả. Hãy liên kết tới kết quả kiểm tra và tóm tắt những điều reviewer cần biết để ra quyết định.

### Ví dụ mô tả PR

```markdown
## Mục tiêu
Tách worker ứng dụng khỏi subnet public để giảm bề mặt truy cập trực tiếp.

## Thay đổi
- Thêm private subnet trong application VPC.
- Liên kết subnet với private route table.
- Cập nhật security group để chỉ nhận lưu lượng từ tầng ứng dụng được phép.

## Kiểm tra
- terraform fmt -check: PASS
- terraform validate: PASS
- Policy checks: PASS
- Terraform plan: 2 to add, 1 to change, 0 to destroy.

## Tác động và triển khai
- Tài nguyên mới nằm trong môi trường staging.
- Cần xác minh route và health check sau apply.
- Không thay đổi state của production.

## Phục hồi
Nếu kiểm tra kết nối thất bại, khôi phục route/security rule theo kế hoạch đã review
và xác minh lại luồng truy cập của worker.
```

Các con số plan và phương án trong ví dụ chỉ minh họa cấu trúc nội dung; PR thực tế phải lấy từ kết quả plan và thiết kế triển khai của thay đổi đó.

## Review mã IaC và review Terraform plan

Review mã và review plan là hai hoạt động bổ sung cho nhau. Diff cho biết người đề xuất đã sửa những dòng nào và ý định thể hiện trong mã. Plan cho biết công cụ dự kiến thay đổi tài nguyên thực tế như thế nào khi so sánh cấu hình với state và API.

### Review diff

Reviewer nên kiểm tra:

- Tên resource, module, biến và output có rõ ràng không.
- Thay đổi có đúng phạm vi môi trường và account không.
- Dependency có được biểu diễn bằng tham chiếu rõ ràng không.
- Có giá trị mặc định nguy hiểm, wildcard quyền hoặc rule mạng quá rộng không.
- Có thay đổi provider/module version hoặc lock file ngoài ý định không.
- Có đưa secret, state, plan hoặc file sinh tự động vào repository không.
- Có thay đổi cấu trúc state address hoặc module path cần migration không.
- Tài liệu, test và policy có được cập nhật cùng thay đổi không.

### Review plan

Với Terraform, plan thường hiển thị tài nguyên sẽ được tạo, cập nhật, thay thế hoặc xóa. Reviewer cần chú ý:

- **Create:** tài nguyên mới có đúng account, region, tên, network và quyền không?
- **Update in-place:** thuộc tính nào đổi, có ảnh hưởng dịch vụ hoặc bảo mật không?
- **Replace:** tại sao phải thay tài nguyên? Có cần bảo toàn địa chỉ IP, dữ liệu hoặc kết nối không?
- **Destroy:** tài nguyên nào bị xóa? Có dữ liệu bền vững, DNS, quyền hoặc dịch vụ phụ thuộc không?
- **Unknown values:** giá trị nào chỉ được biết khi apply và có ảnh hưởng tới quyết định review không?
- **Drift:** plan có phát hiện thay đổi ngoài mã cần điều tra không?
- **Scope:** có resource nào ngoài phạm vi PR xuất hiện do dependency hoặc state thay đổi không?

Một plan hợp lệ về cú pháp vẫn có thể gây ra tác động không mong muốn. Reviewer phải hiểu mục tiêu và môi trường đích, không chỉ nhìn tổng số resource thay đổi.

### Giữ plan gắn với commit được review

CI có thể tạo plan artifact cho một commit cụ thể, lưu cùng mã commit và metadata môi trường. Sau khi được review, pipeline triển khai nên áp dụng đúng plan đã được phê duyệt nếu plan vẫn hợp lệ. Nếu mã, state hoặc đầu vào thay đổi khiến plan cũ không còn dùng được, cần tạo plan mới và review lại.

Plan file và đầu ra `terraform show` có thể chứa thông tin nhạy cảm hoặc chi tiết hạ tầng. Không nên công khai plan trong log hoặc artifact mà mọi người đều có thể tải. Hãy dùng quyền truy cập giới hạn, thời gian lưu ngắn và chính sách bảo vệ artifact phù hợp.

## CI checks và điều kiện bắt buộc trước khi merge

CI giúp kiểm tra lặp lại một cách nhất quán. Một pipeline PR có thể gồm:

| Kiểm tra | Mục đích | Ví dụ |
|---|---|---|
| Format | Chuẩn hóa định dạng | `terraform fmt -check` |
| Validate | Kiểm tra cấu trúc cấu hình | `terraform validate` sau init phù hợp |
| Lint | Phát hiện lỗi và quy ước không phù hợp | TFLint hoặc công cụ lint tương ứng |
| Dependency | Xác nhận provider/module được khóa | Kiểm tra lock file và nguồn module |
| Unit/module tests | Kiểm tra hành vi module và contract | Terraform test hoặc test harness phù hợp |
| Security scan | Tìm cấu hình rủi ro và secret bị lộ | Scanner IaC, secret scanning |
| Policy as code | Kiểm tra quy tắc tổ chức | OPA/Conftest, Sentinel hoặc policy engine tương ứng |
| Plan | Hiển thị tác động dự kiến | `terraform plan` theo môi trường được chọn |

CI cần dùng phiên bản toolchain đã khóa và quyền tối thiểu. Với pull request từ fork hoặc nguồn không đáng tin cậy, không cấp credential production hay quyền ghi state. Có thể chạy các kiểm tra tĩnh không cần credential trước, sau đó chỉ tạo plan có quyền đọc cần thiết trong một workflow được bảo vệ.

Điều kiện merge thường gồm:

- Tất cả check bắt buộc đạt.
- Có số lượng reviewer phù hợp và không còn yêu cầu thay đổi chưa xử lý.
- Chủ sở hữu của khu vực nhạy cảm đã phê duyệt.
- Nhánh đã cập nhật theo quy tắc repository.
- Không có thay đổi mới sau lần review cuối chưa được xem xét.
- Plan được tạo từ commit và đầu vào phù hợp, không có hành động ngoài dự kiến.

Không nên đặt điều kiện chỉ dựa trên trạng thái “CI xanh”. Một job có thể bỏ qua môi trường thực tế, không có quyền đọc đủ thuộc tính hoặc không kiểm tra được một loại resource. Reviewer cần biết kiểm tra nào đã chạy và giới hạn của nó.

## Bảo vệ nhánh, reviewer và quyền sở hữu

Branch protection hoặc ruleset có thể yêu cầu pull request, review bắt buộc, status checks, lịch sử commit hợp lệ và hạn chế force push hoặc xóa nhánh chính. Những quy tắc này giúp nhánh ổn định chỉ nhận thay đổi đã qua quy trình.

Với IaC, nên xác định chủ sở hữu theo vùng trách nhiệm:

- Nhóm mạng review VPC/VNet, subnet, route, DNS và firewall.
- Nhóm bảo mật review IAM, policy, key, secret integration và trust relationship.
- Nhóm nền tảng review cluster, compute, storage và module nền tảng.
- Nhóm dịch vụ review tài nguyên thuộc ứng dụng và biến cấu hình môi trường.

Tệp `CODEOWNERS` có thể gắn reviewer mặc định cho các đường dẫn. Ví dụ:

```text
modules/network/       @platform-network
modules/iam/           @security-engineering
environments/production/ @platform-operations
```

Đây là cú pháp minh họa theo nền tảng hỗ trợ CODEOWNERS. Cần kiểm tra quy tắc cụ thể của nền tảng Git đang dùng, đặc biệt cách xử lý team name, đường dẫn và phê duyệt bắt buộc.

Reviewer cần có đủ bối cảnh và chuyên môn để đánh giá tác động. Việc một người bấm approve không thay thế trách nhiệm của chủ sở hữu tài nguyên. Với thay đổi rủi ro cao, có thể yêu cầu hai người hoặc hai nhóm độc lập phê duyệt.

## Approval, merge và apply là các mốc khác nhau

Trong một quy trình được kiểm soát, cần phân biệt:

- **Review approval:** người xem xét xác nhận thay đổi mã có thể được hợp nhất theo quy tắc repository.
- **Merge:** commit được đưa vào nhánh đích, tạo phiên bản cấu hình mới của nguồn sự thật.
- **Deployment approval:** người có thẩm quyền cho phép thay đổi tác động lên một môi trường cụ thể.
- **Apply:** công cụ thực thi kế hoạch thay đổi lên hạ tầng.
- **Post-deployment verification:** kiểm tra trạng thái tài nguyên và dịch vụ sau khi apply.

Với staging, tổ chức có thể cho phép tự động apply sau khi merge nếu rủi ro thấp và kiểm tra đầy đủ. Với production, có thể yêu cầu phê duyệt môi trường riêng. Một PR được approve không có nghĩa là mọi môi trường được phép triển khai tự động.

Pipeline nên xác minh đúng commit, backend/state, account/project, region và workspace trước khi apply. Danh tính dùng để apply cần có quyền giới hạn và chỉ được cấp trong job đã được bảo vệ. Log triển khai nên ghi commit, plan identifier hoặc hash phù hợp, môi trường, người phê duyệt, danh tính thực thi và kết quả.

## Quản lý bí mật trong Git và quy trình review

Mã IaC thường tham chiếu credential, mật khẩu, token, private key hoặc secret của dịch vụ. Không commit các giá trị này vào repository, kể cả trong ví dụ, tệp `.tfvars`, inventory hoặc mô tả PR.

Các biện pháp cần áp dụng:

- Lưu bí mật trong secret manager hoặc hệ thống cấp phát credential được tổ chức phê duyệt.
- Dùng workload identity hoặc credential ngắn hạn khi nền tảng hỗ trợ.
- Chỉ truyền secret vào job cần sử dụng và giới hạn quyền đọc theo môi trường.
- Bật secret scanning trên repository và kiểm tra cả diff trước khi merge.
- Không in giá trị nhạy cảm trong CI log, plan summary, output hoặc bình luận PR.
- Bảo vệ state và plan artifact vì chúng có thể chứa dữ liệu nhạy cảm dù mã nguồn không chứa secret.
- Nếu secret bị commit, thu hồi hoặc xoay vòng ngay; xóa dòng khỏi commit mới không làm bí mật biến mất khỏi lịch sử Git.

Một biến Terraform được đánh dấu `sensitive` giúp hạn chế hiển thị giá trị ở một số đầu ra, nhưng không bảo đảm giá trị không nằm trong state hoặc plan. Reviewer và pipeline cần áp dụng bảo vệ cho artifact tương ứng.

## Xử lý xung đột và thay đổi đồng thời

Hai pull request có thể thay đổi cùng một module hoặc cùng một state. Git có thể báo merge conflict ở tệp, nhưng hai thay đổi cũng có thể hợp nhất sạch về mặt văn bản mà vẫn xung đột về mặt hạ tầng.

Ví dụ, PR A tăng CIDR subnet, PR B thêm subnet mới dựa trên dải địa chỉ cũ. Nếu cả hai cùng được merge mà không review lại, cấu hình có thể chồng lấn hoặc plan có thể thay đổi đáng kể.

Để giảm rủi ro:

- Giữ nhánh ngắn hạn và cập nhật thường xuyên từ nhánh chính.
- Dùng CODEOWNERS hoặc nhóm chủ sở hữu để phối hợp thay đổi trên module dùng chung.
- Tạo plan lại sau khi merge hoặc khi state thay đổi.
- Dùng backend locking khi hỗ trợ và giới hạn một lần apply trên cùng state tại một thời điểm.
- Không áp dụng hai plan độc lập cùng lúc lên cùng state.
- Xác định thứ tự triển khai khi các stack có dependency xuyên nhau.
- Khi có conflict về ý nghĩa, yêu cầu tác giả điều chỉnh cấu hình và tạo plan mới thay vì chỉ giải quyết conflict văn bản.

Locking state giúp ngăn một số thao tác ghi đồng thời, nhưng không giải quyết mọi xung đột giữa PR hoặc mọi thay đổi ở nhiều state khác nhau. Việc điều phối vẫn cần được thiết kế trong CI/CD.

## Rollback, revert và phục hồi hạ tầng

Git cho phép revert một commit để tạo commit mới đảo ngược thay đổi mã. Tuy nhiên, revert mã không tự động khôi phục hạ tầng về trạng thái trước đó. Pipeline cần tạo plan từ mã sau revert, review và apply kế hoạch phù hợp.

Không phải mọi thay đổi hạ tầng đều có thể đảo ngược an toàn:

- Xóa volume hoặc database có thể làm mất dữ liệu.
- Thay thế địa chỉ IP hoặc endpoint có thể làm gián đoạn client.
- Thay đổi schema hoặc dữ liệu có thể không tương thích với phiên bản ứng dụng trước.
- Thay đổi quyền có thể làm pipeline hoặc dịch vụ mất khả năng truy cập.
- Thay đổi network route có thể cắt kết nối tới chính runner đang triển khai.

Vì vậy, PR có rủi ro cao cần nêu phương án phục hồi cụ thể: backup, snapshot, chuyển tiếp dữ liệu, giữ tài nguyên cũ trong giai đoạn chuyển đổi, hoặc kế hoạch khôi phục thủ công. Không dùng từ “rollback” chung chung nếu chưa xác định được thao tác có thể đảo ngược và giới hạn của nó.

Khi sự cố xảy ra, hãy giữ lại commit, plan, log, trạng thái state và kết quả sau apply để điều tra. Nếu phải sửa trực tiếp trên hạ tầng để khôi phục dịch vụ, cần cập nhật mã IaC tương ứng sau khi ổn định để tránh drift kéo dài.

## Ví dụ: review thay đổi quyền truy cập cloud

Giả sử nhóm cần cho phép một workload đọc object trong một bucket. Thay đổi IaC cập nhật policy IAM. Một PR tốt cần làm rõ:

1. Workload nào cần quyền và mục đích sử dụng là gì?
2. Bucket và prefix nào nằm trong phạm vi truy cập?
3. Chỉ cần `GetObject` hay còn cần liệt kê bucket hoặc ghi dữ liệu?
4. Danh tính workload nào sẽ nhận policy và môi trường nào bị ảnh hưởng?
5. Plan có sửa policy hiện có, tạo policy mới hay thay thế role không?
6. Có policy condition, encryption requirement hoặc giới hạn nguồn truy cập nào cần giữ?
7. Sau apply, kiểm tra quyền thành công và kiểm tra rằng truy cập ngoài phạm vi vẫn bị từ chối như mong muốn bằng cách nào?

Reviewer bảo mật đánh giá nguyên tắc quyền tối thiểu; reviewer nền tảng xác nhận danh tính và dependency; CI chạy lint, policy checks và plan. Sau khi merge, pipeline production yêu cầu phê duyệt riêng, áp dụng đúng plan và chạy kiểm tra quyền sau triển khai.

Ví dụ này cho thấy review IaC cần đọc cả ý nghĩa bảo mật lẫn hành động mà công cụ dự kiến thực hiện. Một diff chỉ thêm vài dòng JSON có thể mở rộng quyền truy cập đáng kể.

## Mẫu checklist cho reviewer

Trước khi approve một PR IaC, reviewer có thể kiểm tra:

**Mục tiêu và phạm vi**

- Mục tiêu thay đổi được giải thích rõ.
- Đúng module, account, project, region và môi trường.
- Các nhóm sở hữu tài nguyên liên quan đã được yêu cầu review.

**Chất lượng mã**

- Tên resource, biến, module và output rõ ràng.
- Dependency được khai báo và không tạo vòng phụ thuộc ngoài ý muốn.
- Provider/module version và lock file được quản lý.
- Không có secret, state, plan hoặc tệp sinh tự động bị commit nhầm.

**Tác động hạ tầng**

- Plan được tạo từ commit và đầu vào phù hợp.
- Không có thao tác destroy/replace ngoài dự kiến.
- Thay đổi mạng, IAM, dữ liệu, chi phí và tính sẵn sàng đã được đánh giá.
- Configuration drift hoặc thay đổi ngoài mã đã được điều tra.

**Kiểm tra và triển khai**

- CI checks bắt buộc đạt và giới hạn của chúng đã rõ.
- Có kiểm thử sau apply và tiêu chí xác nhận thành công.
- Có phê duyệt môi trường theo mức rủi ro.
- Plan artifact, state và credential được bảo vệ.
- Có phương án phục hồi phù hợp với khả năng đảo ngược của thay đổi.

## Những lỗi thường gặp

- **Commit quá nhiều mục đích:** reviewer khó nhận diện rủi ro và không thể tách phần cần sửa. Chia commit theo ý định có liên quan.
- **Thông điệp commit không mô tả nội dung:** lịch sử khó tìm và khó dùng khi điều tra. Ghi hành động và lý do cụ thể.
- **PR chỉ ghi “update infrastructure”:** thiếu mục tiêu, phạm vi và tác động. Cung cấp mô tả và kết quả kiểm tra.
- **Chỉ review diff, bỏ qua plan:** thay đổi mã nhỏ có thể dẫn đến replace hoặc destroy tài nguyên quan trọng. Đánh giá plan cùng diff.
- **Dùng plan từ commit cũ:** plan không còn đại diện cho mã hoặc state hiện tại. Tạo lại và review khi đầu vào thay đổi.
- **Cho rằng approve đồng nghĩa apply:** review mã và phê duyệt triển khai là hai mốc khác nhau. Áp dụng kiểm soát môi trường phù hợp.
- **Cấp credential production cho mọi PR:** mã không đáng tin cậy có thể sử dụng quyền vượt quá nhu cầu. Tách job và danh tính theo mức tin cậy.
- **Để nhiều pipeline apply cùng state:** có thể tạo xung đột hoặc kết quả không dự đoán. Dùng locking và điều phối triển khai.
- **Tin rằng revert Git sẽ tự rollback hạ tầng:** revert chỉ thay đổi mã. Cần plan, apply và xác minh trạng thái thực tế.
- **Bỏ qua thay đổi khẩn cấp ngoài Git:** drift có thể tồn tại lâu và bị lần apply sau ghi đè. Ghi nhận và cập nhật mã sau khi xử lý sự cố.

## Kết luận

Commit và yêu cầu xem xét tạo ra một quy trình có thể truy vết cho mọi thay đổi IaC. Commit ghi nhận mục đích và nội dung; branch cô lập công việc; pull request tập hợp diff, plan, kiểm tra và thảo luận; reviewer đánh giá tính đúng đắn và tác động; CI xác minh các điều kiện; pipeline triển khai áp dụng phiên bản đã được chấp thuận và lưu bằng chứng.

Để quy trình đáng tin cậy, nhóm cần giữ thay đổi tập trung, viết mô tả rõ ràng, review cả mã lẫn plan, bảo vệ bí mật và artifact, phân quyền reviewer, điều phối các lần apply cùng state và chuẩn bị phương án phục hồi thực tế. Khi những bước này được áp dụng nhất quán, cấu hình hạ tầng trở thành tài sản có lịch sử, có trách nhiệm sở hữu và có thể kiểm soát qua vòng đời thay đổi.
