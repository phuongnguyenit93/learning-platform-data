# Phát hiện cấu hình mới hơn và xử lý kết quả kiểm tra đã hết hiệu lực

Trong quy trình CI/CD cho Infrastructure as Code (IaC), việc một lần kiểm tra trả về thành công chưa đủ để cho phép triển khai. Trong lúc pipeline đang chạy, pull request có thể nhận commit mới, nhánh gốc có thể thay đổi, module hoặc policy có thể được cập nhật, và một pipeline khác có thể thay đổi state hoặc hạ tầng đích. Khi đó, kết quả kiểm tra cũ không còn chứng minh rằng cấu hình hiện tại an toàn để áp dụng.

Kết quả kiểm tra chỉ có giá trị đối với đúng phiên bản mã, đầu vào, công cụ, chính sách và môi trường mà nó đã đánh giá. Nếu một trong những yếu tố quan trọng thay đổi, pipeline cần xác định kết quả nào đã hết hiệu lực, chạy lại các bước cần thiết và chỉ cho phép apply khi bằng chứng mới gắn với đúng cấu hình đang được phê duyệt.

## 1. Vì sao kết quả CI/CD có thể hết hiệu lực?

Pipeline thường chạy bất đồng bộ. Một job có thể mất vài phút hoặc lâu hơn để tải dependency, validate, test, tạo Terraform plan và chờ reviewer. Trong khoảng thời gian đó, trạng thái của repository hoặc hạ tầng có thể thay đổi.

Ví dụ:

1. Pull request ở commit `A` bắt đầu chạy format, test, policy và Terraform plan.
2. Các job hoàn tất và báo thành công.
3. Kỹ sư đẩy commit `B` lên cùng pull request, sửa security group và thay đổi module.
4. Kết quả màu xanh từ commit `A` vẫn xuất hiện trong giao diện hoặc artifact cũ còn được lưu.
5. Nếu quy trình chỉ kiểm tra rằng pull request từng có một lần chạy thành công, commit `B` có thể được merge hoặc apply mà chưa được kiểm tra.

Đây là lỗi về tính mới của bằng chứng (freshness). Nó có thể xảy ra với test, policy scan, plan, phê duyệt, kết quả security scanning và cả kết quả kiểm tra drift.

## 2. Xác định chính xác cấu hình đã được kiểm tra

Không nên nhận diện cấu hình chỉ bằng tên nhánh như `main`, `develop` hoặc `feature/network`. Tên nhánh là tham chiếu có thể di chuyển; commit SHA mới xác định nội dung mã cụ thể.

Một lần chạy IaC nên gắn với metadata tối thiểu:

| Thành phần | Thông tin cần nhận diện | Vì sao quan trọng? |
|---|---|---|
| Mã nguồn | Repository, commit SHA, tree hoặc source revision | Xác định chính xác nội dung được kiểm tra |
| Pull request | ID, head SHA, base SHA hoặc merge commit | Xác định thay đổi và nền so sánh |
| Dependency | Module version/ref, provider lockfile, dependency checksum | Dependency thay đổi có thể làm thay đổi kết quả |
| Toolchain | Terraform CLI, runner/container image, phiên bản công cụ test | Kết quả có thể khác giữa các phiên bản |
| Policy | Phiên bản policy bundle và rule set | Quy tắc đánh giá có thể được cập nhật độc lập |
| Đầu vào | Environment, workspace, region, biến không nhạy cảm hoặc fingerprint của đầu vào | Cùng mã nhưng giá trị khác có thể tạo plan khác |
| Đích triển khai | Account/project, root module, backend/state reference | Tránh dùng nhầm kết quả giữa các môi trường |
| Lần chạy | Pipeline run ID, job ID, thời điểm và actor | Liên kết log, artifact và phê duyệt |

