# Phê duyệt gắn với nội dung hiện tại thay vì phiên bản đã thay đổi

Trong `DEVSECOPS_PIPELINE_SECURITY`, một lần phê duyệt chỉ có ý nghĩa đối với nội dung mà người review đã thực sự xem xét. Nếu pull request thay đổi sau khi được duyệt, approval cũ có thể không còn đại diện cho nội dung sắp được merge. Một commit mới có thể thêm script, mở rộng quyền runner, thay điều kiện security gate hoặc đổi artifact đầu vào mà reviewer chưa từng kiểm tra. Nếu pipeline vẫn chấp nhận approval trước đó, thay đổi mới có thể đi qua ranh giới bảo vệ bằng một quyết định đã lỗi thời.

Vì vậy, phê duyệt cần được liên kết với **phiên bản nội dung bất biến**, các điều kiện kiểm tra và phạm vi thay đổi cụ thể. Khi nội dung hoặc ngữ cảnh bảo mật thay đổi, hệ thống phải đánh giá lại và yêu cầu phê duyệt mới theo chính sách. Mục tiêu là bảo đảm commit hoặc merge candidate được đưa vào nhánh bảo vệ chính là nội dung đã được review, kiểm tra và cho phép.

## 1. Vì sao approval cũ có thể mất hiệu lực

Pull request là một đối tượng thay đổi theo thời gian. Người tạo có thể push commit mới, rebase lên base branch mới, sửa file sau khi reviewer đưa ra nhận xét hoặc cập nhật dependency. Nội dung hiển thị tại thời điểm review vì thế có thể khác nội dung tại thời điểm merge.

Một số tình huống phổ biến:

- Reviewer phê duyệt commit A; sau đó người tạo push commit B có thêm thay đổi nhạy cảm.
- Reviewer xem diff so với base branch cũ; base branch thay đổi khiến diff hoặc kết quả merge cuối cùng khác đi.
- Một commit mới chỉ sửa workflow, script build, permission hoặc cấu hình deploy sau khi phần mã ứng dụng đã được duyệt.
- Các required checks thành công trên commit cũ nhưng không chạy lại trên commit mới.
- Pull request được rebase, squash hoặc đưa qua merge queue tạo ra candidate khác với commit mà reviewer đã xem.
- Approval được giữ lại dù reviewer đã rút lại, tài khoản reviewer bị vô hiệu hóa hoặc chính sách yêu cầu review đã thay đổi.
- Nội dung ngoài diff trực tiếp, như submodule, dependency reference, reusable workflow hoặc image tag, thay đổi và làm thay đổi hành vi build.

Rủi ro cốt lõi là sự không khớp giữa **đối tượng được phê duyệt** và **đối tượng được thực thi**. Chỉ lưu trạng thái `approved=true` ở cấp pull request không đủ để chứng minh hai đối tượng đó giống nhau.

## 2. Phân biệt các phiên bản cần ràng buộc

Một quy trình review có thể liên quan đến nhiều định danh. Cần hiểu rõ chúng để tránh gắn approval vào một nhãn dễ thay đổi.

| Định danh | Ý nghĩa | Vai trò trong quyết định |
|---|---|---|
| Pull request ID | Định danh đối tượng yêu cầu hợp nhất | Giúp truy vết luồng review; không xác định duy nhất nội dung vì pull request có thể cập nhật nhiều lần. |
| Head commit SHA | Commit cuối của nhánh nguồn tại thời điểm xác định | Ràng buộc approval với phiên bản mã nguồn được đề xuất. |
| Base commit SHA | Commit của nhánh đích dùng để so sánh hoặc tạo candidate | Cho biết bối cảnh mà reviewer và hệ thống kiểm tra đã đánh giá. |
| Merge base / diff | Điểm chung và tập thay đổi được trình bày cho reviewer | Giúp xác định reviewer đã nhìn thấy những thay đổi nào giữa nguồn và đích. |
| Merge candidate SHA/tree | Nội dung kết quả dự kiến sau khi hợp nhất | Quan trọng khi merge tạo commit hoặc tree khác head commit ban đầu. |
| Artifact digest | Hash định danh nội dung artifact được build | Liên kết kết quả build/phát hành với đúng nội dung đã kiểm tra. |
| Policy version | Phiên bản quy tắc review, security gate và điều kiện merge | Cho biết quyết định được đưa ra theo chính sách nào. |

