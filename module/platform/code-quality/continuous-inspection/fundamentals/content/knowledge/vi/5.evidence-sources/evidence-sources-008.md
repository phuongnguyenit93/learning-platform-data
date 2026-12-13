# Thông tin Git để xác định thay đổi và nguồn gốc dòng mã

Khi một công cụ phân tích phát hiện vấn đề, nhóm cần biết phát hiện nằm ở phiên bản mã nào, dòng mã đó được thay đổi trong commit nào và thay đổi thuộc pull request (PR) nào. Git cung cấp bằng chứng về lịch sử và quan hệ giữa các phiên bản: commit, nhánh, diff, lịch sử file và thông tin blame. Những dữ liệu này giúp nhóm khoanh vùng thay đổi, liên kết cảnh báo với PR, tìm bối cảnh của một dòng mã và kiểm tra kết quả phân tích có khớp với đúng phiên bản hay không.

Thông tin Git là bằng chứng về lịch sử được lưu trong repository. Nó hỗ trợ điều tra và truy vết, nhưng không tự chứng minh mã đúng, người ghi tên trong commit là người thực sự viết mã, hay một dòng mã có ý định nghiệp vụ nào đó. Cần đọc metadata cùng diff, nội dung commit, PR, test và bối cảnh kỹ thuật trước khi kết luận.

## Git cung cấp những loại bằng chứng nào?

Các thành phần Git thường được dùng trong quy trình kiểm tra chất lượng liên tục gồm:

| Dữ liệu | Cho biết điều gì? | Dùng trong kiểm tra chất lượng |
|---|---|---|
| **Commit ID (SHA)** | Định danh một đối tượng commit cụ thể trong repository. | Gắn kết quả phân tích, test và cảnh báo với đúng phiên bản mã. |
| **Parent commit** | Commit cha mà commit hiện tại được xây dựng từ đó; merge commit có thể có nhiều cha. | Hiểu quan hệ lịch sử và xác định điểm so sánh. |
| **Branch và ref** | Tên tham chiếu đến commit, ví dụ nhánh nguồn PR hoặc nhánh chính. | Xác định nhánh đang phân tích và nhánh đích để so sánh. |
| **Diff** | Những thay đổi giữa hai trạng thái cây file. | Xác định file và dòng được thêm, sửa hoặc xóa trong PR. |
| **Git log** | Chuỗi commit, thông điệp, tác giả, thời gian và file thay đổi. | Tìm commit liên quan và bối cảnh của một thay đổi. |
| **Git blame** | Commit được Git gán là lần thay đổi gần nhất cho từng dòng hiện tại. | Lần theo commit và người được ghi nhận trong lịch sử của một dòng. |
| **File history** | Các commit đã thay đổi một file hoặc đường dẫn. | Tìm các lần sửa trước, thay đổi hồi quy và lịch sử đổi tên. |
| **Tag** | Tham chiếu có tên thường dùng để đánh dấu phiên bản hoặc lần phát hành. | So sánh chất lượng giữa các mốc phát hành. |

Các dữ liệu này bổ sung cho nhau. Diff trả lời “đã thay đổi gì giữa hai phiên bản”; log trả lời “những commit nào đã diễn ra”; blame trả lời “commit nào được gán cho dòng hiện tại”; còn commit ID giúp liên kết mọi kết quả với một phiên bản xác định.

## Commit ID và metadata: xác định đúng phiên bản

Commit là một đối tượng trong lịch sử Git, chứa tham chiếu đến cây file (tree), commit cha, thông điệp và metadata tác giả/người tạo commit. Commit ID thường được hiển thị dưới dạng chuỗi SHA. Repository có thể sử dụng định dạng object hash khác nhau; trong mọi trường hợp, hãy dùng ID do chính repository và hệ thống CI cung cấp thay vì tự suy ra từ tên nhánh.

Một số lệnh hữu ích:

```bash
# Commit hiện tại trong workspace
git rev-parse HEAD

# Metadata của commit hiện tại
git show --no-patch --format=fuller HEAD

# Các commit gần đây và file được thay đổi
git log --oneline --decorate -n 10
git log --stat -n 5

# Nội dung và thay đổi của một commit cụ thể
git show <commit-sha>
```

Khi điều tra một cảnh báo, hãy ghi nhận ít nhất commit được phân tích và commit PR đang trỏ tới. Nếu hai giá trị khác nhau, cần hiểu lý do: CI có thể phân tích merge commit tổng hợp, nhánh đã được cập nhật sau lần chạy, hoặc báo cáo được lưu từ lần chạy trước. Đừng gắn cảnh báo vào PR chỉ dựa trên tên nhánh vì nhánh có thể di chuyển tới commit mới.

### Author và committer không phải cùng một khái niệm

Git lưu metadata **author** (người được ghi nhận là tác giả nội dung thay đổi) và **committer** (người tạo đối tượng commit trong lịch sử hiện tại). Hai trường này có thể khác nhau, ví dụ khi một thay đổi được cherry-pick, áp dụng lại hoặc được tích hợp bởi người khác. Tên và email trong metadata do người tạo commit cung cấp; tự chúng không phải bằng chứng xác thực danh tính.

Commit có thể được ký bằng khóa số. Khi quy trình yêu cầu xác minh chữ ký, có thể dùng `git verify-commit <commit-sha>` và kiểm tra cấu hình tin cậy của khóa. Chữ ký hợp lệ giúp xác nhận commit được ký bằng khóa tương ứng và nội dung không bị thay đổi sau khi ký; việc gắn khóa đó với một cá nhân vẫn phụ thuộc vào cách tổ chức quản lý và xác minh danh tính khóa. Không phải mọi repository đều yêu cầu commit có chữ ký.

Vì vậy, khi ghi nhận nguồn gốc thay đổi, hãy phân biệt “Git ghi author là…” với “đã xác minh người này là tác giả”. Cách diễn đạt chính xác giúp tránh quy trách nhiệm sai khi điều tra lỗi hoặc lỗ hổng.

## Diff và merge base: xác định chính xác phần thay đổi

Để biết một PR đã thay đổi những gì, cần so sánh nhánh nguồn với nhánh đích. Với một nhánh PR có commit mới nhất là `HEAD`, merge base là tổ tiên chung gần nhất giữa nhánh nguồn và nhánh đích. Diff ba chấm thường được dùng để xem các thay đổi trên nhánh nguồn kể từ merge base:

```bash
# Cập nhật refs của nhánh đích trước khi so sánh
git fetch origin main

# Xác định điểm chung của nhánh đích và HEAD
git merge-base origin/main HEAD

# Xem các thay đổi của nhánh hiện tại kể từ merge base
git diff --find-renames origin/main...HEAD

# Chỉ xem tên file thay đổi và trạng thái
git diff --name-status --find-renames origin/main...HEAD

# Xem thay đổi của một file cụ thể
git diff origin/main...HEAD -- src/orders/OrderService.java
```

Trong ví dụ, `origin/main` là ref nhánh đích đã fetch; thay bằng ref thực tế của repository. Cú pháp `A...B` trong `git diff` so sánh merge base của A và B với B. Nó phù hợp để xem thay đổi của nhánh PR kể từ điểm chung. Cú pháp `A..B` hoặc `A B` so sánh trực tiếp hai cây trạng thái; hai cách so sánh trả lời câu hỏi khác nhau khi nhánh đích đã tiến lên.

Khi đọc diff, hãy kiểm tra cả file thêm, sửa, xóa và đổi tên. File bị xóa có thể loại bỏ một kiểm tra bảo vệ; file đổi tên có thể khiến hệ thống hiển thị thay đổi như xóa cộng thêm nếu không nhận diện rename. Với thay đổi lớn, có thể xem thống kê trước rồi đi sâu vào từng file:

```bash
git diff --stat origin/main...HEAD
git diff --check origin/main...HEAD
```

`git diff --check` phát hiện một số vấn đề định dạng whitespace trong diff, chẳng hạn trailing whitespace. Đây là kiểm tra hỗ trợ, không thay thế lint, test hay review.

### Vì sao merge base quan trọng?

Giả sử nhánh chính đã có thêm commit sau khi nhánh tính năng được tạo. Nếu chỉ so sánh với một commit cũ đã lưu trong cấu hình, PR có thể bị tính thừa thay đổi hoặc thiếu thay đổi. Nếu nhánh đích được cập nhật, rebase hoặc merge, điểm so sánh có thể thay đổi. Công cụ phân tích cần nhận đúng nhánh đích và commit nguồn để xác định new code, file thay đổi và issue mới.

Trong CI, hãy ghi lại cả source SHA và base SHA được dùng cho phân tích PR. Nếu pipeline chạy trên merge commit tạm thời do nền tảng PR tạo, cần biết đó là commit nào và nó đại diện cho phép hợp nhất nào. Không nên nhầm SHA của merge commit kiểm thử với SHA của nhánh nguồn PR.

## Git blame: lần theo nguồn gốc của dòng mã

`git blame` hiển thị commit được Git gán cho từng dòng trong phiên bản file hiện tại. Lệnh này hữu ích khi một cảnh báo xuất hiện trên một dòng cụ thể và reviewer muốn biết dòng đó được đưa vào hoặc sửa lần gần nhất trong commit nào.

```bash
# Xem nguồn gốc các dòng của file
git blame src/orders/OrderService.java

# Chỉ xem một khoảng dòng
git blame -L 40,65 -- src/orders/OrderService.java

# Mở commit được gán cho một dòng
git show <commit-sha>
```

Một quy trình điều tra thường là:

1. Mở cảnh báo và ghi lại file, dòng, rule cùng commit được phân tích.
2. Chạy blame trên đúng phiên bản file của commit đó hoặc checkout đúng commit trước khi chạy.
3. Ghi nhận commit được gán cho dòng và xem nội dung commit bằng `git show`.
4. Đọc diff của commit cùng các dòng lân cận để hiểu thay đổi và lý do được nêu trong thông điệp.
5. Kiểm tra lịch sử trước đó và PR liên quan nếu cần bối cảnh rộng hơn.

**Blame không xác định chắc chắn người đầu tiên viết dòng mã.** Nó thường chỉ ra commit gần nhất mà Git gán cho dòng hiện tại. Một dòng có thể đã được sao chép, di chuyển, định dạng lại hoặc viết lại; commit cuối cùng có thể là commit refactor chứ không phải nơi ý tưởng hoặc lỗi xuất hiện ban đầu. Thông điệp commit cũng chỉ là thông tin do người tạo commit cung cấp, không nhất thiết giải thích đầy đủ quyết định thiết kế.

### Theo dõi dòng mã đã di chuyển hoặc sao chép

Khi một hàm được di chuyển hoặc sao chép sang file khác, blame mặc định có thể gán dòng cho commit di chuyển hoặc sao chép. Git có tùy chọn nhận diện một số trường hợp di chuyển và sao chép để lần ngược lịch sử tốt hơn:

```bash
# Tìm các dòng được di chuyển trong cùng file
git blame -M src/orders/OrderService.java

# Thử nhận diện dòng được sao chép từ file khác
git blame -C src/orders/OrderService.java
```

Các tùy chọn này dựa trên so khớp nội dung và heuristic; chúng hữu ích để điều tra nhưng không bảo đảm phục hồi chính xác nguồn gốc về mặt ý nghĩa. Với refactor lớn, nên kết hợp blame với `git log`, `git show`, lịch sử file và PR. Đừng coi kết quả heuristic là kết luận về quyền sở hữu hoặc trách nhiệm cá nhân.

## Lịch sử file và truy tìm thay đổi trước đó

