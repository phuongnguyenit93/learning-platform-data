# Đổi nhánh tham chiếu, đổi phiên bản và rủi ro dịch chuyển đường cơ sở

Trong kiểm tra chất lượng mã liên tục, công cụ thường phân biệt **mã mới** và **mã cũ** để nhóm có thể đặt yêu cầu nghiêm ngặt cho phần vừa thay đổi mà vẫn xử lý dần các vấn đề tồn tại từ trước. Việc phân loại này phụ thuộc vào một mốc so sánh, gọi là đường cơ sở (baseline). Mốc có thể được xác định bằng nhánh tham chiếu, phiên bản trước hoặc một thời điểm cụ thể, tùy công cụ.

Khi đổi nhánh tham chiếu hoặc cập nhật phiên bản dự án, baseline có thể dịch chuyển. Một commit không thay đổi vẫn có thể được đánh giá với tập mã mới khác, khiến số issue mới, coverage, duplication hoặc trạng thái quality gate thay đổi. Vì vậy, nhóm cần hiểu cách baseline được xác định, ghi nhận thời điểm thay đổi và kiểm tra tác động trước khi áp dụng.

Trong module **Continuous Inspection Fundamentals**, kiến thức này giúp theo dõi chất lượng mã mới một cách công bằng trong commit, pull request (PR), CI và các nhánh release. Mục tiêu là bảo đảm kết quả phân tích phản ánh đúng phần mã mà nhóm dự định đánh giá.

## 1. Mã mới, mã cũ và đường cơ sở

**Mã mới (new code)** là phần mã được xem là mới theo quy tắc so sánh đã cấu hình. Nó có thể bao gồm dòng được thêm hoặc sửa, phần mã xuất hiện sau một mốc phiên bản, hoặc phần mã khác biệt giữa nhánh hiện tại và nhánh tham chiếu.

**Mã cũ (legacy/existing code)** là phần mã nằm ngoài phạm vi mã mới theo cùng quy tắc. Mã cũ có thể vẫn chứa issue, coverage thấp hoặc duplication; việc phân loại là mã cũ không có nghĩa vấn đề đã được giải quyết hay được miễn mọi kiểm soát.

**Baseline** là mốc dùng để xác định ranh giới giữa hai phần mã. Công cụ có thể dùng một trong các cách phổ biến:

- So sánh với một nhánh tham chiếu, thường là nhánh đích hoặc nhánh chính.
- So sánh với phiên bản trước đã được ghi nhận trong lịch sử phân tích.
- So sánh với một ngày hoặc thời điểm cụ thể.
- Dùng một revision/analysis cụ thể làm mốc.

Tên tùy chọn và cách tính chính xác phụ thuộc sản phẩm. Không nên giả định mọi công cụ đều hỗ trợ tất cả cách trên hoặc dùng cùng một thuật toán để xác định dòng mã mới.

### 1.1. Vì sao cần phân biệt mã mới và mã cũ?

Repository lâu năm có thể tích lũy nhiều issue. Nếu mọi PR đều phải giải quyết toàn bộ issue lịch sử, nhóm có thể khó cải tiến từng bước và dễ trì hoãn thay đổi an toàn. Một chính sách thường dùng là:

- Không đưa thêm vấn đề mới vào mã đang thay đổi.
- Đặt mục tiêu coverage và duplication cho mã mới.
- Ưu tiên issue cũ theo rủi ro và kế hoạch kỹ thuật.
- Theo dõi chất lượng toàn bộ project để không bỏ quên nợ chất lượng.

Chính sách này chỉ hiệu quả khi baseline ổn định và được hiểu đúng. Nếu baseline thay đổi không có chủ đích, phần mã cũ có thể bị phân loại lại thành mã mới hoặc ngược lại.

## 2. Nhánh tham chiếu xác định mã mới như thế nào?