Không ghi giá trị bí mật vào manifest để nhận diện đầu vào. Có thể lưu phiên bản cấu hình hoặc fingerprint được tạo theo cơ chế phù hợp, nhưng phải tránh tạo fingerprint dễ suy đoán cho secret có entropy thấp. Thông thường, ghi tên nguồn secret, phiên bản secret hoặc ID tham chiếu đã được bảo vệ là đủ.

## 3. Phát hiện commit mới hơn

Khi một job bắt đầu, pipeline cần ghi lại commit mà nó đang kiểm tra. Trước khi đánh dấu kết quả còn hiệu lực hoặc cho phép bước tiếp theo, pipeline so sánh revision đó với revision hiện tại của pull request hoặc nhánh triển khai.

Quy tắc cơ bản:

- Nếu SHA đang kiểm tra bằng SHA hiện tại của pull request, kết quả có thể tiếp tục được xem xét, với điều kiện các đầu vào và môi trường khác cũng không đổi.
- Nếu SHA hiện tại khác SHA đã kiểm tra, lần chạy cũ đã lỗi thời đối với cấu hình mới.
- Nếu base branch thay đổi và quy trình yêu cầu đánh giá trên merge result mới, cần tạo lại merge commit hoặc chạy lại checks theo cơ chế của nền tảng.
- Nếu pull request đã đóng, bị thay thế hoặc chuyển sang trạng thái không còn triển khai, không tiếp tục dùng artifact cũ.

Ví dụ kiểm tra commit trong một job shell:

```bash
CHECKED_SHA="${CHECKED_SHA:?missing checked revision}"
CURRENT_SHA="$(git rev-parse HEAD)"

if [ "$CHECKED_SHA" != "$CURRENT_SHA" ]; then
  echo "Source revision changed; checks are stale."
  exit 20
fi
```

Ví dụ này chỉ so sánh checkout hiện tại với revision mà job được yêu cầu kiểm tra. Trong CI thực tế, `CHECKED_SHA` phải được lấy từ event hoặc manifest của run ban đầu; không được tự gán lại nó bằng SHA mới ngay trước phép so sánh vì như vậy sẽ che mất việc revision đã thay đổi.

Với pull request, cần xác định pipeline đang kiểm tra head commit hay merge commit tạm thời. Nếu chính sách yêu cầu xác nhận khả năng merge với base hiện tại, kết quả trên head commit cũ có thể chưa đủ. Khi base branch nhận thay đổi mới, merge result có thể thay đổi dù pull request không có commit mới.

## 4. Kiểm tra phải gắn với đúng revision trong cơ chế review

Branch protection hoặc quy tắc merge nên yêu cầu các check bắt buộc áp dụng cho commit hiện tại. Không nên chấp nhận một trạng thái thành công của commit cũ chỉ vì cùng tên check hoặc cùng pull request.

Các kiểm soát hữu ích:

- Bắt buộc check chạy trên revision mới nhất trước khi merge.
- Khi head hoặc merge result thay đổi, các check cần thiết phải chạy lại hoặc được đánh dấu pending/stale.
- Chỉ cho phép merge khi các check bắt buộc của đúng revision đạt yêu cầu.
- Dùng merge queue hoặc cơ chế kiểm tra merge result nếu nhiều pull request có thể thay đổi base branch đồng thời.
- Hủy hoặc đánh dấu obsolete các job cũ khi có push mới, nếu nền tảng CI hỗ trợ.
- Bảo đảm job apply không dùng kết quả check chỉ liên kết với pull request ID mà thiếu commit SHA.

Một giao diện hiển thị dấu tick màu xanh không phải bằng chứng đủ nếu không biết check đó thuộc commit nào. Hệ thống cần lưu revision và run ID cùng trạng thái.

## 5. Kết quả test, scan và policy cũng có thể stale

Không chỉ Terraform plan mới hết hiệu lực. Mọi kết quả kiểm tra đều gắn với tập đầu vào cụ thể.