Commit SHA thường là định danh bất biến cho một đối tượng Git, nhưng chỉ lưu head SHA có thể chưa đủ nếu kết quả merge phụ thuộc vào base branch. Với hệ thống dùng merge queue, rebase hoặc chiến lược tạo merge commit, cần xác định chính xác candidate được kiểm tra và candidate sẽ được merge. Nếu nền tảng không cung cấp một merge tree digest riêng, có thể ghi lại các SHA cần thiết và xác minh candidate trước khi merge.

## 3. Phê duyệt phải gắn với nội dung và ngữ cảnh

Một bản ghi phê duyệt có thể được xem như một quyết định có cấu trúc. Tối thiểu, bản ghi nên chỉ rõ:

- Repository và pull request được xem xét.
- Head commit SHA và base commit SHA tại thời điểm review.
- Merge base, diff hoặc merge candidate đã được trình bày cho reviewer.
- Danh tính reviewer, vai trò/owner và thời điểm phê duyệt.
- Phạm vi review: thay đổi ứng dụng, workflow, script, permission, security gate hay triển khai.
- Kết quả required checks và security gate liên quan tới đúng candidate.
- Phiên bản policy/branch protection được áp dụng.
- Trạng thái approval: hợp lệ, bị rút lại, hết hiệu lực hoặc cần review lại.

Với thay đổi pipeline có đặc quyền, nên lưu thêm các thuộc tính liên quan tới runner, danh tính, secret mapping, environment và artifact nếu chúng ảnh hưởng tới quyết định. Bản ghi không cần sao chép toàn bộ nội dung mã, nhưng phải cho phép tái xác định chính xác nội dung được phê duyệt và kiểm chứng rằng nó chưa thay đổi.

Approval của người review là quyết định về nội dung và phạm vi họ đã kiểm tra. Nó không tự động thay thế phê duyệt môi trường production, xác minh provenance hoặc security gate. Mỗi loại quyết định cần được ràng buộc với đúng đối tượng: review gắn với source/merge candidate; security gate gắn với kết quả kiểm tra; phê duyệt triển khai gắn với artifact digest và môi trường đích.

## 4. Khi nào phải yêu cầu phê duyệt lại

Approval cần bị vô hiệu hóa hoặc đánh dấu stale khi có thay đổi có thể làm thay đổi nội dung được review hay mức rủi ro. Chính sách nên xác định rõ các sự kiện sau:

| Sự kiện | Xử lý approval và kiểm tra |
|---|---|
| Head commit thay đổi | Đánh dấu approval cũ không còn áp dụng cho head mới; yêu cầu review lại theo mức nhạy cảm. |
| Base branch thay đổi | Tạo lại diff/merge candidate và chạy lại các kiểm tra cần thiết; yêu cầu review lại nếu nội dung hợp nhất hoặc xung đột thay đổi đáng kể. |
| Merge candidate được tạo lại | Xác minh candidate SHA/tree; kiểm tra phải chạy trên candidate cuối cùng trước khi merge. |
| Workflow, script hoặc permission thay đổi | Yêu cầu owner của pipeline/bảo mật xem xét lại; không giữ approval chỉ dựa vào review mã ứng dụng trước đó. |
| Security gate, ngưỡng hoặc ngoại lệ thay đổi | Đánh giá lại theo policy mới; không tái sử dụng kết quả gate của policy cũ nếu không tương thích. |
| Action, image, submodule hoặc dependency reference thay đổi | Xác minh phiên bản/digest mới, nguồn và tác động; chạy lại build/scan theo yêu cầu. |
| Reviewer rút approval hoặc mất vai trò | Loại quyết định đó khỏi tập approval hợp lệ và yêu cầu reviewer đủ thẩm quyền thay thế. |
| Branch protection hoặc policy thay đổi | Đánh giá lại điều kiện phê duyệt và required checks; lưu phiên bản policy tại thời điểm quyết định. |