Nhánh tham chiếu (reference branch) là nhánh được dùng làm nền so sánh với nhánh đang phân tích. Với một PR, nhánh tham chiếu thường liên quan đến nhánh đích mà PR sẽ hợp nhất vào. Với phân tích branch dài hạn, nhóm có thể dùng nhánh chính hoặc nhánh phát hành phù hợp với vòng đời của nhánh đó.

Ví dụ, nhánh `feature/payment-timeout` được so sánh với `main`. Các thay đổi khác biệt giữa hai nhánh là cơ sở để công cụ xác định phần mã mới theo cơ chế của nó.

```mermaid
flowchart LR
    A[Nhánh main: baseline] --> C[So sánh mã]
    B[Nhánh feature/payment-timeout] --> C
    C --> D[Phần mã mới theo quy tắc công cụ]
    C --> E[Phần mã hiện hữu]
    D --> F[Đánh giá issue, coverage, duplication và gate]
```

Sơ đồ mô tả ý tưởng. Công cụ có thể dùng SCM diff, lịch sử commit, merge base hoặc metadata PR để xác định thay đổi. Cần xem tài liệu của sản phẩm để hiểu chính xác cách xử lý rename, merge commit, rebase và thay đổi đã có trên nhánh đích.

### 2.1. Chọn nhánh tham chiếu phù hợp

Chọn nhánh tham chiếu theo mục tiêu tích hợp:

| Mục tiêu | Nhánh tham chiếu thường phù hợp | Lý do |
|---|---|---|
| PR sẽ merge vào `main` | `main` hoặc nhánh đích của PR theo tích hợp công cụ | Đánh giá thay đổi so với nơi PR sẽ được tích hợp |
| PR của nhánh bảo trì | Nhánh bảo trì tương ứng | Tránh so sánh với dòng phát triển đã phân kỳ |
| Nhánh release | Nhánh phát triển hoặc nhánh nền được nhóm thống nhất | Theo dõi thay đổi của dòng release theo chính sách |
| Nhánh tính năng dài hạn | Nhánh đích cuối cùng hoặc baseline đã thống nhất | Giảm thay đổi phạm vi do chọn nhánh nền không phù hợp |

Không nên mặc định mọi nhánh đều so sánh với `main`. Một PR sửa lỗi trên `release/2.x` có thể cần được so sánh với nhánh release đó thay vì `main` nếu hai dòng mã đã khác nhau đáng kể.

### 2.2. Nhánh tham chiếu và nhánh đích của PR

Hai khái niệm thường trùng nhau nhưng không nên coi là luôn giống nhau. Nhánh đích của PR là nơi thay đổi dự kiến được hợp nhất. Reference branch là cấu hình dùng để xác định mã mới trong một hệ thống phân tích. Một số nền tảng tự lấy target branch từ metadata PR; một số hệ thống cần cấu hình riêng.

Hãy xác minh tích hợp đang dùng nhánh nào cho PR. Nếu PR đích tới `release/2.x` nhưng phân tích lại so sánh với `main`, baseline có thể bao gồm nhiều thay đổi không liên quan và làm kết quả mã mới sai mục đích.

### 2.3. Merge base và lịch sử Git

Khi so sánh hai nhánh, Git thường xác định điểm chung gần nhất (merge base) rồi xem các thay đổi từ đó. Nếu lịch sử không đầy đủ, merge base có thể không xác định đúng hoặc công cụ không đủ dữ liệu để nhận diện thay đổi.

CI có thể dùng shallow clone để tiết kiệm thời gian. Tuy nhiên, một số analyzer cần lịch sử sâu hơn, nhánh nền hoặc blame data. Khi kết quả mã mới bất thường, hãy kiểm tra:

- CI đã fetch nhánh tham chiếu chưa?
- Commit chung giữa hai nhánh có trong lịch sử checkout không?
- Độ sâu clone có đáp ứng yêu cầu công cụ không?
- Branch name và commit SHA được truyền đúng không?
- PR integration có gửi đúng source/target branch không?