`git log -- <path>` liệt kê commit tác động đến một đường dẫn. Khi file được đổi tên, `--follow` có thể giúp theo dõi lịch sử của file qua một số lần đổi tên:

```bash
# Lịch sử của một đường dẫn
git log --oneline -- src/orders/OrderService.java

# Theo dõi lịch sử qua rename cho một file
git log --follow --oneline -- src/orders/OrderService.java

# Tìm commit có thêm hoặc xóa một chuỗi nội dung
git log -S'calculateTotal' --oneline -- src/orders/OrderService.java

# Xem diff của một commit được tìm thấy
git show <commit-sha> -- src/orders/OrderService.java
```

Tùy chọn `-S` tìm thay đổi về số lần xuất hiện của chuỗi được chỉ định; nó hữu ích để tìm nơi một đoạn văn bản hoặc tên hàm được thêm hay xóa. Nó không hiểu ngữ nghĩa chương trình, nên có thể bỏ sót thay đổi tương đương được viết lại theo cách khác. Khi tìm kiếm mẫu phức tạp hơn, có thể cân nhắc `-G` để tìm diff có dòng khớp biểu thức chính quy.

Git lưu lịch sử theo commit và đường dẫn; rename không phải lúc nào cũng được lưu như một sự kiện đổi tên riêng. Git thường suy luận rename dựa trên độ tương đồng nội dung trong diff. Vì vậy, `--follow` hữu ích nhưng không phải cơ chế truy vết hoàn hảo cho mọi chuỗi di chuyển, chia tách hoặc hợp nhất file.

## Kết nối thông tin Git với kết quả phân tích chất lượng

Để cảnh báo có thể điều tra được, kết quả phân tích nên gắn với các thông tin sau:

| Thông tin cần lưu | Mục đích |
|---|---|
| Repository hoặc project key | Biết kết quả thuộc dự án nào. |
| Source commit SHA | Xác định chính xác phiên bản mã được phân tích. |
| Base commit hoặc target branch | Xác định cách tính diff và phạm vi mã mới. |
| PR ID và source/target refs | Liên kết kết quả với yêu cầu review cụ thể. |
| File path và vị trí cảnh báo | Đưa reviewer đến đúng đoạn mã. |
| Rule, severity và loại issue | Hiểu loại vấn đề và mức độ ưu tiên. |
| Kết quả test và coverage cùng commit | Kiểm tra dữ liệu xác nhận hành vi có cùng nguồn phiên bản. |
| Thời điểm chạy và trạng thái pipeline | Phân biệt kết quả hiện tại với báo cáo cũ hoặc chạy lại. |

Khi người viết push commit mới, cảnh báo có thể chuyển dòng hoặc biến mất vì nội dung và vị trí thay đổi. Một kết quả cũ vẫn có giá trị lịch sử nhưng không nên được hiển thị như kết quả hiện tại của commit mới. CI và hệ thống quản lý chất lượng cần liên kết rõ kết quả với SHA, đồng thời đánh dấu kết quả cũ khi PR thay đổi.

Với phân tích mã mới, SCM giúp công cụ phân biệt issue tồn tại từ trước với issue xuất hiện trong phần thay đổi. Nếu thiếu lịch sử, sai nhánh đích hoặc sai merge base, phân loại “new issue” có thể sai. Do đó, cần xác nhận metadata Git trước khi dùng số issue mới hoặc Quality Gate làm điều kiện hợp nhất.

## Giới hạn và rủi ro khi diễn giải nguồn gốc

Git là một nguồn bằng chứng mạnh về nội dung và quan hệ lịch sử, nhưng cần hiểu các giới hạn sau:

- **Lịch sử có thể được viết lại:** rebase, amend, squash và force-push có thể tạo commit ID mới hoặc làm thay đổi chuỗi commit quan sát được trên nhánh. SHA cũ vẫn có thể còn trong reflog hoặc bản sao repository, nhưng không nhất thiết còn được tham chiếu từ nhánh hiện tại.
- **Squash làm gộp lịch sử:** một PR có nhiều commit có thể được hợp nhất thành một commit. Blame sau đó có thể gán nhiều dòng cho commit squash, làm mất chi tiết commit ban đầu trên nhánh đã bị loại bỏ.
- **Cherry-pick tạo commit mới:** nội dung thay đổi có thể tương tự nhưng commit ID, parent và committer khác. Không nên nhận diện một thay đổi chỉ bằng SHA khi nó đã được cherry-pick sang nhánh khác.
- **Rename và copy được suy luận:** Git nhận diện di chuyển dựa trên nội dung và ngưỡng tương đồng; kết quả có thể thay đổi theo cách diff được tạo.
- **Metadata danh tính có thể tự khai báo:** author name/email không tự xác thực người thực hiện thay đổi. Chữ ký số chỉ có ý nghĩa khi khóa và danh tính được xác minh theo chính sách.
- **Blame gán commit gần nhất:** thay đổi định dạng hoặc refactor có thể làm thay đổi attribution dù logic ban đầu không đổi.
- **Mã sinh tự động và mã nhập từ bên ngoài:** lịch sử của chúng có thể phản ánh công cụ sinh mã hoặc quá trình đồng bộ, không phản ánh người thiết kế logic gốc.

Khi điều tra sự cố hoặc cảnh báo bảo mật, hãy dùng Git để tìm đầu mối và bối cảnh. Quyết định nguyên nhân gốc cần kết hợp yêu cầu, code review, test, log runtime, tài liệu thiết kế và trao đổi với người hiểu hệ thống. Tránh dùng blame như công cụ quy trách nhiệm cá nhân.

## Đảm bảo CI có đủ lịch sử Git

Một số pipeline chỉ checkout commit hiện tại hoặc dùng shallow clone để tiết kiệm thời gian. Điều này có thể đủ cho build và test, nhưng không đủ cho một số tác vụ cần lịch sử, blame, merge base hoặc phân tích new code.

Khi cấu hình CI, hãy xác định yêu cầu của scanner và nền tảng Git:

1. Checkout đúng source commit của PR và fetch ref nhánh đích cần so sánh.
2. Lấy đủ lịch sử để xác định merge base và thông tin blame cần thiết. Nếu dùng shallow clone, kiểm tra độ sâu có đủ cho phạm vi phân tích hay không; có thể cần fetch thêm lịch sử.
3. Bảo đảm submodule hoặc nội dung phụ thuộc được lấy về nếu chúng nằm trong phạm vi cần phân tích.
4. Truyền đúng metadata PR, source branch, target branch và commit SHA theo cơ chế tích hợp của nền tảng.
5. Chạy scanner trong workspace có đúng file nguồn và metadata SCM.
6. Xem log để xác nhận scanner nhận diện được repository, nhánh, commit và thông tin blame; xử lý cảnh báo thiếu SCM data.

Ví dụ các lệnh Git cơ bản trong một job CI:

```bash
# Xác nhận phiên bản đang được checkout
git rev-parse HEAD

# Lấy nhánh đích để tính merge base
git fetch origin main
git merge-base origin/main HEAD

# Kiểm tra diff của PR
git diff --stat origin/main...HEAD
git diff --name-status --find-renames origin/main...HEAD

# Xem nguồn gốc một đoạn dòng trong file hiện tại
git blame -L 40,65 -- src/orders/OrderService.java
```

Đây là ví dụ lệnh, không phải cấu hình đầy đủ cho mọi nền tảng CI. Một số hệ thống checkout sẵn merge ref hoặc cung cấp biến chứa base SHA và head SHA; hãy dùng giá trị chính thức của job và xác minh bằng `git rev-parse` thay vì mặc định tên ref. Tránh fetch toàn bộ lịch sử nếu không cần thiết; chọn độ sâu đáp ứng yêu cầu của scanner và chính sách repository.

