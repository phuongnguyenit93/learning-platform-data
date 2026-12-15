# Chọn đúng nhánh nguồn, nhánh đích và phạm vi so sánh khi tạo pull request trong Bitbucket Cloud

Khi tạo **pull request (PR)**, hai câu hỏi phải được trả lời chính xác là: **“Mã thay đổi đang ở nhánh nào?”** và **“Nhóm muốn đưa thay đổi vào nhánh nào?”**. Nếu chọn nhầm nhánh nguồn (*source branch*) hoặc nhánh đích (*destination/target branch*), PR có thể chứa quá nhiều commit, bỏ sót thay đổi cần review, hoặc đề nghị nhập mã vào nhánh không đúng quy trình phát hành.

Bài thuộc chương **Pull request** của mô-đun **COLLABORATION_BITBUCKET**. Trong Bitbucket Cloud, việc chọn đúng cặp nhánh là nền tảng cho code review, merge checks, branch restrictions, Pipelines và hoạt động phát hành theo nhóm. Nội dung tập trung vào việc **thiết lập và kiểm tra phạm vi PR**; thao tác phê duyệt, merge và cấu hình CI/CD chi tiết có thể được học ở các bài tiếp theo.

> **Bối cảnh:** Bài dùng Bitbucket Cloud và Git CLI. Ví dụ về workspace, repository, branch và mã nguồn đều là giả định. Tên nút và cách hiển thị diff có thể thay đổi theo giao diện hoặc cấu hình sản phẩm; luôn xem lại phần **Commits** và **Diff/Files changed** của PR thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **source branch** và **destination branch**; đọc đúng chiều thay đổi `source → destination`.
- Chọn nhánh đích phù hợp với quy trình `main`, `develop`, `release/*` hoặc `hotfix/*`.
- Kiểm tra **repository nguồn/đích** khi tạo PR từ một fork.
- Hiểu khác biệt giữa **commit có trong source nhưng chưa có trong destination** và **diff của thay đổi cần review**.
- Sử dụng `git log`, `git diff` và `git merge-base` để kiểm tra phạm vi trước khi mở PR.
- Xử lý tình huống PR trống, chứa commit lạ, quá rộng hoặc có nhánh đích sai.
- Viết mô tả PR để reviewer nhận biết chính xác phạm vi thay đổi và cách kiểm chứng.

## 2. Một pull request kết nối hai đầu nào?

PR là đề xuất đưa thay đổi từ **nhánh nguồn** vào **nhánh đích**. Cách viết ngắn gọn:

```text
<source repository>:<source branch>
               → <destination repository>:<destination branch>
```

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Source repository** | Các commit đang được đề xuất nằm trong repository nào? | `acme-dev/portal-api` |
| **Source branch** | Nhánh nào chứa công việc của người tạo PR? | `feature/validate-order` |
| **Destination repository** | Repository nào sẽ nhận thay đổi sau khi merge? | `acme-dev/portal-api` |
| **Destination branch** | Nhánh nào sẽ nhận thay đổi? | `develop` |
| **Commits và diff** | Reviewer thực sự đang được yêu cầu xem xét những gì? | Hai commit sửa kiểm tra đơn hàng và test |

Ví dụ đúng:

```text
Source:      acme-dev/portal-api  : feature/validate-order
Destination: acme-dev/portal-api  : develop
Kết quả:     Đề nghị đưa mã trên feature/validate-order vào develop
```

**Không suy ra nhánh đích chỉ từ tên nhánh nguồn.** Một nhánh `feature/*` có thể cần PR vào `develop`, `main`, hoặc một nhánh tích hợp riêng tùy quy định nhóm. PR không tự biết yêu cầu nghiệp vụ của bạn.

### Sơ đồ chiều merge

```mermaid
flowchart LR
    A["Source\nfeature/validate-order"] -->|"Đề xuất nhập thay đổi bằng PR"| B["Destination\ndevelop"]
    C["Reviewer"] -->|"Đọc commits và diff"| A
    D["Merge checks / Pipelines"] -. "Kiểm tra theo cấu hình" .-> B
```