Không nên luôn tắt shallow clone hoặc fetch toàn bộ lịch sử nếu chưa cần thiết; hãy làm theo yêu cầu của công cụ và kiểm tra bằng chứng trong log.

## 3. Đổi nhánh tham chiếu làm baseline dịch chuyển ra sao?

Khi thay đổi reference branch, tập mã được dùng làm nền so sánh thay đổi. Vì thế, cùng một source revision có thể tạo ra phân loại new code khác nhau.

Giả sử nhánh `feature/reporting` được phát triển từ `develop`, nhưng cấu hình phân tích ban đầu lại dùng `main` làm reference branch. Hai nhánh nền có thể chứa lịch sử và nội dung khác nhau. Nếu đổi reference branch từ `main` sang `develop`, một số thay đổi đã có trên `develop` sẽ không còn được xem là mới so với nhánh feature. Ngược lại, phần khác biệt tồn tại trên `main` nhưng không có trên `develop` có thể làm phạm vi mã mới thay đổi theo hướng khác.

### 3.1. Ví dụ thay đổi số issue mới

Giả sử cùng một commit của nhánh feature có 12 issue trong phần khác biệt so với `main`. Khi đổi baseline sang `develop`, chỉ còn 5 issue thuộc phần mã mới theo cách tính của công cụ.

| Cấu hình | Reference branch | Issue được tính là mới |
|---|---|---:|
| Trước thay đổi | `main` | 12 |
| Sau thay đổi | `develop` | 5 |

Source commit không đổi, nhưng số issue mới giảm từ 12 xuống 5 vì phạm vi so sánh đã thay đổi. Không thể kết luận 7 issue đã được sửa. Chúng có thể đã nằm trong nhánh baseline mới hoặc không còn thuộc phần khác biệt.

### 3.2. Rủi ro chọn nhánh tham chiếu quá xa

Nếu nhánh tham chiếu đã phân kỳ lâu, kết quả diff có thể chứa nhiều thay đổi không thuộc PR hiện tại. Điều này có thể:

- Làm số dòng mới lớn hơn thực tế.
- Đưa issue lịch sử vào tập issue mới.
- Làm coverage trên mã mới thay đổi đáng kể.
- Khiến duplication hoặc complexity của phần mã mới bị tính khác.
- Làm quality gate fail dù PR chỉ sửa một vùng nhỏ.

Ngược lại, nếu nhánh tham chiếu đã chứa các thay đổi của feature hoặc được cập nhật không đúng cách, một số thay đổi cần kiểm tra có thể không còn được coi là mới.

### 3.3. Rủi ro đổi baseline giữa lúc PR đang mở

Khi reference branch thay đổi trong lúc nhiều PR đang được review, kết quả gate của các PR có thể thay đổi dù commit trên nhánh nguồn không đổi. Reviewer cần biết đây là thay đổi do baseline hay do source.

Nếu nhóm cần đổi baseline, hãy thông báo thời điểm hiệu lực, chạy lại phân tích trên các PR bị ảnh hưởng và không so sánh trạng thái trước/sau như cùng một phép đo nếu chưa giải thích thay đổi cấu hình.

## 4. Dùng phiên bản dự án làm baseline

Một số công cụ cho phép xác định mã mới kể từ **phiên bản trước** (previous version). Trong cách này, metadata phiên bản dự án hoặc một mốc phân tích được dùng để xác định ranh giới giữa các chu kỳ phát hành.

Ví dụ, dự án đang ở phiên bản `2.4.0`. Sau khi phát hành và ghi nhận phiên bản này làm mốc, các thay đổi được đưa vào những lần phân tích tiếp theo có thể được xem là mã mới cho đến khi phiên bản kế tiếp được ghi nhận.