Không phải mọi thay đổi metadata đều cần làm mất hiệu lực approval. Chẳng hạn, sửa chính tả trong mô tả pull request có thể không đổi nội dung mã. Tuy nhiên, việc phân loại phải do hệ thống hoặc policy rõ ràng quyết định; không dựa vào nhận định tùy tiện rằng một commit mới “chắc không quan trọng”. Với thay đổi có thể tác động hành vi pipeline, mặc định yêu cầu review lại là lựa chọn an toàn hơn.

## 5. Luồng kiểm soát từ review đến merge

Quy trình cần ràng buộc approval, kiểm tra và merge vào cùng một phiên bản ứng viên.

```mermaid
flowchart TD
    PR[Pull request được tạo hoặc cập nhật] --> Snapshot[Chốt head SHA, base SHA và diff]
    Snapshot --> Review[Owner review nội dung snapshot]
    Snapshot --> Checks[Required checks chạy trên candidate]
    Review --> Valid{Approval còn khớp candidate?}
    Checks --> Pass{Checks đạt trên candidate?}
    Valid -->|Không| ReReview[Yêu cầu review lại]
    Pass -->|Không| Fix[Sửa lỗi và tạo candidate mới]
    ReReview --> Snapshot
    Fix --> Snapshot
    Valid -->|Có| Pass
    Pass -->|Có| Merge[Merge đúng candidate đã xác minh]
    Merge --> Audit[Lưu approval, policy, checks và merge SHA]
```

Ở thời điểm merge, hệ thống cần kiểm tra lại head/base/candidate SHA, trạng thái approval, required checks và policy. Nếu candidate thay đổi giữa lúc kiểm tra và merge, thao tác merge phải bị chặn hoặc candidate phải được kiểm tra lại. Đây là cách giảm rủi ro **time-of-check to time-of-use (TOCTOU)**: nội dung được kiểm tra tại một thời điểm nhưng nội dung được sử dụng sau đó đã khác.

Với merge queue, mỗi candidate trong queue cần có kiểm tra gắn với đúng trạng thái base mà nó sẽ hợp nhất. Nếu một thay đổi khác được merge trước và candidate phải tạo lại, cần chạy lại các kiểm tra phụ thuộc vào nội dung hợp nhất. Approval của head commit có thể vẫn hữu ích cho phần thay đổi nguồn, nhưng không tự chứng minh merge candidate mới đã được kiểm thử.

## 6. Bảo vệ required checks và kết quả review

Required checks cũng phải được ràng buộc với commit/candidate. Nếu check thành công trên SHA cũ nhưng hệ thống cho phép dùng lại trạng thái đó cho SHA mới, cùng một lỗi stale approval có thể xảy ra với kết quả kiểm tra tự động.

Các yêu cầu quan trọng:

- Chỉ chấp nhận kết quả check từ đúng repository, workflow và commit/candidate đang được đánh giá.
- Phân biệt rõ `success`, `failure`, `error`, `cancelled` và `not run`; trạng thái thiếu hoặc không xác định không được coi là đạt.
- Kiểm tra nguồn tạo status/check để tránh một job hoặc ứng dụng không được phép giả mạo kết quả bắt buộc.
- Khi head/base/candidate thay đổi, chạy lại các check phụ thuộc vào nội dung hoặc ngữ cảnh mới.
- Bảo vệ quyền sửa required checks, branch protection và ứng dụng tích hợp có thể ghi status.
- Không cho workflow từ pull request tự quyết định rằng security gate của chính nó đã đạt nếu kết quả chưa được xác minh độc lập.

Với thay đổi nhạy cảm, policy có thể yêu cầu cả approval của code owner lẫn security check độc lập. Hai điều kiện này giải quyết hai câu hỏi khác nhau: người có trách nhiệm đã xem nội dung hay chưa, và kiểm tra tự động có xác nhận candidate đáp ứng yêu cầu hay không.

## 7. Ràng buộc approval với artifact và triển khai

