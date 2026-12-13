# Vai trò của Git history, nhánh đích và mốc so sánh

Trong đánh giá chất lượng mã liên tục, nhóm thường muốn biết một pull request (PR) tạo ra vấn đề mới nào, phần mã cũ đang có những vấn đề gì và các chỉ số chất lượng thay đổi ra sao sau mỗi lần cập nhật. Để trả lời, hệ thống phải xác định chính xác phạm vi **mã mới (new code)** và **mã cũ (existing/legacy code)**.

Git history, nhánh đích và mốc so sánh (baseline) cung cấp cơ sở để xác định phạm vi đó. Git history lưu lại đồ thị commit và quan hệ giữa các phiên bản; nhánh đích cho biết PR đang đề xuất thay đổi so với nhánh nào; baseline xác định revision hoặc khoảng thời gian được dùng làm điểm tham chiếu khi tính toán. Nếu một trong ba yếu tố bị xác định sai, kết quả về finding mới, coverage, duplication và quality gate có thể không phản ánh đúng thay đổi.

## 1. Mã mới và mã cũ trong đánh giá liên tục

**Mã mới** là phần mã được xác định thuộc phạm vi thay đổi theo quy tắc so sánh mà dự án đã chọn. Trong PR, phạm vi này thường được xác định bằng cách so sánh commit của nhánh nguồn với một revision chung hoặc revision của nhánh đích. Trong báo cáo chất lượng dài hạn, mã mới cũng có thể được xác định theo một mốc phiên bản, ngày bắt đầu hoặc lần phân tích trước.

**Mã cũ** là phần mã nằm ngoài phạm vi mới theo cùng quy tắc. Mã cũ có thể vẫn chứa bug, code smell, duplication hoặc coverage thấp; việc gọi là “cũ” không có nghĩa mã đó tốt hay không cần xử lý. Nhãn này chỉ giúp phân biệt vấn đề tồn tại trước thay đổi hiện tại với vấn đề phát sinh trong phạm vi đang được đánh giá.

Phân biệt hai phạm vi giúp nhóm cải thiện dần codebase mà không bắt mọi PR phải giải quyết toàn bộ nợ kỹ thuật lịch sử. Một chính sách phổ biến là yêu cầu mã mới không tạo thêm vấn đề nghiêm trọng, đồng thời lập kế hoạch xử lý mã cũ theo rủi ro và mức độ thường xuyên thay đổi.

## 2. Git history cung cấp thông tin gì?

Git lưu lịch sử dưới dạng đồ thị các commit. Mỗi commit đại diện cho một trạng thái của kho mã và tham chiếu tới commit cha. Phần lớn commit thông thường có một cha; merge commit thường có từ hai cha trở lên. Các nhánh là những tham chiếu di chuyển tới commit, không phải bản sao độc lập của toàn bộ lịch sử.

Git history giúp xác định:

- Commit nào tạo ra trạng thái mã đang được kiểm tra.
- Những commit nào nằm trên nhánh nguồn và nhánh đích.
- Điểm tổ tiên chung giữa hai nhánh.
- Những tệp hoặc dòng mã đã được thêm, sửa, xóa, đổi tên hay di chuyển.
- Thay đổi nào xuất hiện trong một khoảng commit cụ thể.
- Ngữ cảnh của thay đổi thông qua thông điệp commit, diff và lịch sử tệp.

Một số lệnh Git hữu ích:

```bash
# Xem đồ thị commit rút gọn của các nhánh
git log --oneline --graph --decorate --all

# Xem lịch sử thay đổi của một tệp
git log --follow -- path/to/file

# Xem các commit thay đổi một tệp
git log --oneline -- path/to/file

# Tìm tổ tiên chung gần nhất của nhánh đích và HEAD
git merge-base origin/main HEAD
```

Các lệnh trên giúp điều tra lịch sử và xác định điểm so sánh. Cần thay `origin/main` bằng nhánh đích thực tế của PR; không nên giả định mọi repository đều dùng `main`.

### Lịch sử không tự định nghĩa mã mới