| Kết quả | Có thể hết hiệu lực khi | Hành động thường cần làm |
|---|---|---|
| Format và validate | Mã nguồn hoặc phiên bản CLI thay đổi | Chạy lại trên revision mới |
| Unit/module test | Mã, fixture, module hoặc dependency thay đổi | Chạy lại test bị ảnh hưởng hoặc toàn bộ bộ test bắt buộc |
| Security scan | Mã, dependency, scanner database hoặc rule set thay đổi | Quét lại theo chính sách cập nhật |
| Policy check | Plan, policy bundle hoặc đầu vào đánh giá thay đổi | Đánh giá lại đúng plan và policy version |
| Terraform plan | Mã, biến, module, provider, state hoặc đích triển khai thay đổi | Tạo plan mới và review lại |
| Approval | Plan, commit, môi trường hoặc phạm vi tác động thay đổi | Yêu cầu phê duyệt lại |
| Drift check | Hạ tầng hoặc state thay đổi sau lần đọc | Refresh/plan lại trước quyết định apply |

Cache có thể giúp giảm thời gian pipeline, nhưng cache không được làm mất liên hệ giữa kết quả và đầu vào. Nếu không thể chứng minh cache key bao phủ mọi yếu tố ảnh hưởng đến kết quả, nên chạy lại bước kiểm tra thay vì tái sử dụng kết quả không chắc chắn.

## 6. Nhận diện Terraform Plan đã hết hiệu lực

Terraform plan là kết quả tính toán dựa trên cấu hình, state và dữ liệu provider tại thời điểm lập kế hoạch. Khi cần lưu kế hoạch để reviewer xem và apply sau, có thể tạo saved plan:

```bash
terraform plan -out=change.tfplan
terraform show change.tfplan
```

Saved plan phải được gắn với commit SHA, môi trường, root module, workspace, state scope, phiên bản Terraform/provider và bộ đầu vào đã sử dụng. Không được dùng một plan của dev cho staging hoặc production chỉ vì mã nguồn giống nhau.

Terraform có kiểm tra tính hợp lệ của saved plan đối với state. Nếu state đã được cập nhật sau khi plan được tạo, Terraform thường từ chối apply saved plan vì plan đã stale. Đây là bảo vệ quan trọng trước việc áp dụng kế hoạch dựa trên một state snapshot cũ.

Tuy nhiên, cần phân biệt thay đổi state với thay đổi trực tiếp trên hạ tầng:

- Nếu một lần apply khác cập nhật cùng state, saved plan cũ thường bị phát hiện là stale và không thể áp dụng.
- Nếu tài nguyên bị thay đổi trực tiếp trên cloud nhưng state chưa được cập nhật, saved plan không nhất thiết tự phát hiện mọi drift phát sinh sau thời điểm lập plan.
- Nếu cấu hình, biến, module hoặc policy mới hơn được đẩy lên sau khi tạo plan, plan cũ vẫn đại diện cho revision cũ và không thể chứng minh revision mới đã được kiểm tra.

Vì vậy, ngoài kiểm tra stale của Terraform, pipeline cần kiểm tra lại revision và ngữ cảnh triển khai. Với thay đổi có rủi ro cao hoặc plan đã chờ lâu, cần chạy refresh/plan mới để đánh giá trạng thái đích hiện tại.

## 7. Khi nào phải tạo plan mới?

Không có một thời hạn hết hạn cố định do Terraform tự áp dụng cho mọi saved plan. Tổ chức cần đặt chính sách freshness phù hợp với mức rủi ro, thời gian chờ phê duyệt và tốc độ thay đổi hạ tầng.

Nên tạo plan mới khi có một trong các điều kiện:

1. Commit hoặc merge result thay đổi.
2. Tệp biến, biến môi trường không nhạy cảm hoặc nguồn cấu hình thay đổi.
3. Module, provider, lockfile, Terraform CLI hoặc runner image thay đổi.
4. Policy bundle hoặc yêu cầu tuân thủ thay đổi.
5. State bị cập nhật bởi một lần chạy khác.
6. Có dấu hiệu hạ tầng đích đã thay đổi sau lần refresh.
7. Plan vượt quá thời hạn freshness do tổ chức quy định.
8. Môi trường, account, region, workspace hoặc backend không còn khớp manifest.
9. Plan artifact bị thiếu metadata, checksum không khớp hoặc nguồn gốc không xác minh được.

Plan mới cần được tạo trong đúng ngữ cảnh, lưu thành artifact mới và review lại. Không sửa nội dung plan cũ hoặc đổi metadata để làm cho nó trông như được tạo từ revision mới.

## 8. Ràng buộc approval với đúng plan

Phê duyệt chỉ có ý nghĩa nếu reviewer biết chính xác thay đổi nào được chấp thuận. Nếu plan thay đổi sau khi phê duyệt, quyết định cũ không tự động áp dụng cho plan mới.

Một approval record nên liên kết với:

- Commit SHA và pull request hoặc change request.
- Plan artifact ID và checksum.
- Môi trường, account/project và state scope.
- Tóm tắt resource được tạo, cập nhật, thay thế và xóa.
- Policy bundle version và kết quả kiểm tra bắt buộc.
- Người phê duyệt, thời gian và quyết định.

Nếu có commit mới, plan mới hoặc thay đổi đáng kể trong phạm vi triển khai, cần yêu cầu review lại. Một số tổ chức có thể cho phép phê duyệt lại tự động đối với thay đổi không ảnh hưởng phạm vi, nhưng quy tắc đó phải được xác định rõ và có bằng chứng; không nên suy đoán từ việc chỉ có một vài dòng mã thay đổi.

## 9. Tránh race condition giữa plan và apply

Một race condition có thể xảy ra khi hai pipeline cùng triển khai một state hoặc khi môi trường thay đổi sau lúc tạo plan nhưng trước lúc apply.

Ví dụ:

1. Pipeline A tạo plan dựa trên state serial hiện tại.
2. Pipeline B apply thay đổi khác và cập nhật state.
3. Pipeline A tiếp tục apply saved plan cũ.
4. Terraform phát hiện state đã thay đổi và thường từ chối plan cũ.

Đây là lý do cần state locking và kiểm soát concurrency. Tuy nhiên, state lock thường bảo vệ thao tác đang đọc/ghi state trong một lệnh; nó không tự giữ khóa xuyên suốt thời gian chờ reviewer giữa plan và apply.

Các biện pháp:

- Dùng concurrency group theo state scope hoặc môi trường để tuần tự hóa các job apply.
- Bật cơ chế state locking của backend.
- Trước apply, xác minh commit, plan artifact, checksum, approval và target vẫn khớp.
- Nếu state thay đổi hoặc Terraform báo saved plan stale, tạo plan mới và review lại.
- Nếu có thay đổi ngoài Terraform, chạy refresh/plan mới để phát hiện drift trước khi apply.
- Hạn chế thời gian giữa plan, approval và apply; áp dụng TTL cho artifact theo chính sách.

Không nên force-unlock hoặc bỏ qua lỗi stale plan để ép triển khai. Những lỗi này có thể đang bảo vệ state và hạ tầng khỏi hai lần chạy không nhất quán.

## 10. Một pipeline xử lý kết quả cũ như thế nào?

Luồng khái quát có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Nhận sự kiện commit hoặc pull request] --> B[Ghi revision và context fingerprint]
    B --> C[Format, validate, test, scan và policy]
    C --> D[Tạo Terraform plan]
    D --> E[Lưu plan và manifest có checksum]
    E --> F[Review và approval]
    F --> G{Revision và context còn mới?}
    G -->|Không| H[Đánh dấu stale, hủy apply]
    H --> I[Chạy lại checks và tạo plan mới]
    I --> E
    G -->|Có| J{Plan, approval và target khớp?}
    J -->|Không| H
    J -->|Có| K[Apply đúng saved plan]
    K --> L[Xác minh sau triển khai]