```mermaid
flowchart LR
    A[Phiên bản 2.4.0 được ghi nhận] --> B[Phân tích các thay đổi sau mốc]
    B --> C[Theo dõi mã mới trong chu kỳ 2.4.x]
    C --> D[Phát hành và ghi nhận 2.5.0]
    D --> E[Đường cơ sở mới]
    E --> F[Theo dõi mã mới sau 2.5.0]
```

Đây là mô hình khái niệm. Một số công cụ dùng project version, một số dùng sự kiện phân tích hoặc cấu hình new code definition. Việc tăng version trong file build chưa chắc tự động cập nhật baseline nếu pipeline không truyền metadata phiên bản cho analyzer.

### 4.1. Thời điểm cập nhật phiên bản rất quan trọng

Nếu cập nhật version quá sớm, công cụ có thể coi các thay đổi chưa phát hành là mã mới sau mốc mới. Nếu cập nhật quá muộn, các thay đổi thuộc chu kỳ phát triển mới có thể tiếp tục bị tính chung với phiên bản trước.

Nhóm cần thống nhất:

- Phiên bản nào được xem là mốc phát hành chính thức?
- Mốc được ghi nhận khi tạo release candidate, khi phát hành hay sau khi deploy?
- Ai cập nhật project version trong cấu hình phân tích?
- Có cần chạy một lần phân tích xác nhận sau khi phát hành không?
- Các nhánh release song song có dùng chung mốc hay mốc riêng?

Điều quan trọng là dùng cùng quy ước trong build, release và analysis. Không nên cập nhật metadata version chỉ để làm mới baseline trước khi đã thống nhất ý nghĩa của phiên bản đó.

### 4.2. Đổi phiên bản có thể làm thay đổi phạm vi mã mới

Khi previous version được cập nhật, công cụ có thể bắt đầu một chu kỳ mã mới. Điều đó không có nghĩa issue cũ đã biến mất. Chỉ là cách xác định tập mã cần áp dụng điều kiện new code đã thay đổi.

Ví dụ:

| Thời điểm | Project version được ghi nhận | Phạm vi được xem là mã mới |
|---|---|---|
| Trước release | `2.4.0` | Thay đổi kể từ mốc `2.4.0` |
| Sau release | `2.5.0` | Thay đổi kể từ mốc `2.5.0` |

Issue chưa sửa trong mã cũ vẫn cần được theo dõi ở báo cáo tổng thể hoặc backlog. Không nên diễn giải việc issue không còn xuất hiện trong new code là đã fixed.

### 4.3. Phiên bản ứng dụng khác phiên bản scanner

Không nhầm project/application version với scanner hoặc analyzer version:

- **Project/application version:** biểu thị phiên bản sản phẩm hoặc mốc phát hành, có thể được dùng làm baseline new code.
- **Scanner/analyzer version:** biểu thị phiên bản công cụ phân tích. Nâng cấp công cụ có thể thay đổi rule behavior, parser, fingerprint hoặc cách đo.

Nếu cùng lúc đổi project version và nâng scanner, rất khó xác định yếu tố nào làm kết quả thay đổi. Nên ghi nhận riêng và nếu có thể, thay đổi theo từng bước để dễ giải thích.

## 5. So sánh baseline theo nhánh và theo phiên bản

Hai cách xác định baseline phù hợp với các nhu cầu khác nhau.

| Tiêu chí | Reference branch | Previous version |
|---|---|---|
| Mốc so sánh | Một nhánh Git được chỉ định | Phiên bản/mốc phát hành đã ghi nhận |
| Phù hợp với | PR và các nhánh phát triển liên tục | Chu kỳ release hoặc theo dõi giữa các phiên bản |
| Khi mốc thay đổi | Khi đổi nhánh nền hoặc nhánh nền cập nhật | Khi ghi nhận phiên bản mới |
| Rủi ro thường gặp | Chọn nhầm nhánh, phân kỳ, thiếu lịch sử Git | Cập nhật version sai thời điểm hoặc không đồng bộ metadata |
| Bằng chứng cần lưu | Tên nhánh, commit, merge base, PR target | Version marker, thời điểm phát hành, analysis metadata |

