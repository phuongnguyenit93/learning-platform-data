# Lựa chọn nhánh, tag hoặc commit làm targetRevision

## Mục tiêu bài học

Sau bài này, bạn có thể chọn chiến lược Git revision cho một Application, giải thích sự khác nhau giữa theo dõi nhánh, chọn tag và pin commit, đồng thời liên hệ lựa chọn đó với review, quảng bá môi trường, khả năng tái tạo và khôi phục cấu hình.

Bài thuộc chương **Nguồn triển khai** của module `DEVOPS_ARGO_CD`. Trọng tâm là `targetRevision` của **nguồn Git**. Với Helm repository hoặc OCI, field cùng tên chọn loại phiên bản khác; không lấy quy tắc Git áp dụng nguyên xi cho mọi source.

## 1. targetRevision chọn phiên bản cấu hình mong muốn

Một source Git có thể như sau:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

Ba phần phối hợp:

```text
repoURL → repository nào
revision → phiên bản nào của repository đó
path → cấu hình nào trong phiên bản đã chọn
```

Argo CD resolve reference thành nội dung source, render manifest rồi so sánh với cluster. Thay đổi revision có thể thay trạng thái mong muốn; việc đưa thay đổi vào live state còn phụ thuộc sync và policy. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Một Git revision không tự nói rằng image ứng dụng có cùng tag. Commit cấu hình có thể chứa một image digest hoặc tag bất kỳ đã được chọn trong manifest.

## 2. So sánh ba chiến lược cơ bản

| Lựa chọn | Ví dụ | Mốc có thể thay đổi không? | Để chọn cấu hình tiếp theo |
| --- | --- | --- | --- |
| Nhánh | `main`, `release/prod` | Đầu nhánh thay đổi khi nhận commit | Đưa commit thích hợp vào nhánh |
| Tag | `catalog-v1.4.2` | Có thể bị di chuyển nếu chính sách cho phép | Tạo/chọn tag mới hoặc cập nhật theo quy trình |
| Commit SHA | SHA đầy đủ đã xác minh | Danh tính commit cố định | Cập nhật targetRevision sang commit khác |

Có hai câu hỏi khác nhau:

1. Mốc nguồn có thể tự resolve sang nội dung mới không?
2. Khi nội dung mong muốn mới xuất hiện, hệ thống có tự sync không?

Câu thứ nhất thuộc chiến lược revision. Câu thứ hai thuộc policy triển khai. Branch không bắt buộc auto-sync; pin commit cũng không bắt buộc manual sync.

## 3. Theo dõi nhánh: commit vào nhánh là thay đổi trạng thái đích

Ví dụ:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

Giả sử `main` lần lượt trỏ tới A, B và C:

```mermaid
flowchart LR
    A[Commit A: image 1.4.1] --> B[Commit B: image 1.4.2]
    B --> C[Commit C: cập nhật cấu hình]
    REF[Nhánh main] -.-> C
```

Application theo nhánh sẽ dùng phiên bản mà reference resolve tới khi được kiểm tra. Nếu manifest thay đổi, Argo CD có thể phát hiện diff. Không có một lần rollout bắt buộc cho mọi commit: commit chỉ sửa tài liệu có thể không đổi manifest của Application.

### Khi phù hợp

Theo dõi nhánh thường dễ vận hành khi quy trình review đã quy định rằng merge vào nhánh là chấp thuận trạng thái mong muốn cho môi trường tương ứng.

Ví dụ, đội có thể dùng nhánh được bảo vệ và giới hạn người merge. Cơ chế kiểm soát nằm ở quy trình Git và quyền, không phải ở cái tên `main` hoặc `production`.

### Điều cần cân nhắc

- Một thay đổi tới nhánh có thể ảnh hưởng nhiều Application dùng chung source hoặc base.
- Force push/rewrite có thể thay lịch sử nhánh và làm việc truy vết khó hơn.
- Để tái hiện một sự cố, cần ghi nhận commit cụ thể đã được resolve hoặc triển khai.
- Môi trường có thể tiếp tục tiến về các commit sau nếu không có bước kiểm soát khác.