Mũi tên thể hiện **ý định nhập mã**. Trước khi merge, các commit ở source chưa chắc đã nằm trên destination. Sau khi merge, cách chúng xuất hiện ở destination phụ thuộc chiến lược merge như merge commit, squash hoặc fast-forward/rebase được nhóm sử dụng.

## 3. Chọn nhánh đích theo mục tiêu công việc

Tên `main`, `develop` hay `release/1.8` chỉ là **quy ước**, không phải quy tắc bắt buộc của Bitbucket. Hãy làm theo mô hình nhánh mà repository thực tế đã thống nhất.

| Tình huống | Source thường gặp | Destination thường phù hợp | Cần xác nhận |
| --- | --- | --- | --- |
| Làm tính năng cho phiên bản đang phát triển | `feature/add-search` | `develop` hoặc `main` trong mô hình trunk-based | Nhóm tích hợp công việc thường ngày ở đâu? |
| Sửa bug trước khi phát hành | `fix/order-total` | `develop` hoặc nhánh release hiện hành | Fix cần vào phiên bản nào? |
| Sửa khẩn cấp bản đang phát hành | `hotfix/login-timeout` | Nhánh dùng phát hành, ví dụ `main` hoặc `release/1.8` | Có cần đưa fix ngược về `develop` sau đó không? |
| Chuẩn bị phát hành phiên bản | `release/1.8` | Nhánh phát hành chính theo quy trình | Có quy tắc riêng về release PR và tag không? |
| Tài liệu hoặc ví dụ trong dự án trunk-based | `docs/update-guide` | `main` nếu đó là nhánh tích hợp mặc định | Có yêu cầu reviewer/merge check như mã nguồn không? |
| Làm một PR nhỏ phụ thuộc PR chưa merge | `feature/payment-ui` | `feature/payment-api` (PR phụ thuộc), sau đó đổi luồng theo quy trình nhóm | Reviewer có hiểu đây là chuỗi PR chưa? |

Ví dụ: Nhóm phát hành `v1.8` từ `release/1.8`. Nếu lỗi cần sửa **chỉ** ở phiên bản này, tạo PR `hotfix/v18-validation → release/1.8` thay vì chọn `main` chỉ vì Bitbucket đề xuất mặc định. Sau khi fix được kiểm chứng, nhóm quyết định cách đưa thay đổi sang các nhánh còn lại để tránh mất sửa lỗi ở phiên bản sau.

### Trước khi chọn destination, trả lời ba câu hỏi

1. **Mã cần xuất hiện ở phiên bản hoặc môi trường nào?** Một hotfix cho release khác với tính năng đang phát triển.
2. **Nhánh tích hợp chính của nhóm là nhánh nào?** Đừng mặc định mọi repository đều dùng `main` hoặc mọi nhóm đều dùng Git Flow.
3. **Tôi có đang chuẩn bị PR phụ thuộc một PR khác không?** Nếu source được tạo từ một feature branch chưa merge, việc nhắm thẳng `main` có thể kéo thêm công việc của người khác vào phạm vi PR.

## 4. “Phạm vi so sánh” của PR nghĩa là gì?

Có **hai tập thông tin** quan trọng khi review:

- **Danh sách commit:** những commit có thể xuất hiện trong lịch sử source mà destination chưa có theo phạm vi đang xét.
- **Diff / Files changed:** thay đổi về nội dung mã nguồn mà reviewer cần xem khi nhập source vào destination.

Hai tập này **không đồng nhất**: nhiều commit có thể sửa rồi sửa lại cùng một dòng, nhưng diff cuối cùng chỉ còn thay đổi tổng hợp; một commit merge có thể đưa theo nhiều commit; squash/rebase có thể khiến hash và danh sách commit khác với lịch sử nhánh ban đầu.

### Ví dụ đồ thị Git

```text
                   F1 --- F2    feature/validate-order (source)
                  /
A --- B ---------- C --- D     develop (destination)
      ^
      điểm chung gần nhất (merge-base)
```

Trong sơ đồ, nhánh nguồn tách ra tại `B`; `develop` tiếp tục có `C` và `D`. Reviewer thường muốn xem phần công việc **F1 + F2** được đề xuất nhập vào `develop`, đồng thời biết rằng destination đã có thêm thay đổi riêng.