Phê duyệt source code không có nghĩa là mọi artifact được tạo ra từ source đó đều tự động được phép phát hành. Build có thể khác nhau do dependency, toolchain, builder, tham số hoặc môi trường. Vì vậy, cần tạo chuỗi bằng chứng liên kết source đã được duyệt với artifact cuối cùng.

Chuỗi liên kết nên bao gồm:

1. Head/base hoặc merge candidate SHA đã được review.
2. Workflow identity, builder identity và lần chạy build cụ thể.
3. Các required checks/security gate đã đạt trên candidate.
4. Artifact digest được tạo ra từ lần chạy đó.
5. Provenance/attestation chứng minh nguồn và quy trình tạo artifact.
6. Quyết định publish/deploy tham chiếu đúng digest và môi trường.

Job publish/deploy cần xác minh lại các thuộc tính này trước khi dùng credential đặc quyền. Nếu artifact được build lại hoặc digest thay đổi, phải tạo bằng chứng mới và đánh giá lại theo chính sách. Phê duyệt môi trường production nên gắn với digest, ứng dụng, môi trường và phạm vi thay đổi cụ thể; không chỉ gắn với tên release hoặc nhánh.

## 8. Ví dụ logic kiểm tra approval

Đoạn giả mã dưới đây minh họa cách một bộ điều phối có thể quyết định approval còn hiệu lực hay không. Đây là logic khái niệm, không phải API của một nhà cung cấp cụ thể.

```text
evaluate_merge_candidate(candidate):
    current = {
        repository: candidate.repository_id,
        pull_request: candidate.pull_request_id,
        head_sha: candidate.head_sha,
        base_sha: candidate.base_sha,
        merge_tree: candidate.merge_tree_digest,
        policy_version: current_policy_version()
    }

    approvals = load_approvals(candidate.pull_request_id)
    valid_approvals = approvals.filter(approval):
        approval.repository == current.repository
        and approval.head_sha == current.head_sha
        and approval.base_sha == current.base_sha
        and approval.merge_tree == current.merge_tree
        and approval.policy_version == current.policy_version
        and reviewer_is_eligible(approval.reviewer)
        and not approval.revoked

    checks = load_required_checks_for(candidate.digest)

    if not required_owners_approved(valid_approvals):
        return BLOCK("approval missing or stale")
    if not all_required_checks_pass(checks):
        return BLOCK("required check missing or failed")
    if candidate_changed_before_merge(candidate):
        return RECOMPUTE_AND_RECHECK

    return ALLOW_MERGE(candidate.digest)
```

Trong hệ thống thực tế, không nên chỉ so sánh chuỗi SHA do pull request cung cấp. Bộ điều phối cần lấy trạng thái hiện tại từ nguồn dữ liệu có thẩm quyền, xác minh chữ ký/nguồn tạo của kết quả check khi có hỗ trợ và thực hiện kiểm tra cuối cùng theo cơ chế merge nguyên tử hoặc khóa candidate phù hợp. `merge_tree_digest` là trường khái niệm; nền tảng có thể cung cấp merge commit SHA hoặc một định danh tương đương.

## 9. Các lỗi thiết kế thường gặp

### Giữ approval sau khi có commit mới

Một pull request được duyệt rồi được cập nhật với script hoặc permission mới. Nếu branch protection không loại stale approval, nội dung mới có thể được merge mà không có người có thẩm quyền xem xét. Cần cấu hình dismissal/reapproval khi commit mới làm thay đổi nội dung và kiểm tra rằng nền tảng thực sự thực thi điều đó.

### Approval gắn với pull request ID thay vì phiên bản

Pull request ID không thay đổi khi head commit thay đổi. Nếu hệ thống chỉ lưu “PR 123 đã được duyệt”, không thể biết reviewer đã xem commit nào. Bản ghi approval cần chứa SHA và ngữ cảnh liên quan; quyết định cũ không được tự động áp dụng cho mọi phiên bản tiếp theo.

### Kiểm tra trên head nhưng merge candidate khác