Không có lựa chọn tốt nhất cho mọi project. Một nhóm có thể dùng reference branch cho phân tích PR và previous version cho báo cáo release, nếu công cụ hỗ trợ và cách dùng được tài liệu hóa. Cần tránh để nhiều định nghĩa new code cùng hoạt động mà nhóm không biết điều kiện nào đang quyết định gate.

## 6. Những cách baseline có thể dịch chuyển ngoài dự kiến

Baseline drift là tình trạng mốc so sánh thay đổi hoặc không còn phản ánh đúng mục tiêu mà nhóm muốn đo. Nó có thể đến từ thay đổi cấu hình có chủ đích hoặc sai lệch trong pipeline.

### 6.1. Reference branch bị đổi hoặc trỏ nhầm

Tên nhánh có thể thay đổi khi tổ chức chuyển từ `master` sang `main`, đổi nhánh mặc định hoặc tạo nhánh release mới. Nếu cấu hình analyzer vẫn trỏ tới tên cũ hoặc một nhánh không phù hợp, kết quả new code có thể không chính xác.

Kiểm tra branch mapping sau các thay đổi repository. Không chỉ xác minh nhánh tồn tại; cần xác minh nhánh đó đúng là mốc mà PR hoặc dòng phát triển cần so sánh.

### 6.2. Nhánh tham chiếu cập nhật mạnh

Khi nhánh chính nhận nhiều commit, baseline di chuyển theo lịch sử mới. PR mở lâu ngày có thể có kết quả khác sau khi cập nhật target branch hoặc rebase. Đây có thể là thay đổi hợp lệ, nhưng cần xác định phần mã mới đang được tính theo merge base mới nào.

### 6.3. Rebase, merge và cherry-pick

Rebase tạo commit mới và có thể thay đổi lịch sử hiển thị. Merge đưa thay đổi từ nhánh khác vào nhánh hiện tại. Cherry-pick tạo commit mới chứa thay đổi tương tự nhưng có thể có mã định danh khác. Tùy công cụ, những thao tác này có thể ảnh hưởng merge base, blame và cách xác định mã mới.

Sau các thao tác này, hãy xác minh lại commit SHA, target branch, lịch sử Git và new code measures. Không mặc định kết quả cũ vẫn đại diện cho revision mới.

### 6.4. Shallow clone hoặc thiếu ref

CI chỉ checkout một phần lịch sử hoặc không fetch reference branch. Scanner có thể thiếu dữ liệu để so sánh. Dấu hiệu thường gặp là không tìm được merge base, không xác định được branch hoặc báo cáo mã mới bằng không/bất thường.

Hãy kiểm tra log checkout, `git branch -a`, `git log` và cấu hình fetch depth trong môi trường CI. Chỉ tăng độ sâu hoặc fetch thêm ref theo yêu cầu của analyzer.

### 6.5. Project version bị cập nhật không đồng bộ

Build file có thể đã tăng version nhưng pipeline phân tích vẫn gửi version cũ; hoặc scanner nhận version mới trong khi release chưa thực sự hoàn tất. Khi project có nhiều module, các module có thể cập nhật version ở thời điểm khác nhau.

Nên xác định một nguồn có thẩm quyền cho project version và truyền giá trị đó vào bước phân tích/release. Lưu lại version được gửi trong metadata của từng lần chạy.

### 6.6. Baseline bị reset khi đổi cấu hình

Một số công cụ cho phép thay đổi định nghĩa new code hoặc chọn analysis làm mốc. Nếu reset mà không ghi nhận, toàn bộ mã có thể bị phân loại lại. Trước khi thay đổi, cần xem liệu thao tác có tạo baseline mới, ảnh hưởng lịch sử hoặc thay đổi gate ngay lập tức không.

## 7. Tác động đến issue, coverage và quality gate