Git lưu sự kiện và quan hệ giữa các phiên bản, nhưng không tự quyết định chính sách chất lượng rằng “mã mới” bắt đầu từ đâu. Một nền tảng phân tích có thể dùng merge base, lần phân tích trước, mốc phiên bản hoặc một khoảng thời gian cấu hình. Vì vậy, cần phân biệt:

- **Git history:** dữ liệu về các commit và thay đổi.
- **Comparison point:** revision được chọn để so sánh hai trạng thái.
- **New-code definition:** quy tắc của nền tảng hoặc dự án xác định phần nào được xem là mới.
- **Quality baseline:** mốc chất lượng dùng để đánh giá các điều kiện trên mã mới hoặc xu hướng theo thời gian.

Các khái niệm này có liên hệ nhưng không đồng nghĩa. Cùng một Git history có thể tạo ra phạm vi mã mới khác nhau nếu dự án chọn baseline khác nhau.

## 3. Nhánh nguồn và nhánh đích của pull request

Một PR thường có:

- **Nhánh nguồn (source/head branch):** nơi chứa các commit đề xuất thay đổi.
- **Nhánh đích (target/base branch):** nhánh mà PR dự định hợp nhất vào, ví dụ `main`, `develop` hoặc một nhánh release.

Nhánh đích là một phần quan trọng của ngữ cảnh phân tích. Cùng một nhánh nguồn có thể tạo ra diff khác nhau khi so sánh với hai nhánh đích khác nhau. Ví dụ, PR hướng tới `release/2.x` có thể có phạm vi khác với PR hướng tới `main` vì hai nhánh đã phát triển theo những lịch sử riêng.

```mermaid
flowchart LR
    A((Commit chung)) --> B1[Nhánh đích: main]
    A --> B2[Nhánh nguồn: feature/report]
    B1 --> C1[Commit mới trên main]
    B2 --> C2[Commit PR 1]
    B2 --> C3[Commit PR 2]
    C1 -. cập nhật trong lúc PR mở .-> D[Phạm vi so sánh cần tính lại]
    C3 --> D
```

Khi nhánh đích có commit mới trong lúc PR đang mở, điểm tổ tiên chung hoặc diff có thể thay đổi. Một kết quả phân tích được tính trước khi nhánh đích cập nhật có thể không còn đại diện cho phép hợp nhất hiện tại. CI cần xác định revision nguồn, revision đích và chính sách cập nhật baseline một cách nhất quán.

## 4. Merge base là gì và vì sao quan trọng?

**Merge base** là commit tổ tiên chung được Git chọn làm điểm tham chiếu khi so sánh hai nhánh. Với một PR thông thường, merge base thường là cơ sở để xác định những thay đổi trên nhánh nguồn kể từ khi nhánh nguồn và nhánh đích tách ra.

Ví dụ:

```text
          A---B---C  (origin/main)
         /
P---Q---R
         \
          S---T      (feature/report)
```

Trong ví dụ này, `R` là tổ tiên chung gần nhất của hai nhánh. Phần thay đổi của nhánh nguồn so với điểm chung được thể hiện bởi các commit `S` và `T`. Nhánh đích cũng có các commit `A`, `B`, `C` sau điểm chung.

Có thể xác định merge base và xem diff bằng:

```bash
git fetch origin main
BASE=$(git merge-base origin/main HEAD)
git diff --stat "$BASE" HEAD
git diff --name-status "$BASE" HEAD
```

Đây là ví dụ cho shell kiểu Bash. Trong CI, `HEAD` phải là commit của nhánh nguồn đang được kiểm tra và `origin/main` phải là nhánh đích chính xác. Nếu nền tảng CI checkout một merge commit tạm thời, cần xác định rõ `HEAD` đang trỏ tới merge commit hay commit của nhánh nguồn; không nên mặc định chúng giống nhau.

### So sánh hai đầu mút và so sánh từ merge base

Git hỗ trợ nhiều cách tạo diff. So sánh trực tiếp hai revision cho biết khác biệt giữa hai trạng thái cụ thể. So sánh từ merge base tới HEAD nhánh nguồn cho biết thay đổi phía nhánh nguồn kể từ điểm chung. Một số nền tảng PR hiển thị diff theo cách riêng nhưng thường cũng dựa trên quan hệ giữa base và head.