```

Điểm kiểm tra freshness cần nằm ngay trước apply, vì commit hoặc state có thể thay đổi trong lúc chờ phê duyệt. Nếu pipeline có một bước xác nhận revision ở đầu job apply nhưng sau đó còn thời gian chờ dài hoặc có bước phụ thuộc khác, cần xác định thời điểm kiểm tra cuối cùng đủ gần với apply.

## 11. Ví dụ manifest cho một lần kiểm tra

Manifest có cấu trúc giúp pipeline và reviewer xác định kết quả được tạo từ đâu. Ví dụ dưới đây là dữ liệu minh họa:

```yaml
run_id: "iac-prod-2026-12-02-0081"
source:
  repository: "platform/infrastructure"
  commit_sha: "0123456789abcdef0123456789abcdef01234567"
  pull_request: 581
  base_sha: "abcdef0123456789abcdef0123456789abcdef01"
target:
  environment: "production"
  root_module: "environments/production"
  state_reference: "production/application"
toolchain:
  terraform_version: "1.9.8"
  lockfile_sha256: "example-lockfile-digest"
  policy_bundle_version: "2026.12.1"
plan:
  artifact: "restricted://plans/run-0081/change.tfplan"
  sha256: "example-plan-digest"
  created_at: "2026-12-02T08:20:00Z"
approval:
  plan_sha256: "example-plan-digest"
  approved_by: "release-reviewer"
  approved_at: "2026-12-02T08:31:00Z"