Với Git CLI, hãy phân biệt:

```bash
# Commit reachable từ source mà không reachable từ destination
git log origin/develop..origin/feature/validate-order --oneline

# Diff của source so với merge-base của hai nhánh
git diff origin/develop...origin/feature/validate-order

# So sánh trực tiếp hai trạng thái cuối cùng của hai nhánh
git diff origin/develop origin/feature/validate-order
```

**Không đảo thứ tự hai đầu trong phép so sánh:** với `git diff A...B`, Git so sánh **merge-base(A, B) → B**. Viết `source...destination` sẽ thể hiện thay đổi của destination kể từ điểm chung, sai mục tiêu kiểm tra thay đổi source.

### Phân biệt `..` và `...` trong Git

| Lệnh | Kết quả | Dùng khi nào? |
| --- | --- | --- |
| `git log A..B` | Commit ở `B` mà `A` không có (tập reachable). | Xem commit độc lập phía source khi đặt `A=destination`, `B=source`. |
| `git log A...B` | Commit thuộc **một trong hai nhánh** nhưng không thuộc cả hai. | Xem hai bên đã phát triển khác nhau thế nào; dùng `--left-right` để phân biệt. |
| `git diff A B` hoặc `git diff A..B` | Chênh lệch trực tiếp giữa hai cây mã tại `A` và `B`. | So sánh trạng thái cuối cùng, bao gồm khác biệt do destination tiến lên. |
| `git diff A...B` | Chênh lệch từ **merge-base(A, B)** đến cây mã tại `B`. | Ước lượng thay đổi do nhánh source đóng góp so với điểm tách nhánh. |
| `git merge-base A B` | Tìm một common ancestor tốt nhất của hai commit/ref. | Xác định điểm chung để lý giải phạm vi diff. |

Trong lịch sử phức tạp có thể có **nhiều merge-base tốt nhất**; `git diff A...B` có thể báo lỗi nếu không có duy nhất một merge-base phù hợp. Khi đó cần xem lại đồ thị commit và chiến lược so sánh. Các lệnh trên mô tả **Git CLI**; cách Bitbucket Cloud chọn và trình bày diff có thể có xử lý riêng, vì vậy **kết luận cuối cùng về phạm vi PR phải dựa trên màn hình review thực tế**.

### Vì sao `git diff destination source` có thể gây hiểu nhầm?

Giả sử từ điểm chung `B`, nhánh `develop` đã thêm `docs/operations.md`, còn nhánh feature chưa cập nhật thay đổi đó. Khi chạy `git diff origin/develop origin/feature/validate-order`, Git có thể hiển thị tệp tài liệu như thể “bị xóa” ở trạng thái source so với destination. Nhưng người làm tính năng **không nhất thiết đã xóa tệp**: hai nhánh chỉ đang có cây mã khác nhau.

Để review những gì feature thay đổi từ điểm tách nhánh, dùng `git diff destination...source` và đối chiếu nội dung **Diff/Files changed** của PR. Để biết liệu hai nhánh có thể merge an toàn, cần xét thêm thay đổi mới trên destination, kiểm tra conflict và chạy test.

## 5. Tạo PR đúng source, destination trong Bitbucket Cloud

Giả sử bạn đã commit và push `feature/validate-order` lên repository `acme-dev/portal-api`. Quy trình thông thường:

1. Vào Bitbucket Cloud, mở đúng **workspace** và **repository**.
2. Chọn **Pull requests → Create pull request** (hoặc thao tác tạo PR tương ứng trên trang branch).
3. Tại phần chọn nhánh, xác nhận **Source repository / Source branch** là `acme-dev/portal-api` / `feature/validate-order`.
4. Xác nhận **Destination repository / Destination branch** là `acme-dev/portal-api` / `develop`; Bitbucket có thể điền sẵn một nhánh đích, nhưng bạn vẫn phải kiểm tra.
5. Xem phần **Commits** và **Diff/Files changed** nếu biểu mẫu có bản xem trước, hoặc kiểm tra tại PR ngay sau khi tạo. Nếu có các tệp hay commit không liên quan, dừng và kiểm tra lại cặp nhánh.
6. Điền **title**, mô tả thay đổi, lý do nghiệp vụ, cách kiểm thử, issue liên quan và người review theo quy ước nhóm.
7. Tạo PR, mở lại trang PR và kiểm tra **hai đầu nhánh, số commit, số tệp thay đổi và trạng thái kiểm tra**.