Điều quan trọng là phải dùng cùng một quy tắc khi:

- Tính danh sách tệp thay đổi.
- Xác định dòng mã mới.
- Ánh xạ finding vào mã mới hay mã cũ.
- Thu thập coverage cho các dòng/nhánh mới.
- Đánh giá duplication và các metric khác trên phạm vi thay đổi.

Nếu mỗi công cụ dùng một điểm so sánh khác nhau, dashboard có thể cho kết quả mâu thuẫn. Ví dụ, một finding bị coi là mới trong báo cáo analyzer nhưng lại nằm ngoài diff mà công cụ review PR hiển thị.

## 5. Các loại baseline thường gặp

Không có một loại baseline phù hợp cho mọi quy trình. Cần chọn theo mục tiêu đánh giá và cách tổ chức phát hành.

| Loại baseline | Cách xác định | Phù hợp khi | Hạn chế cần lưu ý |
|---|---|---|---|
| Merge base với nhánh đích | Tổ tiên chung giữa nhánh nguồn và nhánh đích | Đánh giá phạm vi thay đổi của PR | Cần fetch đủ history và xác định đúng nhánh đích |
| Revision cố định | Một commit hoặc tag đã chọn | So sánh với phiên bản phát hành hoặc mốc dự án | Có thể bao gồm nhiều thay đổi tích lũy kể từ mốc đó |
| Lần phân tích trước | Kết quả phân tích trước của cùng nhánh/dự án | Theo dõi xu hướng liên tục theo nhánh | Phụ thuộc lần chạy trước có đầy đủ và đúng revision không |
| Mốc thời gian | Các thay đổi sau ngày hoặc giai đoạn đã chọn | Theo dõi chất lượng kể từ khi áp dụng chính sách mới | Khó ánh xạ chính xác khi tệp di chuyển hoặc lịch sử bị viết lại |
| Nhánh tham chiếu | So sánh với một nhánh được quy định | Các nhóm phát triển theo nhánh chuẩn chung | Cần cập nhật và bảo đảm nhánh tham chiếu luôn phù hợp |

Một dự án có thể dùng merge base cho PR và một mốc phát hành cho dashboard xu hướng. Khi trình bày kết quả, phải ghi rõ baseline nào đã được sử dụng.

### Chọn baseline theo mục tiêu

- Muốn biết PR đã thêm gì so với nhánh sẽ nhận thay đổi: dùng merge base với nhánh đích theo chính sách PR.
- Muốn đánh giá chất lượng của một phiên bản so với bản phát hành trước: dùng revision hoặc tag phát hành.
- Muốn theo dõi thay đổi trên một nhánh phát triển dài hạn: dùng lần phân tích trước hoặc một mốc được quản lý ổn định.
- Muốn áp dụng chính sách “clean as you code”: xác định rõ thời điểm bắt đầu hoặc đường cơ sở cho mã mới, sau đó giữ quy tắc nhất quán.

Không nên đổi baseline chỉ để làm số finding mới giảm hoặc để quality gate chuyển sang đạt. Nếu cần thay baseline vì nhánh đích hoặc chiến lược phát hành thay đổi, phải ghi nhận lý do và thời điểm thay đổi để người đọc hiểu sự khác biệt trong báo cáo.

## 6. Git history giúp nhận diện thay đổi như thế nào?

Một diff thường phân loại thay đổi thành:

- **Added:** nội dung mới được thêm vào.
- **Modified:** nội dung cũ được thay đổi.
- **Deleted:** nội dung bị xóa.
- **Renamed/moved:** tệp được đổi tên hoặc chuyển vị trí; Git thường suy luận thao tác này từ mức độ tương đồng của nội dung.

Khi tính mã mới, nền tảng có thể theo dõi dòng được thêm hoặc sửa. Việc xử lý dòng sửa khác nhau tùy công cụ: có công cụ xem cả dòng được thay thế là mới; có công cụ tập trung vào dòng được thêm. Cần hiểu định nghĩa của nền tảng trước khi so sánh số liệu.