Khi baseline dịch chuyển, các chỉ số được tính riêng cho mã mới có thể thay đổi dù source không đổi.

| Chỉ số | Tác động có thể xảy ra khi baseline đổi |
|---|---|
| New issues | Issue cũ có thể được phân loại thành new hoặc existing tùy phạm vi mới |
| Coverage on new code | Tập dòng mã trong mẫu số thay đổi, làm tỷ lệ coverage thay đổi |
| Duplication on new code | Các khối mã được tính vào phần mới thay đổi |
| Complexity on new code | Phần hàm/dòng được đánh giá có thể khác theo cách công cụ tính |
| New code size | Số dòng hoặc số phần tử mã mới có thể tăng/giảm |
| Quality gate | Điều kiện trên mã mới có thể pass/fail khác dù commit không đổi |

Ví dụ, coverage mã mới tăng từ 72% lên 88% sau khi đổi reference branch. Không nên kết luận test vừa được cải thiện nếu không có thay đổi test hoặc source tương ứng. Có thể mẫu số mới đã loại khỏi phạm vi một phần mã chưa được cover.

Tương tự, số issue mới giảm sau khi cập nhật project version không chứng minh issue đã được sửa. Có thể các issue đó chuyển sang nhóm mã cũ sau khi baseline được đặt lại.

## 8. Cách thay đổi reference branch an toàn

Trước khi đổi reference branch, nhóm nên thực hiện theo trình tự:

1. **Nêu lý do:** ví dụ PR chuyển sang nhánh đích mới hoặc repository đổi nhánh chính.
2. **Xác nhận nhánh mới:** kiểm tra nhánh tồn tại, đúng repository và đúng mục tiêu so sánh.
3. **Ghi trạng thái trước thay đổi:** tên nhánh cũ, commit nền, số issue mới, new code size, coverage và gate status.
4. **Kiểm tra lịch sử Git:** xác nhận merge base và dữ liệu cần thiết có trong CI checkout.
5. **Thử nghiệm:** chạy phân tích trên một branch/PR đại diện và xem diff của new code.
6. **Đánh giá thay đổi số liệu:** phân loại phần thay đổi do baseline, phần do source và phần do cấu hình khác.
7. **Phê duyệt và thông báo:** ghi người chịu trách nhiệm, thời điểm hiệu lực và các PR bị ảnh hưởng.
8. **Cập nhật pipeline:** bảo đảm CI truyền đúng target/reference branch và chờ kết quả mới.
9. **Theo dõi sau thay đổi:** so sánh kết quả của các lần chạy tiếp theo theo cùng baseline.

Nếu kết quả sai, khôi phục reference branch trước và chạy lại phân tích trên revision đã biết. Không chỉnh issue status thủ công chỉ để làm cho số liệu khớp với báo cáo cũ.

## 9. Cách cập nhật project version an toàn

Với baseline dựa trên previous version, hãy gắn việc cập nhật phiên bản vào quy trình release.

### 9.1. Trước khi phát hành

- Xác định version hiện tại và version sắp phát hành.
- Kiểm tra project key và metadata version được gửi vào scanner.
- Xác nhận release branch và các module có version riêng.
- Ghi lại measures và trạng thái gate trước khi đánh dấu mốc mới.
- Xác định thời điểm version mới có hiệu lực theo chính sách release.

### 9.2. Khi phát hành

Chỉ cập nhật baseline khi sự kiện phát hành đạt điều kiện mà nhóm đã thống nhất. Ví dụ, nếu mốc previous version đại diện cho phiên bản chính thức đã phát hành, không nên đặt mốc mới khi release còn đang chờ phê duyệt hoặc chưa được phát hành.

Nếu release có nhiều bước như build candidate, ký artifact, deploy staging và deploy production, cần chọn một sự kiện làm mốc chính thức. Không để mỗi pipeline cập nhật version theo một thời điểm khác nhau.

### 9.3. Sau khi phát hành