Kết quả merge có thể khác head commit do base branch thay đổi, conflict resolution hoặc merge queue. Cần kiểm tra candidate cuối cùng và chặn merge nếu candidate không còn khớp nội dung đã kiểm tra. Nếu thay đổi base không ảnh hưởng tree cuối cùng, hệ thống có thể áp dụng chính sách tối ưu phù hợp nhưng phải có bằng chứng xác minh.

### Required check thành công nhưng không thuộc candidate hiện tại

Status cũ hoặc status do nguồn không đáng tin ghi có thể khiến gate trông như đã đạt. Ràng buộc check với repository, workflow identity, commit SHA và policy version; kiểm tra lại khi candidate thay đổi.

### Phê duyệt source bị dùng thay cho phê duyệt production

Người review mã có thể không có thẩm quyền cho phép triển khai production. Tách review nội dung, security gate và environment approval; mỗi quyết định gắn với artifact digest và phạm vi tương ứng.

## 10. Bằng chứng cần lưu để kiểm toán

| Bằng chứng | Trường dữ liệu nên có | Mục đích |
|---|---|---|
| Snapshot review | Repository ID, PR ID, head SHA, base SHA, diff/merge candidate digest | Xác định nội dung reviewer đã xem. |
| Approval record | Reviewer identity, role/owner, timestamp, decision, scope, revocation state | Chứng minh ai đã phê duyệt và quyết định còn hiệu lực hay không. |
| Candidate/check record | Candidate SHA/tree, workflow identity, check name, status, run ID, policy version | Chứng minh required checks chạy trên đúng nội dung. |
| Merge record | Head/base trước merge, merge commit/tree SHA, thời điểm và actor | Chứng minh nội dung thực tế đã được hợp nhất. |
| Build/provenance record | Source revision, builder identity, workflow, run ID, artifact digest, attestation | Liên kết source đã duyệt với artifact phát hành. |
| Deployment approval | Artifact digest, môi trường, người duyệt, phạm vi và kết quả deploy | Chứng minh đúng artifact được cho phép triển khai. |
| Exception/bypass record | Lý do, người phê duyệt, phạm vi, thời hạn và review sau đó | Theo dõi trường hợp ngoại lệ và trách nhiệm. |

Lưu bằng chứng ở hệ thống audit có quyền truy cập hạn chế và khả năng chống sửa/xóa bởi job được kiểm soát. Cần giữ mối liên kết giữa các bản ghi thay vì lưu approval, check và deploy như các sự kiện rời rạc. Thời hạn lưu phải đủ để điều tra một release hoặc sự cố phát sinh sau đó.

## 11. Checklist triển khai

- [ ] Approval lưu kèm repository, pull request, head SHA và base SHA.
- [ ] Merge candidate hoặc merge tree cuối cùng được xác định và kiểm tra.
- [ ] Commit mới làm thay đổi nội dung được review sẽ làm approval cũ hết hiệu lực theo policy.
- [ ] Base branch thay đổi dẫn tới tạo lại candidate và chạy lại các check cần thiết.
- [ ] Reviewer đủ vai trò/owner; approval bị rút lại hoặc reviewer mất quyền không còn được tính.
- [ ] Required checks gắn với đúng candidate, workflow identity và policy version.
- [ ] Trạng thái check thiếu, lỗi, bị hủy hoặc chưa chạy không được coi là thành công.
- [ ] Hệ thống kiểm tra lại candidate và approval ngay trước khi merge để giảm rủi ro TOCTOU.
- [ ] Merge queue/rebase/squash được kiểm tra trên nội dung thực tế sẽ được hợp nhất.
- [ ] Artifact digest và provenance liên kết với source revision đã được duyệt.
- [ ] Phê duyệt publish/deploy gắn với artifact, môi trường và phạm vi cụ thể.
- [ ] Approval, checks, merge, bypass và deployment evidence có thể truy vết trong audit.

Phê duyệt chỉ bảo vệ được pipeline khi quyết định đó luôn đi cùng đúng nội dung và ngữ cảnh mà reviewer đã đánh giá. Mỗi lần nội dung hoặc điều kiện tin cậy thay đổi, hệ thống cần tạo candidate mới, chạy lại kiểm tra cần thiết và thu thập quyết định phù hợp trước khi cho phép hợp nhất hoặc phát hành.