Git cũng hỗ trợ truy vết lịch sử tệp và tác giả thông qua `git log`, `git blame` hoặc diff giữa revision. Những thông tin này hữu ích để hiểu vì sao một đoạn mã xuất hiện và thay đổi ra sao. Tuy nhiên, lịch sử tác giả không nên được dùng để quy kết chất lượng cá nhân. Mục tiêu là hiểu ngữ cảnh kỹ thuật và xác định đúng phạm vi sửa chữa.

### Tệp đổi tên hoặc di chuyển

Khi một tệp được đổi tên, công cụ Git có thể nhận diện rename dựa trên nội dung tương đồng. Nếu nền tảng phân tích không nhận diện được thao tác này, nó có thể xem toàn bộ tệp là xóa cũ và thêm mới, làm số liệu new code tăng bất thường.

Để giảm sai lệch:

- Kiểm tra diff có nhận diện rename/move hay không.
- Giữ thay đổi di chuyển tệp tách biệt với thay đổi logic lớn nếu có thể.
- Xác minh báo cáo coverage và finding vẫn ánh xạ đúng đường dẫn mới.
- Kiểm tra cách nền tảng xử lý tệp đã đổi tên khi tính mã mới.

## 7. Quan hệ giữa baseline và các chỉ số chất lượng

Baseline ảnh hưởng tới phạm vi mà các chỉ số được tính. Cùng một codebase có thể có kết quả khác nhau nếu phạm vi new code khác nhau.

### Finding mới

Một finding có thể được coi là mới nếu vị trí hoặc đoạn mã liên quan thuộc phạm vi thay đổi theo baseline. Nếu một finding cũ bị sửa, xóa hoặc chuyển vị trí, nền tảng có thể cập nhật trạng thái hoặc định danh finding. Cơ chế fingerprint và nhận diện issue của từng công cụ có thể ảnh hưởng tới kết quả.

### Coverage trên mã mới

Coverage trên mã mới thường đo mức độ các dòng hoặc nhánh thuộc phạm vi mới được thực thi trong các bài kiểm thử đã chạy. Nếu baseline sai hoặc báo cáo coverage thuộc revision khác, coverage có thể tăng/giảm không phản ánh thực tế. Cần bảo đảm test report và coverage report gắn với đúng commit và đường dẫn mã.

### Duplication

Duplication trên mã mới thường xem xét các đoạn mã lặp liên quan tới phần được thêm hoặc sửa, theo cách nhận diện của analyzer. Nếu phạm vi diff thay đổi do nhánh đích cập nhật hoặc tệp rename không được nhận diện, tỷ lệ duplication có thể thay đổi mà không có thay đổi logic tương ứng.

### Complexity và quy mô

Các chỉ số complexity có thể được báo cáo cho toàn bộ hàm/lớp bị ảnh hưởng, kể cả khi chỉ một phần nhỏ của hàm thay đổi. Vì vậy, cần đọc vị trí finding và phạm vi tính toán; không nên mặc định toàn bộ giá trị complexity là phần mới được viết trong PR.

| Chỉ số | Vai trò của baseline | Điều cần xác minh |
|---|---|---|
| New findings | Xác định finding thuộc phần thay đổi hay đã tồn tại | Vị trí, fingerprint và revision |
| New-code coverage | Xác định dòng/nhánh nào thuộc phạm vi đo | Commit của coverage report và cách xác định dòng mới |
| Duplication | Xác định phần mã mới được đưa vào so sánh | Phạm vi tệp, rename và cách phát hiện block trùng |
| Complexity | Xác định thành phần thay đổi được đánh giá | Phương thức/lớp liên quan và định nghĩa metric |
| Added/deleted LOC | Xác định hai đầu mút của diff | Nhánh đích, merge base và cách đếm dòng |

## 8. Ví dụ: nhánh đích thay đổi trong khi PR đang mở