Nếu giao diện tạo PR chưa hiển thị đầy đủ diff, bạn có thể kiểm tra trước bằng Git CLI theo phần 6. Không nên nhấn Merge chỉ vì nút đang khả dụng; hãy đợi review, kết quả CI và các merge checks mà repository yêu cầu.

### Ghi đúng chiều trong tiêu đề/mô tả

```text
PR: fix(api): validate order payload

Source:      feature/validate-order
Destination: develop

Mục đích:
- Từ chối order payload không có mã sản phẩm.
- Thêm unit test cho trường hợp thiếu mã sản phẩm.

Phạm vi:
- src/orders/validate.ts
- test/orders/validate.spec.ts

Ngoài phạm vi:
- Không thay đổi schema database hay API public.

Kiểm chứng:
- Đã chạy unit test liên quan.
- Nhờ reviewer kiểm tra trường hợp order rỗng.
```

Với PR liên quan bảo mật, tránh dán credential, dữ liệu khách hàng hoặc thông tin nhạy cảm vào description và ảnh chụp.

## 6. Kiểm tra cặp nhánh và phạm vi bằng Git trước khi tạo PR

Các lệnh dưới đây giả sử **cả source và destination đều thuộc remote `origin`**. Chạy trong thư mục Git có quyền truy cập:

```bash
# Kiểm tra chính xác repository hiện tại và trạng thái làm việc
git remote -v
git status

# Lấy thông tin branch mới trên Bitbucket
git fetch origin
git branch -r

# Xem một số commit chỉ có ở source
git log origin/develop..origin/feature/validate-order --oneline

# Tóm tắt tệp thay đổi của source từ điểm chung
git diff --stat origin/develop...origin/feature/validate-order
git diff --name-status origin/develop...origin/feature/validate-order

# Đọc diff chi tiết
git diff origin/develop...origin/feature/validate-order
```

Nếu `origin/feature/validate-order` chưa tồn tại sau `git fetch`, có thể branch chưa được push hoặc tên nhánh/remote không đúng. Kiểm tra branch local:

```bash
git branch --show-current
git branch -vv
```

Nếu bạn **đã xác nhận đang đứng trên feature branch đúng** và có quyền push:

```bash
git push -u origin feature/validate-order
```

**Lưu ý:** PR dựa trên các commit đã được đẩy lên repository từ xa. Thay đổi chỉ tồn tại trong working tree, staging area hoặc commit local chưa push **không được đưa vào PR**.

### Xem cả commit chỉ có trên destination

```bash
# Các commit chỉ thuộc một trong hai phía: < là destination, > là source
git log --left-right --oneline origin/develop...origin/feature/validate-order

# Xác định điểm chung dùng để đối chiếu
git merge-base origin/develop origin/feature/validate-order
```

Nếu thấy nhiều commit chỉ có ở destination, bạn cần đánh giá xem source có đang thiếu những thay đổi quan trọng không. Không nhất thiết phải rebase hoặc merge destination vào source cho mọi PR; làm theo quy trình nhóm, nhất là khi feature branch được nhiều người sử dụng.

### Giới hạn của phép kiểm tra local

- `git fetch origin` cập nhật các ref theo cấu hình fetch hiện tại; nếu fork sử dụng remote khác hoặc nhánh không được fetch, tên `origin/*` có thể chưa tồn tại.
- Git CLI cho biết commit/diff tại các ref bạn đang có; trong khi PR trên Bitbucket có thể cập nhật khi **source hoặc destination chuyển HEAD**.
- Diff không tự phát hiện mọi vấn đề khi hợp nhất: conflict, kiểm thử thất bại, khác biệt về cấu hình môi trường hoặc quy tắc branch cần kiểm tra riêng.
- Nếu source và destination **không có lịch sử chung**, `git merge-base` có thể không trả kết quả và lệnh ba chấm không dùng được như ví dụ; cần xem lại nguồn gốc branch trước khi mở PR.