Tên nhánh không tự bảo đảm chất lượng. Một nhánh `release/prod` thiếu kiểm soát vẫn có thể nhận thay đổi chưa được kiểm tra.

## 4. HEAD không phải nhánh đang mở trên laptop

Có thể gặp:

```yaml
targetRevision: HEAD
```

Đây là symbolic reference được resolve với repository nguồn, không phải working tree hay nhánh đang checkout trên máy người vận hành. Đừng suy rằng chạy `git switch feature-x` ở laptop sẽ làm Argo CD dùng nhánh đó.

`HEAD` thuận tiện trong ví dụ ban đầu, nhưng trong cấu hình cần đọc rõ ý định, một nhánh cụ thể hoặc commit được chọn có thể dễ review hơn. Nếu dùng `HEAD`, vẫn phải biết remote reference tương ứng resolve tới đâu.

Git mô tả các dạng reference và cách xác định commit trong tài liệu revision parsing. [git-rev-parse](https://git-scm.com/docs/git-rev-parse).

## 5. Chọn tag: mốc phát hành do quy trình đặt tên

Ví dụ:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: catalog-v1.4.2
  path: apps/catalog/overlays/prod
```

Tag giúp truyền đạt một mốc được đặt tên, như phiên bản cấu hình đã được kiểm tra. Dễ đọc hơn một SHA dài, nhưng ý nghĩa của tag cần được nhóm định nghĩa.

Ví dụ, `catalog-v1.4.2` có thể là phiên bản **repository cấu hình**, không mặc định là version source code hoặc image của ứng dụng. Đọc manifest tại tag để biết image và tài nguyên thực tế.

### Tag không tự bất biến

Tag Git có thể bị xóa hoặc trỏ lại nếu phía quản lý cho phép. Nếu cùng tên tag được chuyển từ commit A sang B, một Application theo tag có thể thấy trạng thái đích khác mà field targetRevision không đổi.

Vì vậy, nếu tag được dùng như bản phát hành đã duyệt, cần chính sách bảo vệ và quy trình tạo tag phù hợp. Khi ghi nhận deployment, vẫn lưu commit thực tế mà tag đã resolve.

### Annotated tag và commit

Một annotated tag có thể là tag object trỏ tới commit. Khi muốn lấy SHA của commit để pin, hãy resolve tới commit thay vì mặc định mọi object ID hiển thị cạnh tag đều là commit cần dùng.

Ví dụ trong clone đã có tag tương ứng:

```bash
git rev-parse --verify 'refs/tags/catalog-v1.4.2^{commit}'
```

Lệnh dùng revision thật đang tồn tại; tên tag ở ví dụ cần thay theo repository của bạn. [Cách peel và xác minh revision](https://git-scm.com/docs/git-rev-parse).

## 6. Pin commit: lựa chọn nguồn rõ ràng nhất trong Git

Khi `targetRevision` là một commit SHA đầy đủ, Application chọn cấu hình tại commit đó. Commit mới trên nhánh không tự đưa Application sang bản tiếp theo.

Quy trình điển hình:

```text
Chọn commit đã kiểm tra
  → ghi SHA vào Application tại nguồn quản lý
    → review thay đổi revision
      → sync theo policy
        → kiểm chứng kết quả
```

Không dùng một chuỗi SHA tùy ý làm ví dụ chạy thật. Lấy SHA từ repository và xác nhận commit chứa đúng path/manifest mà Application cần.

### Lợi ích

- Có danh tính nguồn cụ thể để đối chiếu.
- Dễ chỉ ra cấu hình nào được quảng bá giữa các môi trường.
- Commit tiếp theo trên nhánh không tự làm trạng thái đích đổi.
- Quyết định chuyển bản được thể hiện bằng thay đổi revision rõ ràng.

### Chi phí vận hành

Mỗi lần quảng bá cần cập nhật revision hoặc dữ liệu sinh Application theo quy trình. Nếu cấu hình Application được ApplicationSet quản lý, revision cần thay ở template/dữ liệu phù hợp; sửa Application con có thể bị ghi lại.

Pin không tự xác nhận commit đã được review hoặc đến từ người đáng tin cậy. Nó xác định nội dung, còn quyền và quy trình nguồn quyết định nội dung đó có được chấp nhận hay không.

## 7. Tên nhánh và tag giống nhau cần xử lý rõ

Giả sử repository có cả:

```text
refs/heads/release-1.4
refs/tags/release-1.4
```

Một targetRevision chỉ ghi `release-1.4` làm ý định khó đọc và có thể gây resolve không như mong đợi. Tài liệu Argo CD có hướng dẫn về Git references mơ hồ. [Handling Ambiguous Git References](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Có thể dùng reference đầy đủ phù hợp, chẳng hạn:

```yaml
targetRevision: refs/heads/release-1.4
```

Hoặc chọn commit đã được resolve chính xác. Điều quan trọng là người review biết bạn muốn theo một nhánh hay chọn một mốc phát hành.

Với tag theo semantic version, một số cấu hình còn dùng ràng buộc như `1.4.*`. Đó là chiến lược chọn tag phù hợp mới hơn, không phải pin một tag duy nhất và không phải pattern chọn branch tùy ý.

## 8. Revision và sync policy là hai trục độc lập

| Revision | Manual sync | Automated sync |
| --- | --- | --- |
| Branch | Có thể phát hiện diff mới và chờ yêu cầu sync | Có thể đồng bộ thay đổi phù hợp khi được phát hiện |
| Tag cố định theo chính sách | Chờ quyết định sync khi desired khác live | Có thể tự triển khai desired của tag khi cần theo policy |
| Commit pin | Cấu hình đích cụ thể, thay live bằng thao tác được yêu cầu | Có thể tự đồng bộ tới commit đã chọn theo điều kiện policy |

`selfHeal` còn liên quan việc sửa lệch do live state thay đổi. Không nên xem pin commit như cách tự động tắt đối soát hoặc tự sửa drift. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Ví dụ, production pin commit A nhưng có người sửa image trực tiếp trên cluster. Application vẫn có thể phát hiện khác biệt với A; nếu policy thích hợp cho phép, hệ thống có thể đưa live trở về cấu hình A.

Ngược lại, một Application theo main nhưng manual sync có thể hiện `OutOfSync` trong khi bản cũ vẫn phục vụ ổn. Lựa chọn branch không ép workload phải đổi ngay khi có commit mới.

## 9. Phân biệt revision yêu cầu, đã so sánh và đã triển khai

Đây là điểm quan trọng khi điều tra:

| Loại thông tin | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Revision yêu cầu trong spec | `main` | Application được cấu hình theo nguồn nào? |
| Commit nguồn được resolve/so sánh | B | Trạng thái đích đang được đối chiếu đến từ đâu? |
| Revision của lần sync thành công trước | A | Cấu hình nào đã được triển khai thành công theo lịch sử? |

Ba giá trị có thể khác nhau hợp lệ.

```text
main đã tới B
Argo CD đã render và so sánh B
Cluster vẫn khớp bản triển khai A
Manual sync chưa chạy
→ Application có thể OutOfSync so với B
```

Không nói “đã triển khai B” chỉ vì UI đang hiển thị B ở thông tin target. Phải đọc trạng thái operation, lịch sử và tài nguyên thực tế.

Các lệnh quan sát:

```bash
argocd app get catalog-prod --refresh
argocd app get catalog-prod --show-operation
argocd app history catalog-prod
argocd app manifests catalog-prod
argocd app diff catalog-prod
```

Lịch sử hiển thị những lần triển khai được ghi nhận; đối chiếu với source/policy hiện tại và trạng thái workload. [Lệnh app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/), [lệnh app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Với nhiều nguồn, mỗi source có revision riêng. Không lấy một SHA đơn để đại diện toàn bộ đầu vào nếu Application thực sự kết hợp chart và values ở các nguồn khác nhau.

## 10. Pin commit chưa đủ để bảo đảm tái tạo toàn bộ hệ thống

Kết quả render có thể phụ thuộc vào:

- Helm values hoặc parameter override trên Application.
- Kustomize remote base hoặc chart dependency.
- Phiên bản công cụ render/plugin.
- Dữ liệu bên ngoài mà plugin đọc.
- Tag image thay đổi nội dung.

Ví dụ, commit A chứa Kustomize remote base theo một nhánh di động. Nhánh remote thay đổi có thể làm kết quả khác dù repo chính vẫn ở A. Hoặc manifest ở A dùng image `latest`; cùng cấu hình chưa chứng minh mọi Pod sẽ dùng cùng nội dung image theo thời gian.

Một mốc tái tạo cần ghi nhận cả revision source, đầu vào render và danh tính artifact/image phù hợp. Đây là phân tích thiết kế của toàn chuỗi, không phải một giới hạn được giải quyết chỉ bằng đổi chuỗi targetRevision.

## 11. Chọn chiến lược cho dev, staging và production

Không có một cách bắt buộc cho mọi tổ chức. Có thể đánh giá theo mục tiêu:

| Nhu cầu | Lựa chọn cần cân nhắc |
| --- | --- |
| Môi trường phát triển theo thay đổi được merge | Branch với policy review phù hợp |
| Mốc phát hành dễ đọc và được bảo vệ | Tag theo quy trình bất biến của đội |
| Quảng bá cấu hình cụ thể, dễ kiểm chứng | Commit pin |
| Tự nhận các bản tag mới trong một dòng phiên bản | Ràng buộc tag/version theo khả năng được hỗ trợ |
| Tái hiện một lần sự cố | Commit thực tế và các đầu vào/artifact đã ghi nhận |

Một thiết kế minh họa:

```text
Dev     → theo nhánh tích hợp đã kiểm soát
Staging → chọn commit C để kiểm tra
Prod    → PR cập nhật targetRevision tới C sau khi đạt tiêu chí
```

Dev và prod có thể dùng path khác nhau. Cùng commit C chứa các overlay khác nhau không có nghĩa manifest phải giống hệt; cấu hình môi trường có thể khác hợp lệ. Nếu mục tiêu là quảng bá cùng image, đối chiếu image digest hoặc danh tính artifact ngoài việc so SHA cấu hình.

Cũng có thể dùng branch theo môi trường hoặc tag phát hành. Khi đó phải xác định ai được di chuyển mỗi mốc và cách chứng minh bản đã kiểm tra là bản được triển khai.

## 12. Kiểm tra reference trước khi cấu hình Application

Từ môi trường client có quyền đọc source, có thể xem remote:

```bash
git ls-remote https://git.example.com/platform/catalog-deploy.git refs/heads/main
git ls-remote --tags https://git.example.com/platform/catalog-deploy.git
```

`git ls-remote` liệt kê references và object IDs từ remote. Với annotated tag, có thể có thông tin peel bổ sung. [git-ls-remote](https://git-scm.com/docs/git-ls-remote).

Trong clone local đã đồng bộ source phù hợp:

```bash
git rev-parse --verify 'refs/heads/main^{commit}'
git rev-parse --verify 'refs/tags/catalog-v1.4.2^{commit}'
git log -1 --oneline
```

Nhánh local có thể chưa cập nhật bằng remote, nên không tự xem mọi kết quả local là trạng thái mới nhất của server. Thực hiện fetch phù hợp trước khi quyết định nếu cần, rồi kiểm tra commit và path bạn sẽ chọn.

Các lệnh trên chỉ xác nhận từ môi trường client. Argo CD vẫn cần credential và mạng để truy cập cùng source. Sau khi thay revision, kiểm tra lại kết quả render trong Argo CD trước sync.

## 13. Thay revision bằng thay đổi có thể review

Khi Application được quản lý từ Git, một thay đổi targetRevision nên thể hiện:

- Mốc cũ và mốc mới, gồm commit đã resolve khi cần.
- Path và nguồn có giữ đúng phạm vi ứng dụng không.
- Manifest diff đáng chú ý: image, replica, quyền, cấu hình và tài nguyên bị loại.
- Kết quả kiểm tra môi trường phù hợp.
- Chính sách sync và cách khôi phục theo thay đổi đó.

Đừng thay revision trực tiếp ở UI rồi quên rằng nguồn khai báo có thể đưa nó về giá trị cũ. Cần cập nhật ở bên sở hữu Application hoặc dữ liệu ApplicationSet tương ứng.

Một lần quảng bá không chỉ là chọn chữ `prod` trong tên branch. Nó là quyết định đưa một tập cấu hình và artifact được xác định vào một đích có quyền phù hợp.

## 14. Hệ quả đối với rollback

Với branch tracking, nhóm có thể tạo commit hoàn tác hoặc cập nhật cấu hình để desired quay về trạng thái được chọn. Với commit pin, có thể review thay revision trở lại một commit thích hợp. Với tag, nên ưu tiên mốc phát hành rõ ràng thay vì âm thầm chuyển nghĩa tag cũ.

Argo CD có thao tác rollback theo lịch sử với điều kiện riêng, trong đó tài liệu nêu không thực hiện rollback khi automated sync đang bật. Một thao tác rollback vận hành cũng không tự bảo đảm source mong muốn đã được cập nhật. [Giới hạn auto-sync và rollback](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Nếu Git vẫn yêu cầu bản lỗi, vòng đối soát tiếp theo có thể tiếp tục nhắm tới bản đó theo policy. Quyết định khôi phục bền vững cần được ghi ở nguồn quản lý phù hợp.

Cấu hình cũ cũng không tự đảo ngược dữ liệu hoặc migration. Trước khi chọn lại revision, đánh giá khả năng tương thích của workload và dữ liệu hiện tại.

## 15. Những lỗi suy luận thường gặp

| Suy luận | Cách hiểu đúng hơn |
| --- | --- |
| Tag luôn bất biến | Cần chính sách bảo vệ; Git có thể cho phép di chuyển tag |
| Pin commit nghĩa là tắt auto-sync | Revision và policy là hai trục độc lập |
| HEAD là branch đang checkout trên máy | Argo CD resolve reference của nguồn remote |
| Target đang là B nghĩa là B đã được triển khai | Phải xem operation/history và live state |
| Cùng SHA là mọi thứ chắc chắn giống hệt | Còn path, override, dependency, công cụ và artifact |
| Có image tag mới thì revision phải tự đổi | Cần luồng cập nhật cấu hình tương ứng |
| `1.4.*` là pin cố định | Đây có thể là chiến lược chọn tag/version phù hợp mới hơn |
| Đổi revision chỉ thay image | Cả tập manifest ở path có thể thay đổi |

## 16. Bài tập lựa chọn

Một nhóm có dev cần nhận thay đổi sau merge, staging cần giữ nguyên nguồn trong một đợt kiểm tra và production cần biết chính xác cấu hình đã được chấp thuận. Source chứa cả remote base và image tag có thể đổi nội dung.

Hãy đề xuất:

1. Mỗi môi trường dùng branch, tag hay commit theo quy trình nào?
2. Ai được thay đổi mốc được theo dõi?
3. Làm sao ghi nhận commit thực tế của lần triển khai?
4. Những đầu vào nào còn phải pin hoặc quản lý để tái tạo?
5. Nếu prod đang so sánh commit mới nhưng chưa sync, cần đọc gì để biết bản đang chạy?

Gợi ý: không có đáp án duy nhất; cần chứng minh quy trình review, mốc nguồn và lịch sử triển khai rõ ràng. Dependency và artifact phải được kiểm soát cùng source; target revision và lần sync thành công không được đánh đồng.

Hoàn thành bài khi bạn giải thích được **mốc nào có thể di chuyển, ai được di chuyển nó và commit nào thực sự được so sánh/triển khai**. Lựa chọn targetRevision khi đó trở thành một phần của quy trình phát hành có thể kiểm chứng.