Giả sử nhánh `feature/export` được tạo từ `main` tại commit `P`. Nhánh feature có hai commit `S` và `T`. Trong lúc PR mở, nhánh `main` nhận thêm các commit `A` và `B`.

Ban đầu:

```text
P---S---T  feature/export
 
P---A      main
```

Sau khi nhánh đích tiến thêm:

```text
P---S---T  feature/export
 \
  A---B    main
```

Điểm chung vẫn có thể là `P`, nhưng khi nhánh nguồn được cập nhật hoặc rebase, quan hệ commit và diff có thể thay đổi. Nếu `main` đã sửa cùng một tệp, PR có thể có xung đột hoặc phần thay đổi thực tế sau hợp nhất khác với phân tích cũ.

Quy trình phù hợp:

1. CI lấy đúng revision của nhánh nguồn và cập nhật thông tin nhánh đích.
2. Xác định merge base mới theo chính sách PR.
3. Tính lại diff và phạm vi mã mới.
4. Chạy build, test, scanner và thu báo cáo cho revision hiện tại.
5. Tính lại finding mới, coverage, duplication và quality gate.
6. Chỉ sử dụng kết quả gắn với commit và baseline hiện hành.

Nếu PR được merge bằng merge commit, squash hoặc rebase, lịch sử sau hợp nhất sẽ khác nhau. Điều này không nhất thiết làm thay đổi kết quả review đã thực hiện, nhưng cần hiểu chiến lược merge để truy vết các commit sau này và chọn đúng baseline cho lần phân tích kế tiếp.

## 9. Các tình huống có thể làm sai lệch mốc so sánh

### Checkout nông (shallow clone)

CI có thể chỉ checkout một phần lịch sử để tiết kiệm thời gian. Nếu commit tổ tiên chung không nằm trong phần history đã tải, `git merge-base` có thể không tìm thấy kết quả đúng hoặc không tìm thấy gì.

Khắc phục bằng cách fetch đủ lịch sử hoặc fetch nhánh đích và các commit cần thiết theo yêu cầu của nền tảng. Không nên âm thầm dùng commit gần nhất đang có làm baseline thay thế khi không xác định được merge base.

### Sai nhánh đích

Nếu pipeline luôn so sánh với `main` trong khi PR thực tế hướng tới `release/2.x`, phạm vi thay đổi sẽ sai. Cần lấy target branch từ metadata PR hoặc biến CI chính thức và xác thực tên nhánh.

### Force push hoặc rebase

Force push và rebase viết lại quan hệ commit của nhánh nguồn. Các SHA cũ có thể không còn thuộc lịch sử hiện tại. CI cần phân tích lại revision mới và tránh dùng kết quả gắn với SHA cũ.

### Thiếu hoặc sai metadata SCM

Nếu scanner không nhận diện được repository, revision, branch hoặc PR, nền tảng có thể gán kết quả vào nhánh mặc định hoặc không phân loại đúng new code. Cần kiểm tra log scanner, cấu hình SCM và metadata do CI truyền vào.

### Báo cáo không cùng revision

Một job test chạy ở commit `T`, nhưng scanner phân tích commit `U` sau khi mã đã thay đổi. Coverage hoặc test result lúc đó không còn đại diện cho mã được phân tích. Cần gắn artifact với commit SHA và chỉ tổng hợp dữ liệu cùng revision.

### Thay đổi baseline mà không ghi nhận

Đổi mốc ngày, nhánh tham chiếu hoặc lần phân tích trước có thể làm finding được phân loại lại. Nếu không ghi nhận, dashboard có thể thể hiện số lượng finding mới tăng hoặc giảm bất thường. Mọi thay đổi baseline cần có người chịu trách nhiệm và lý do rõ ràng.

## 10. Quy trình xác định mã mới trong CI

Một quy trình tham khảo cho PR:

```mermaid
flowchart TD
    A[Nhận metadata PR] --> B[Lấy source SHA và target branch]
    B --> C[Fetch đủ Git history]
    C --> D[Tính merge base hoặc baseline đã chọn]
    D --> E[So sánh baseline với source revision]
    E --> F[Xác định tệp và dòng mới/sửa/xóa]
    F --> G[Chạy build, test và scanner trên cùng revision]
    G --> H[Liên kết báo cáo với baseline và commit]
    H --> I[Tính finding/coverage/duplication/complexity trên mã mới]
    I --> J[Đánh giá quality gate]
    J --> K[Hiển thị kết quả cho PR]
```

Checklist dữ liệu đầu vào:

- Source branch và target branch được xác định từ metadata PR.
- Source commit SHA là revision thực tế được checkout và phân tích.
- Target branch được fetch đủ để xác định merge base.
- Git history đủ sâu để tìm tổ tiên chung theo chính sách.
- Scanner nhận đúng project key, SCM URL, branch/PR và revision.
- Test result, coverage report và báo cáo analyzer thuộc cùng revision.
- Baseline và định nghĩa new code được ghi nhận cùng kết quả.
- Nếu không xác định được baseline, pipeline báo lỗi hoặc trạng thái chưa đủ dữ liệu theo chính sách, không tự chọn một mốc thay thế.

## 11. Quản lý baseline trong dài hạn

Để theo dõi chất lượng mã mới ổn định, nhóm cần quy định ai được thay đổi baseline và cách thông báo khi thay đổi.

Một quy trình quản trị nên có:

1. **Chủ sở hữu:** chỉ định nhóm hoặc người chịu trách nhiệm về định nghĩa new code và mốc chất lượng.
2. **Quy tắc:** ghi rõ baseline theo merge base, tag, revision, ngày hay lần phân tích trước.
3. **Phiên bản:** lưu mốc, SHA, thời điểm hiệu lực và lý do thay đổi.
4. **Đồng bộ:** đảm bảo CI, scanner và nền tảng dùng cùng quy tắc.
5. **Đánh giá ảnh hưởng:** trước khi đổi baseline, xem số finding, coverage, duplication và trạng thái gate có thể thay đổi ra sao.
6. **Theo dõi:** kiểm tra định kỳ dự án có baseline thiếu, stale hoặc không còn phù hợp.

Không nên dùng baseline như cách xóa nợ kỹ thuật khỏi tầm nhìn. Báo cáo nên giữ khả năng xem cả finding mới và finding tồn đọng, đồng thời thể hiện rõ phần nào thuộc phạm vi PR và phần nào là vấn đề lịch sử.

## 12. Checklist review kết quả new code

- [ ] Đúng source branch, target branch và commit SHA của PR.
- [ ] Git history đủ để xác định merge base hoặc baseline được chọn.
- [ ] Phương pháp so sánh được ghi rõ và thống nhất giữa các công cụ.
- [ ] Tệp rename/move được nhận diện phù hợp.
- [ ] Finding mới được phân biệt với finding tồn tại từ trước.
- [ ] Coverage và test result thuộc đúng revision được phân tích.
- [ ] Duplication và complexity được đọc trong phạm vi mà công cụ thực sự đo.
- [ ] Kết quả cũ không được dùng thay cho revision mới sau force push, rebase hoặc cập nhật nhánh đích.
- [ ] Thay đổi baseline có lý do, chủ sở hữu và lịch sử truy vết.
- [ ] Khi không xác định được baseline, hệ thống báo rõ thiếu dữ liệu thay vì âm thầm đánh giá đạt.

## Kết luận

Git history cung cấp đồ thị commit và dữ liệu thay đổi; nhánh đích xác định PR sẽ được so sánh với phiên bản nào; merge base thường là điểm chung để xác định phần thay đổi trên nhánh nguồn; baseline quy định mốc dùng để phân loại mã mới và mã cũ. Khi source SHA, target branch, Git history, báo cáo kiểm thử và cấu hình phân tích được đồng bộ, nhóm có thể đánh giá finding mới, coverage, duplication và complexity trên đúng phạm vi. Việc quản lý baseline có phiên bản và có thể truy vết giúp quality gate phản ánh thay đổi thực tế, đồng thời hỗ trợ cải tiến dần mã cũ mà không che khuất nợ kỹ thuật đang tồn tại.