```

Trong hệ thống thật, phiên bản Terraform, checksum và thời gian phải lấy trực tiếp từ lần chạy. Không lưu credential hoặc giá trị biến nhạy cảm vào manifest. `state_reference` nên là định danh được bảo vệ, không chứa token hay đường dẫn có thông tin xác thực.

Trước apply, pipeline xác minh manifest với sự kiện hiện tại:

- Commit SHA vẫn là revision được phê duyệt.
- Base/merge result vẫn đáp ứng yêu cầu review.
- Plan artifact tồn tại và checksum khớp.
- Approval tham chiếu đúng plan checksum và target.
- Phiên bản toolchain, policy và đầu vào không thay đổi ngoài phạm vi đã đánh giá.
- State chưa bị cập nhật theo cách làm plan mất hiệu lực.

## 12. Phân biệt các trạng thái kết quả

Không nên gộp mọi tình huống thành pass/fail. Pipeline cần phân biệt:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Passed and current | Checks thành công trên revision và context hiện tại | Có thể chuyển bước nếu các gate khác đạt |
| Passed but stale | Checks từng thành công nhưng revision hoặc đầu vào đã đổi | Không dùng để merge/apply; chạy lại bước cần thiết |
| Failed | Một kiểm tra phát hiện lỗi hoặc vi phạm | Sửa nguyên nhân rồi chạy lại |
| Canceled/superseded | Job bị hủy hoặc bị thay thế bởi run mới | Không coi là pass; dùng run mới nhất |
| Incomplete/unknown | Job lỗi hạ tầng, thiếu quyền, timeout hoặc thiếu artifact | Điều tra và chạy lại; không suy diễn thành pass |
| Approval expired | Phê duyệt đã quá TTL hoặc plan/context đổi | Yêu cầu phê duyệt lại |

Đặc biệt, `canceled`, `skipped`, `timed out` hoặc `not run` không tương đương `passed`. Nếu một bước bắt buộc không hoàn tất, pipeline phải chặn merge hoặc apply theo chính sách.

## 13. Cache và tái sử dụng kết quả kiểm tra

Cache có thể rút ngắn CI, nhưng chỉ an toàn khi cache key bao phủ các yếu tố ảnh hưởng đến kết quả. Một cache key chỉ dựa vào tên nhánh hoặc tên thư mục không đủ nếu mã nguồn, dependency hoặc policy có thể thay đổi.

Đối với IaC, cache hoặc kết quả tái sử dụng cần xem xét:

- Commit hoặc hash của các tệp cấu hình liên quan.
- Provider lockfile và phiên bản module.
- Phiên bản Terraform và runner image.
- Tệp biến không nhạy cảm và các tham số môi trường.
- Phiên bản policy, scanner database hoặc test fixture.
- Target environment và phạm vi state.

Không cache state như một artifact thông thường để dùng chung giữa các job. State cần được lấy từ backend có cơ chế khóa và phân quyền. Cũng không tái sử dụng saved plan chỉ vì cache hit; plan cần được kiểm tra freshness và ngữ cảnh độc lập.

Nếu khó xác định đầy đủ cache key, ưu tiên chạy lại bước kiểm tra bắt buộc. Chi phí của một lần chạy thêm thường thấp hơn rủi ro áp dụng hạ tầng từ bằng chứng không còn đúng.

## 14. Xử lý thay đổi trong lúc đang triển khai

Commit mới có thể xuất hiện trong lúc pipeline cũ đang apply. Cách xử lý phụ thuộc giai đoạn:

- **Trước plan:** hủy run cũ hoặc để nó hoàn tất kiểm tra nhưng đánh dấu superseded; tạo run mới trên revision hiện tại.
- **Sau plan, trước approval:** đánh dấu plan cũ stale và tạo plan mới.
- **Sau approval, trước apply:** xác minh lại revision, plan digest và target; nếu bất kỳ yếu tố nào đổi, yêu cầu plan và approval mới.
- **Trong lúc apply:** không tự ý kill tiến trình chỉ vì có commit mới. Xác định thao tác đã gửi đến API và trạng thái tài nguyên; để job hoàn tất hoặc hủy theo quy trình an toàn, sau đó tạo plan mới trên state hiện tại.
- **Sau apply:** commit mới cần một chu kỳ kiểm tra và plan riêng; không dùng kết quả trước đó để chứng minh commit mới đã được kiểm tra.

Việc hủy job giữa lúc provider đang tạo hoặc cập nhật tài nguyên có thể để lại thao tác bất đồng bộ đang chạy. Sau hủy hoặc timeout, cần kiểm tra state và hệ thống đích trước khi tiếp tục.

## 15. Tình huống thực tế

Một pull request thay đổi cấu hình database production. Pipeline chạy trên commit `A`, kiểm tra policy, tạo plan và yêu cầu phê duyệt. Reviewer xác nhận plan không thay đổi subnet và chỉ nâng dung lượng lưu trữ.

Trong lúc chờ approval, kỹ sư đẩy commit `B` để thay đổi security group và bật thêm một tham số backup. Kết quả policy và plan của commit `A` vẫn đang hiển thị thành công. Nếu pipeline không kiểm tra revision, reviewer có thể vô tình phê duyệt thay đổi mới dựa trên plan cũ.

Quy trình đúng phát hiện head SHA hiện tại là `B`, khác SHA `A` trong manifest. Pipeline đánh dấu run cũ là superseded, không cho apply artifact cũ và chạy lại format, test, policy cùng plan trên `B`. Reviewer xem plan mới, xác nhận thay đổi security group và backup, rồi phê duyệt đúng plan checksum. Trước apply, pipeline kiểm tra revision và target lần cuối; nếu state đã thay đổi, Terraform từ chối saved plan stale và nhóm phải lập plan mới.

Nhờ liên kết commit, plan, approval và state scope, nhóm có thể chứng minh chính xác nội dung nào đã được kiểm tra và phê duyệt.

## 16. Những sai lầm thường gặp

- **Chỉ kiểm tra trạng thái xanh của pull request:** không xác minh check thuộc commit mới nhất.
- **Dùng tên nhánh thay commit SHA:** nhánh có thể trỏ sang revision khác sau khi job bắt đầu.
- **Áp dụng plan cũ sau khi mã thay đổi:** plan đại diện cho cấu hình trước đó.
- **Tái sử dụng approval cho plan mới:** reviewer chưa xem thay đổi mới nhưng pipeline vẫn cho apply.
- **Không kiểm tra base branch hoặc merge result:** kết quả có thể không phản ánh nội dung sẽ được merge.
- **Dùng chung concurrency cho nhiều state không liên quan hoặc không khóa cùng state:** có thể gây xung đột hoặc chặn không cần thiết.
- **Force-unlock khi gặp stale plan:** bỏ qua tín hiệu bảo vệ thay vì xác định state đã thay đổi.
- **Coi timeout hoặc canceled là pass:** bỏ qua kiểm tra chưa hoàn tất.
- **Tin cache không có context fingerprint:** tái sử dụng kết quả được tạo từ đầu vào khác.
- **Không lưu metadata và artifact provenance:** không thể chứng minh plan được tạo từ commit, toolchain và policy nào.

## 17. Checklist trước khi merge và apply

Trước khi merge hoặc apply IaC, hãy xác nhận:

1. Checks bắt buộc thuộc đúng commit SHA và merge result hiện tại.
2. Không có commit mới hơn hoặc run mới hơn đang thay thế kết quả đã review.
3. Test, security scan và policy dùng phiên bản công cụ, dependency và rule set được xác định.
4. Plan được tạo từ đúng root module, workspace, backend, account và environment.
5. Plan artifact còn tồn tại, checksum khớp và nguồn gốc được xác minh.
6. Approval gắn với đúng commit, plan digest và phạm vi thay đổi.
7. Plan chưa quá thời hạn freshness do tổ chức quy định.
8. State không bị cập nhật bởi một lần apply khác; backend locking và concurrency được cấu hình.
9. Có kiểm tra drift phù hợp nếu hạ tầng có thể thay đổi ngoài IaC.
10. Job apply dùng đúng saved plan đã duyệt và lưu bằng chứng kết quả.
11. Nếu có bất kỳ điều kiện nào không xác minh được, pipeline dừng và yêu cầu kiểm tra lại.

## 18. Những điểm cần ghi nhớ

- Kết quả CI/CD chỉ có giá trị cho revision, đầu vào, toolchain, policy và môi trường đã được kiểm tra.
- Commit SHA xác định mã nguồn chính xác; tên nhánh không đủ để chứng minh tính mới.
- Khi head SHA hoặc merge result thay đổi, checks cũ cần được đánh dấu stale hoặc chạy lại.
- Terraform saved plan gắn với state snapshot; state thay đổi có thể khiến apply từ chối plan cũ.
- Drift ngoài Terraform có thể xảy ra sau khi plan được tạo mà state chưa đổi; cần refresh/plan lại khi ngữ cảnh đã thay đổi.
- Approval phải gắn với đúng commit và plan artifact/checksum; plan mới cần review lại.
- State locking bảo vệ thao tác state đồng thời nhưng không khóa toàn bộ thời gian chờ approval.
- Dùng concurrency control theo state scope, xác minh freshness ngay trước apply và đặt TTL cho artifact theo chính sách.
- Canceled, skipped, timeout hoặc incomplete không phải trạng thái pass.
- Cache chỉ an toàn khi key bao phủ mọi đầu vào ảnh hưởng đến kết quả.

CI/CD đáng tin cậy cần kiểm tra không chỉ việc một job đã từng thành công mà còn việc kết quả đó có còn đúng với cấu hình đang được triển khai hay không. Khi revision, plan, approval, state và môi trường được liên kết bằng metadata rõ ràng, pipeline có thể phát hiện bằng chứng đã cũ, yêu cầu chạy lại đúng bước và ngăn một thay đổi mới được triển khai dựa trên kết quả của cấu hình trước đó.