Chạy phân tích xác nhận để bảo đảm công cụ đã nhận version mới và baseline mới được áp dụng như dự kiến. Lưu version, commit, thời điểm, branch và task ID. Kiểm tra issue cũ vẫn có thể xem trong báo cáo tổng thể hoặc backlog.

## 10. Quản lý nhiều nhánh và nhiều phiên bản song song

Các sản phẩm có nhánh bảo trì và release dài hạn cần quy định baseline riêng theo dòng phát triển.

Ví dụ:

```text
main ------------------- Mốc phát triển hiện tại
  \--- feature/search -- PR hướng tới main

release/2.x ------------- Dòng bảo trì phiên bản 2.x
  \--- hotfix/2.4.3 ----- PR hướng tới release/2.x

release/3.x ------------- Dòng release 3.x
  \--- fix/3.0.1 -------- PR hướng tới release/3.x
```

PR `hotfix/2.4.3` thường cần được đánh giá so với `release/2.x`, không phải tự động so với `main`. Sau khi sửa lỗi trên release branch, nhóm có thể cherry-pick hoặc merge fix sang `main`/`release/3.x`. Mỗi lần tích hợp cần được phân tích trên revision và baseline tương ứng.

Với dự án có nhiều project/module, cần xác định project version là đồng nhất hay độc lập. Nếu các module phát hành riêng, một version chung có thể không phản ánh đúng chu kỳ thay đổi của từng module.

## 11. Ví dụ điều tra baseline drift

Giả sử một PR không có commit mới trong vài giờ, nhưng dashboard thay đổi từ 4 issue mới và coverage 82% thành 11 issue mới và coverage 74%.

Quy trình điều tra:

1. So sánh commit SHA của hai lần phân tích để xác nhận source không đổi.
2. Kiểm tra reference branch và target branch có thay đổi không.
3. Xem merge base trước/sau và các commit mới trên nhánh tham chiếu.
4. Kiểm tra CI có fetch đủ lịch sử và branch ref không.
5. Đối chiếu danh sách file/dòng được phân loại là new code.
6. Kiểm tra project version, new code definition và các thay đổi cấu hình khác.
7. Xác định issue mới tăng do phần mã khác biệt mở rộng hay do rule/profile thay đổi.
8. Ghi kết luận: source change, baseline shift hay configuration change.

Chỉ sau khi xác định nguyên nhân mới quyết định cập nhật baseline, sửa cấu hình checkout hay xử lý issue trong mã.

## 12. Metadata cần lưu để kết quả có thể giải thích

Mỗi lần phân tích nên lưu đủ thông tin để tái hiện cách xác định mã mới:

| Metadata | Mục đích |
|---|---|
| Project key/module | Xác định phạm vi phân tích |
| Commit SHA | Nhận diện chính xác source revision |
| Source branch và target branch | Biết nhánh đang phân tích và nhánh PR đích |
| Reference branch | Xác định nhánh nền được cấu hình |
| Merge base hoặc revision nền nếu có | Truy vết điểm so sánh thực tế |
| Project/application version | Biết mốc phiên bản được gửi vào phân tích |
| New code definition | Biết công cụ dùng reference branch, previous version hay mốc khác |
| Scanner/analyzer version | Phân biệt thay đổi do công cụ |
| Quality profile/rule revision | Giải thích thay đổi tập phát hiện |
| Checkout depth và SCM metadata | Xác nhận lịch sử đủ cho phân tích |
| Analysis task ID và thời điểm | Liên kết kết quả với lần chạy cụ thể |

Nếu công cụ không lưu tất cả metadata, pipeline có thể ghi lại trong log hoặc artifact nội bộ theo chính sách của tổ chức. Không đưa token hoặc secret vào metadata.