## 7. Pull request từ fork: hai repository, hai nhánh

Một contributor bên ngoài có thể tạo **fork** của repository gốc, sửa mã trên fork và đề nghị nhập vào upstream. Khi đó phải kiểm tra cả **repository** lẫn **branch**, vì cùng tên `main` hoặc `feature/*` có thể xuất hiện ở nhiều repository khác nhau.

```text
Source repository:      an-dev/portal-api-fork
Source branch:          feature/validate-order
Destination repository: acme-dev/portal-api
Destination branch:     main
```

Nếu đã có hai remote local:

```bash
git remote -v
# origin   -> fork của bạn
# upstream -> repository gốc

git fetch origin
git fetch upstream

git log upstream/main..origin/feature/validate-order --oneline
git diff --stat upstream/main...origin/feature/validate-order
```

Tên `origin` và `upstream` là **quy ước**, không phải bắt buộc. Hãy xem `git remote -v` trước khi chạy; đừng sao chép lệnh rồi giả định `origin` luôn trỏ tới repository gốc.

**Bảo mật khi review từ fork:** Mã từ fork có thể chưa đáng tin, đặc biệt khi kích hoạt Pipelines, truy cập runner hoặc chạy script trong môi trường có secret. Không tự động cấp token/secret cho mã chưa review; dùng các chính sách CI/CD của tổ chức. Người tạo PR từ fork thường không có quyền push trực tiếp vào destination, nhưng có thể gửi thay đổi qua PR nếu repository cho phép.

## 8. Nhánh phụ thuộc và PR có phạm vi quá rộng

Giả sử An tạo `feature/payment-api` từ `develop`. Trước khi PR của An được merge, Bình tạo `feature/payment-ui` **từ nhánh của An** vì giao diện cần API mới:

```text
develop:             A --- B
                           \
payment-api:                C --- D
                                   \
payment-ui:                         E --- F
```

Nếu Bình mở `feature/payment-ui → develop`, PR có thể chứa **C, D, E, F**: cả phần API của An và UI của Bình. Đó là **PR phụ thuộc**, nhưng reviewer UI có thể không muốn review lại mã API.

Có hai cách tổ chức (theo quy trình và khả năng giao diện hiện tại):

- **PR xếp tầng (stacked PR):** Bình tạm chọn destination là `feature/payment-api`, khi đó phạm vi đề nghị review tập trung vào **E, F**. Sau khi PR của An được merge, Bình cập nhật nhánh hoặc điều chỉnh destination nếu nền tảng và quy định nhóm cho phép, rồi **kiểm tra lại toàn bộ diff**.
- **PR độc lập:** Tách phần UI có thể hoạt động độc lập khỏi nhánh của An, hoặc chờ API được merge vào `develop` rồi tạo feature branch từ `develop`. Mục tiêu là đưa vào PR đúng phạm vi reviewer có thể hiểu và xác minh.

Nếu bạn cần đổi destination sau khi mở PR, hãy kiểm tra chức năng chỉnh sửa PR hiện có và quyền của bạn trong Bitbucket Cloud. Khi không thể sửa an toàn, có thể đóng PR sai và mở PR mới; thông báo cho reviewer để tránh mất dấu thảo luận. Đổi destination có thể khiến danh sách commit/diff thay đổi đáng kể, vì vậy **phải review lại phạm vi**, không chỉ đổi một nhãn.

## 9. Các lỗi chọn nhánh và cách chẩn đoán