## Ví dụ điều tra một cảnh báo trên PR

Giả sử scanner báo một điều kiện kiểm tra quyền truy cập có thể bị bỏ qua trong `src/orders/OrderService.java` ở một dòng thuộc PR. Reviewer cần xác định cảnh báo mới xuất hiện hay đã tồn tại và bối cảnh thay đổi.

Một cách điều tra:

1. Ghi lại source SHA, base SHA, PR ID, file, dòng, rule và severity từ kết quả scanner.
2. Kiểm tra diff giữa nhánh đích và source commit để xác định dòng đó có được thêm hoặc sửa trong PR không.
3. Chạy blame trên đúng source commit để tìm commit được gán cho dòng hiện tại.
4. Mở commit bằng `git show` và đọc phần diff liên quan, bao gồm các dòng lân cận.
5. Dùng `git log --follow` nếu file đã đổi tên; dùng `git blame -M` hoặc `-C` nếu có dấu hiệu code được di chuyển hoặc sao chép.
6. Đọc PR và test liên quan để hiểu mục tiêu thay đổi, điều kiện nghiệp vụ và các trường hợp được kiểm tra.
7. Xác nhận cảnh báo trên commit mới nhất sau khi người viết cập nhật mã.

Ví dụ, blame có thể chỉ ra dòng điều kiện được sửa gần đây trong một commit refactor. Khi mở commit đó, reviewer thấy logic kiểm tra quyền đã được chuyển từ controller vào service. PR refactor có thể không phải nơi đầu tiên tạo ra lỗ hổng; nó chỉ là nơi thay đổi cuối cùng làm cảnh báo trở nên dễ nhận diện. Nhóm cần lần theo lịch sử trước đó và kiểm tra luồng dữ liệu thực tế trước khi xác định nguyên nhân.

Nếu dòng đó không xuất hiện trong diff của PR hiện tại, cảnh báo có thể là issue cũ được phát hiện lại, hoặc công cụ đang đánh giá phạm vi rộng hơn phần thay đổi. Điều này không làm cảnh báo mất giá trị. Nhóm cần phân loại theo chính sách new code và mức độ rủi ro, đồng thời ghi rõ vì sao issue được xử lý trong PR hiện tại hay được chuyển thành công việc riêng.

## Quy ước ghi nhận bằng chứng Git

Để người khác có thể tái hiện điều tra, hãy ghi lại bằng chứng ngắn gọn và đủ định danh:

- Repository và đường dẫn file.
- Source SHA và base SHA đã dùng khi phân tích.
- PR hoặc ticket liên quan.
- Lệnh hoặc thao tác Git đã dùng, ví dụ diff, log, blame.
- Commit SHA được tìm thấy và phần diff liên quan.
- Những giới hạn đã biết, như shallow clone, squash merge hoặc file được sinh tự động.
- Kết luận kỹ thuật và bước xác minh tiếp theo, chẳng hạn test nào được bổ sung hoặc reviewer nào xác nhận.

Không cần sao chép toàn bộ lịch sử commit vào PR. Hãy liên kết tới commit hoặc PR cụ thể và trích đúng phần thông tin cần thiết. Không đưa token, private key hoặc dữ liệu bí mật vào thông điệp commit hay báo cáo điều tra.

Git cung cấp nền tảng để truy vết thay đổi và nguồn gốc dòng mã trong quy trình kiểm tra chất lượng liên tục. Commit ID xác định phiên bản; diff và merge base xác định phần thay đổi; log và file history cho biết diễn tiến; blame giúp lần tới commit được gán cho dòng hiện tại. Khi CI checkout đủ lịch sử và gắn kết quả với đúng source/base SHA, nhóm có thể điều tra cảnh báo một cách nhất quán. Cần kết hợp những bằng chứng này với PR, test và ngữ cảnh kỹ thuật, đồng thời hiểu giới hạn của metadata và blame, để đưa ra kết luận chính xác và công bằng.