## 13. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Số issue mới tăng/giảm dù source không đổi | Reference branch hoặc baseline thay đổi | So sánh branch, merge base và new code definition |
| Coverage mã mới thay đổi mạnh | Tập dòng mới thay đổi hoặc report khác revision | Kiểm tra new code size, commit và coverage report |
| Không xác định được mã mới | Thiếu nhánh nền, lịch sử Git hoặc version metadata | Kiểm tra fetch, branch mapping và log scanner |
| PR dùng sai baseline | Reference branch không khớp target branch | Đối chiếu PR metadata và cấu hình project |
| Issue cũ biến mất khỏi new code | Baseline được reset hoặc version mới được ghi nhận | Kiểm tra issue trong báo cáo tổng thể và version marker |
| Nhánh release có quá nhiều mã mới | So sánh nhầm với nhánh phát triển đã phân kỳ | Chọn nhánh tham chiếu tương ứng với release line |
| Kết quả đổi sau rebase | Merge base và commit history thay đổi | So sánh revision, merge base và diff trước/sau |
| CI và local phân loại khác nhau | Checkout depth, branch refs hoặc metadata khác | So sánh môi trường và lệnh checkout |
| Nhiều module có baseline khác nhau | Version/module mapping không đồng bộ | Kiểm tra quy ước version và project assignment |

## 14. Checklist trước khi đổi nhánh tham chiếu hoặc phiên bản

- [ ] Đã xác định cách công cụ định nghĩa new code hiện tại.
- [ ] Đã ghi lại reference branch, version marker hoặc revision nền hiện tại.
- [ ] Đã xác nhận nhánh mới phù hợp với target branch và vòng đời release.
- [ ] Đã kiểm tra merge base, fetch depth và lịch sử Git trong CI.
- [ ] Đã xác định thời điểm version mới có hiệu lực trong quy trình release.
- [ ] Project version được truyền nhất quán giữa build, release và scanner.
- [ ] Không nhầm project version với scanner/analyzer version.
- [ ] Đã lưu số issue, new code size, coverage, duplication và gate status trước thay đổi.
- [ ] Đã thử nghiệm trên PR/branch đại diện nếu tác động lớn.
- [ ] Đã đánh giá tác động đến PR đang mở và nhánh release song song.
- [ ] Có người sở hữu, lý do, thời điểm và change record cho thay đổi baseline.
- [ ] Đã chạy lại phân tích và xác nhận kết quả gắn với đúng commit/baseline.
- [ ] Issue cũ vẫn được theo dõi trong báo cáo tổng thể hoặc backlog.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| New code | Mã được phân loại là mới theo định nghĩa baseline |
| Legacy/existing code | Mã nằm ngoài phạm vi new code theo cùng định nghĩa |
| Baseline | Mốc so sánh để xác định mã mới |
| Reference branch | Nhánh Git dùng làm nền so sánh |
| Target branch | Nhánh đích mà PR dự kiến hợp nhất vào |
| Merge base | Commit chung gần nhất dùng để so sánh hai nhánh trong Git |
| Previous version | Phiên bản trước được dùng làm mốc new code |
| Version marker | Metadata phiên bản được gửi hoặc ghi nhận trong phân tích |
| Baseline drift | Mốc so sánh dịch chuyển làm thay đổi phạm vi đo |
| Shallow clone | Bản checkout Git chỉ chứa một phần lịch sử |
| Analysis revision | Commit/revision cụ thể được phân tích |
| New code definition | Cấu hình quy định cách xác định phần mã mới |

Đổi nhánh tham chiếu hoặc cập nhật phiên bản có thể làm dịch chuyển baseline và thay đổi cách phân loại mã mới, ngay cả khi source không đổi. Để kết quả có thể giải thích, nhóm cần chọn mốc phù hợp với luồng PR hoặc release, đồng bộ metadata trong CI, giữ đủ lịch sử Git theo yêu cầu công cụ và ghi lại mọi thay đổi. Khi baseline được quản lý rõ ràng, coverage, issue, duplication, complexity và quality gate mới phản ánh đúng phần mã mà nhóm đang muốn kiểm soát.