| Hiện tượng trên PR | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| PR định đưa hotfix vào `release/1.8` nhưng destination là `main`. | Giao diện chọn nhánh mặc định hoặc người tạo chưa đối chiếu yêu cầu phát hành. | Kiểm tra mục tiêu phát hành, chọn đúng destination, xem lại diff/PR trước khi gửi review. |
| PR có hàng chục commit không thuộc công việc. | Source được tạo từ branch khác chưa merge, hoặc chọn sai destination. | Dùng `git log destination..source` và `git diff destination...source`, kiểm tra điểm tách nhánh. |
| PR không có commit hoặc không có thay đổi để review. | Chọn nhầm cùng nhánh; commit chưa push; source đã được merge; hoặc thay đổi đã được áp dụng tương đương. | Kiểm tra Source/Destination, `git branch -vv`, `git log`, rồi push commit hợp lệ nếu thiếu. |
| Diff hiển thị xóa một tệp mà source không hề xóa. | Đang dùng so sánh cây `git diff destination source`; destination có tệp mới còn source chưa có. | Xem lại diff ba chấm từ merge-base và bản Diff trên PR; đừng tự kết luận source xóa file. |
| PR hiện conflict sau khi destination thay đổi. | Hai nhánh sửa vùng nội dung xung đột hoặc nhánh nguồn chưa tương thích với cập nhật mới. | Xem conflict, áp dụng quy trình cập nhật source theo nhóm, chạy lại test và review. |
| PR từ fork đi đến repository cá nhân thay vì repo tổ chức. | Chọn sai **destination repository**. | Đối chiếu cả workspace/repo và branch đích, rồi sửa hoặc mở PR đúng nơi. |
| Có tệp bí mật hoặc mã không liên quan trong diff. | Commit nhầm file, chia sẻ branch với thay đổi khác hoặc tạo PR từ nền sai. | Dừng review/merge, xử lý secret theo quy trình, tách commit/branch đúng cách rồi cập nhật PR. |
| PR được phê duyệt nhưng chưa merge được. | Merge checks, branch restrictions, build thất bại hoặc conflict. | Kiểm tra trạng thái review, Pipelines và quyền trên đúng destination; không bỏ qua policy. |

### Quy trình 5 bước khi PR có vẻ sai

1. **Đọc lại đủ bốn ô:** source repository, source branch, destination repository, destination branch.
2. **Đọc tab Commits** để phát hiện commit lạ hoặc thiếu commit.
3. **Đọc tab Diff/Files changed** để phát hiện tệp ngoài phạm vi và dữ liệu nhạy cảm.
4. **Đối chiếu Git CLI** với đúng hai remote branch, kiểm tra merge-base và lịch sử phụ thuộc.
5. **Sửa nhánh/PR theo quy trình**, xác nhận phạm vi mới và báo reviewer nếu thay đổi lớn.

## 10. Checklist trước khi gửi PR cho reviewer

- [ ] Tôi đã xác nhận đúng **workspace/repository**, nhất là khi dùng fork.
- [ ] Source branch thực sự chứa các commit muốn review và đã push đủ lên Bitbucket.
- [ ] Destination branch đúng với **phiên bản sản phẩm** hoặc quy trình tích hợp.
- [ ] PR hiển thị chiều **source → destination** như dự kiến.
- [ ] Danh sách commit không có commit của người khác ngoài phạm vi đã thống nhất.
- [ ] Diff không có tệp sinh tự động, log, khóa riêng, token hoặc dữ liệu khách hàng ngoài ý muốn.
- [ ] Số lượng tệp/commit phù hợp với mô tả công việc; nếu PR rộng, đã giải thích lý do hoặc tách nhỏ.
- [ ] Đã kiểm tra thay đổi mới ở destination, conflict và test liên quan.
- [ ] Title/description nêu rõ mục tiêu, phạm vi, cách kiểm chứng và phần ngoài phạm vi.
- [ ] Reviewer phù hợp đã được mời, và branch restrictions/merge checks/Pipelines được tôn trọng.

## 11. Bài thực hành: chọn nhánh và kiểm tra phạm vi

**Bối cảnh giả định:** Repository `acme-dev/portal-api` có ba nhánh: `main` (phiên bản đang phát hành), `develop` (tích hợp tính năng mới), `release/1.8` (chuẩn bị phát hành). Bạn được giao sửa lỗi xác thực cho bản `1.8` và phát triển tìm kiếm cho phiên bản kế tiếp.

### Bài A — Chọn source và destination

Với mỗi yêu cầu, ghi cặp `source → destination` và giải thích vì sao:

1. Sửa bug xác thực phải có trong bản `1.8`, code nằm trên `hotfix/v18-auth`.
2. Tính năng tìm kiếm đang phát triển trên `feature/search-api`; nhóm tích hợp tính năng mới ở `develop`.
3. Contributor dùng fork `lan-dev/portal-api` và branch `docs/improve-readme`; muốn đề nghị sửa tài liệu của `acme-dev/portal-api` ở `main`.
4. Branch `feature/ui-new` được tách từ `feature/api-new`, nhánh API chưa được merge; reviewer chỉ cần xem phần UI.

### Bài B — Xác minh bằng Git

Trong repository thực hành có source và destination tương ứng, chạy (thay `develop`, `feature/search-api` bằng tên thực tế):

```bash
git fetch origin
git log origin/develop..origin/feature/search-api --oneline
git log --left-right --oneline origin/develop...origin/feature/search-api
git merge-base origin/develop origin/feature/search-api
git diff --stat origin/develop...origin/feature/search-api
git diff --name-status origin/develop...origin/feature/search-api
```

Ghi lại: **commit nào chỉ có trong source**, **destination có commit riêng không**, **điểm chung gần nhất**, và **những tệp nào đang nằm trong diff**. So sánh với các tab Commits và Diff/Files changed trên Bitbucket. Không cần merge hoặc sửa history để hoàn thành phần thực hành.

### Câu hỏi kiểm tra

1. Vì sao `feature/search-api → main` có thể sai khi nhóm yêu cầu mọi feature vào `develop`?
2. Sự khác nhau giữa `git log A..B` và `git diff A...B` là gì?
3. PR có thể không có thay đổi dù working tree local đang chứa nhiều file mới không? Tại sao?
4. Khi destination có thêm commit sau ngày tạo PR, phạm vi và khả năng merge có thể thay đổi thế nào?
5. Trong trường hợp fork, vì sao phải xác nhận cả source repository và destination repository?
6. Nếu PR chứa cả commit của feature nền chưa merge, bạn có thể làm gì để giảm phạm vi review?

**Đáp án gợi ý:** (1) Sai đích tích hợp, bỏ qua quy trình kiểm thử/review của nhóm; (2) `log A..B` liệt kê commit ở B mà A không có, còn `diff A...B` so sánh nội dung từ merge-base tới B; (3) Có, PR chỉ phản ánh commit đã push, không bao gồm file local chưa commit/push; (4) Có thể đổi merge-base/hiển thị diff, phát sinh conflict hoặc kiểm tra lại CI; (5) Tránh gửi thay đổi vào fork cá nhân hoặc nhánh không mong muốn; (6) PR xếp tầng vào nhánh nền hoặc tách branch độc lập theo quy trình.

## 12. Tài liệu tham khảo

- [Atlassian Bitbucket Cloud — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): quy trình tạo và chọn nhánh cho PR.
- [Atlassian Bitbucket Cloud — Pull requests](https://support.atlassian.com/bitbucket-cloud/docs/pull-requests/): tài liệu về review, hoạt động và quy trình PR.
- [Git — git-diff](https://git-scm.com/docs/git-diff): so sánh hai cây mã và ý nghĩa `A...B`.
- [Git — git-log](https://git-scm.com/docs/git-log): lọc commit theo các tập reachable và symmetric difference.
- [Git — git-merge-base](https://git-scm.com/docs/git-merge-base): tìm common ancestor của hai nhánh.
- [Git — gitrevisions](https://git-scm.com/docs/gitrevisions): giải thích `..`, `...`, parent và ref.

## Tổng kết

Một PR đúng bắt đầu từ **source repository + source branch**, hướng tới **destination repository + destination branch** theo nhu cầu tích hợp hoặc phát hành. Trước khi mời review, hãy xem **commits** và **diff**, kiểm tra thêm bằng `git log destination..source` và `git diff destination...source` khi cần, rồi đối chiếu lại trong Bitbucket Cloud. Những bước này giúp reviewer tập trung vào đúng phạm vi thay đổi, giảm merge nhầm nhánh, tránh kéo theo commit ngoài ý muốn và hỗ trợ quy trình code review, merge checks và CI/CD an toàn.
