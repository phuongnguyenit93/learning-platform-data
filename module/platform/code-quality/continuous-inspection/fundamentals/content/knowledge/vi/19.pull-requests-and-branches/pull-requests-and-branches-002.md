# Xác định nhánh nguồn, nhánh đích và commit đang được đánh giá

Kết quả Continuous Inspection chỉ có ý nghĩa khi biết chính xác mã nào đã được phân tích và được so sánh với phiên bản nào. Trong một pull request (PR), ba khái niệm thường bị nhầm lẫn là **nhánh nguồn (source branch)**, **nhánh đích (target branch)** và **commit đang được đánh giá**. Ngoài ra còn có **merge-base** và đôi khi là **merge commit thử nghiệm** do nền tảng CI tạo ra.

Nhánh nguồn chứa thay đổi mà tác giả đề xuất. Nhánh đích là nơi thay đổi dự kiến được hợp nhất. Commit SHA xác định snapshot mã cụ thể; tên nhánh chỉ là con trỏ có thể di chuyển. Merge-base là tổ tiên chung được dùng làm mốc để xác định phần chênh lệch giữa hai nhánh theo cách so sánh phổ biến của PR.

Nếu pipeline lấy nhầm commit, dùng target branch cũ hoặc chỉ lưu tên nhánh mà không lưu SHA, báo cáo có thể đánh giá sai phần mã mới, gắn Quality Gate vào sai phiên bản hoặc cho phép merge dựa trên kết quả đã lỗi thời.

## 1. Vai trò của source branch và target branch

Một pull request mô tả đề xuất đưa thay đổi từ một nhánh vào một nhánh khác. Hai nhánh có vai trò riêng:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Source branch | Nhánh chứa thay đổi được đề xuất | feature/order-search |
| Target branch | Nhánh nhận thay đổi sau khi merge | main |
| Source HEAD / head SHA | Commit mới nhất của source branch tại thời điểm được ghi nhận | a1b2c3d |
| Target HEAD / base SHA | Commit của target branch được dùng làm mốc tại thời điểm được ghi nhận | 9f8e7d6 |
| Merge-base | Commit tổ tiên chung được dùng để tính phần thay đổi giữa hai nhánh | 7c6b5a4 |
| Merge result / test merge commit | Snapshot hợp nhất tạm thời của source và target để kiểm tra tích hợp, nếu nền tảng tạo ra | m3r9g2 |

Tên gọi head/base thường xuất hiện trong API và giao diện quản lý PR. Một số nền tảng dùng từ source/target, một số dùng head/base. Hãy xác định ý nghĩa của trường theo hướng merge, vì không nên suy luận chỉ từ tên field.

~~~text
main:    A---B---C------------------- target branch
feature:     B---D---E--------------- source branch
source HEAD = E

Merge-base = B
PR diff thường thể hiện thay đổi từ B đến E.
Target HEAD hiện tại = C
Source HEAD hiện tại = E
~~~

Trong sơ đồ, source branch có các commit D và E; target branch tiếp tục tiến tới C. PR đề xuất đưa thay đổi của source vào target. Khi target tiến thêm commit mới, source HEAD có thể vẫn là E nhưng mốc so sánh và kết quả tích hợp có thể thay đổi.

## 2. Commit SHA quan trọng hơn tên nhánh

Tên nhánh như main hoặc feature/order-search là một tham chiếu có thể được cập nhật sau mỗi lần push, rebase, reset hoặc force-push. Commit SHA xác định một đối tượng commit cụ thể và không đổi khi con trỏ nhánh di chuyển.

Ví dụ:

- Lúc pipeline bắt đầu, feature/order-search trỏ tới commit A.
- Tác giả push commit B.
- Nhánh hiện trỏ tới B, nhưng pipeline cũ vẫn đang phân tích A.
- Nếu job cũ chỉ publish theo tên nhánh, kết quả của A có thể bị hiển thị như kết quả của B.

Vì vậy, mỗi kết quả phân tích cần ghi lại ít nhất:

- Repository/project ID.
- Pull request ID nếu là PR analysis.
- Source branch và source commit SHA.
- Target branch và target commit SHA.
- Merge-base SHA nếu công cụ sử dụng mốc này.
- Commit thực tế được checkout và phân tích.
- Pipeline run ID và thời điểm chạy.
- Scanner, Quality Profile, Quality Gate và New Code Definition có liên quan.

Đối với branch analysis, cũng cần lưu branch name và commit SHA tại thời điểm phân tích. Không được chỉ lưu branch name rồi giả định kết quả vẫn đại diện cho HEAD hiện tại.

## 3. Merge-base là gì và vì sao ảnh hưởng tới PR diff?

Merge-base là một commit tổ tiên chung tốt nhất của hai nhánh trong lịch sử Git. Nó thường được dùng làm điểm bắt đầu để xác định những thay đổi mà source branch đưa thêm so với target branch.

Ví dụ:

~~~text
                 D---E  feature (source)
                /
A---B---C------F        main (target)
     ^
     merge-base có thể là B
~~~

Nếu merge-base là B, PR diff sẽ tập trung vào các thay đổi phía source kể từ B. Khi target branch tiến thêm commit, merge-base có thể vẫn giữ nguyên hoặc thay đổi tùy lịch sử commit. Khi source branch được rebase, merge-base và source SHA cũng có thể thay đổi.

Trong Git, cú pháp ba chấm của git diff có ý nghĩa đặc biệt:

~~~bash
git diff target...source
~~~

Cách viết này tương đương với việc so sánh source với merge-base của target và source. Nó thường phù hợp để xem thay đổi mà source branch đưa vào PR.

Ngược lại:

~~~bash
git diff target source
~~~

so sánh trực tiếp hai tree tại hai commit được chỉ định. Kết quả có thể khác với PR diff vì không dùng merge-base làm điểm bắt đầu. Cần chọn đúng cách so sánh theo mục tiêu và quy ước của nền tảng quản lý PR.

Không phải mọi sản phẩm đều tính PR diff giống hệt lệnh Git trên. Nền tảng có thể có quy tắc riêng cho rename, file generated, merge commit hoặc cách cập nhật target. Khi kết quả scanner khác giao diện PR, hãy xác minh thuật toán diff và các commit tham chiếu mà công cụ đã dùng.

## 4. Phân biệt source HEAD, target HEAD, merge-base và merge result

Bốn mốc này trả lời những câu hỏi khác nhau:

| Mốc | Câu hỏi |
|---|---|
| Source HEAD | Phiên bản mới nhất của thay đổi do tác giả đề xuất là gì? |
| Target HEAD | Nhánh đích đang ở phiên bản nào? |
| Merge-base | Phần lịch sử chung nào được dùng làm mốc so sánh? |
| Merge result | Nếu hợp nhất source với target tại thời điểm này, snapshot tích hợp sẽ như thế nào? |

Không nên dùng các mốc này thay thế cho nhau.

### Phân tích source HEAD

PR head analysis phân tích trực tiếp commit của source branch. Nó trả lời: “Mã mà tác giả đang đề xuất có những finding nào và đáp ứng Quality Gate cho phần thay đổi ra sao?”

Đây là cách hữu ích để đưa phản hồi sớm cho tác giả. Tuy nhiên, source HEAD riêng lẻ không chứng minh rằng thay đổi sẽ tích hợp sạch với target branch mới nhất.

### Phân tích merge result

Một số nền tảng tạo merge commit hoặc ref tạm thời để biểu diễn kết quả hợp nhất thử nghiệm giữa source và target. CI có thể checkout snapshot này để chạy build và test tích hợp.

Nó trả lời: “Kết quả kết hợp source và target tại thời điểm này có build và test được không?”

Commit được checkout có thể là synthetic merge commit, không phải source HEAD. Vì vậy, báo cáo cần ghi rõ loại snapshot đã phân tích và liên kết nó với source SHA, target SHA cùng các parent commit tương ứng.

### Nên chọn loại phân tích nào?

| Mục tiêu | Snapshot phù hợp |
|---|---|
| Phản hồi finding thuộc thay đổi tác giả đề xuất | Source HEAD và PR diff |
| Kiểm tra khả năng tích hợp với target hiện tại | Merge result hoặc merge queue commit |
| Theo dõi chất lượng tổng thể của nhánh | Branch HEAD |
| Đánh giá chính xác bản phát hành | Commit/tag thực sự được build và release |

Một pipeline có thể chạy cả PR head analysis và merge-result build/test. Nếu làm vậy, cần trình bày rõ hai kết quả để reviewer không nhầm finding của source snapshot với lỗi chỉ xuất hiện khi tích hợp.

## 5. Xác định commit thực sự được CI checkout

Không nên chỉ tin vào tên branch trong biến môi trường. Hãy kiểm tra commit mà runner thực sự checkout.

Các lệnh Git cơ bản:

~~~bash
git rev-parse HEAD
git rev-parse origin/main
git rev-parse origin/feature/order-search
git merge-base origin/main origin/feature/order-search
~~~

Ý nghĩa:

- git rev-parse HEAD: commit đang được checkout trong workspace.
- git rev-parse origin/main: commit hiện có trong remote-tracking ref main sau lần fetch gần nhất.
- git rev-parse origin/feature/order-search: commit hiện có trong remote-tracking ref của source branch nếu ref đó tồn tại.
- git merge-base: tìm tổ tiên chung giữa hai ref.

Trước khi đọc remote-tracking ref, cần fetch đúng remote và đúng refs. Nếu không fetch, local ref có thể cũ so với trạng thái trên máy chủ.

Ví dụ:

~~~bash
git fetch origin --prune
git rev-parse HEAD
git rev-parse origin/main
git merge-base origin/main HEAD
git diff --stat origin/main...HEAD
~~~

Trong PR từ fork, source branch có thể thuộc remote khác với target branch. Không giả định cả hai ref đều nằm trên origin. Cần lấy đúng repository/ref từ payload của PR hoặc cấu hình CI, fetch source remote và target remote tương ứng.

### Đối chiếu SHA với metadata của pipeline

Sau khi chạy lệnh, so sánh:

- SHA mà sự kiện CI cung cấp.
- SHA mà bước checkout được yêu cầu.
- Kết quả git rev-parse HEAD.
- Source SHA và target SHA trong metadata PR.
- SHA được scanner ghi vào analysis report.

Nếu các giá trị không khớp, hãy dừng publish trạng thái hiện hành và điều tra vì sao runner đã checkout một snapshot khác. Không gắn kết quả vào commit chỉ dựa trên branch name.

## 6. Cách source branch thay đổi ảnh hưởng tới PR

Khi tác giả push commit mới, source branch trỏ tới SHA mới. PR diff và kết quả phân tích phải được cập nhật theo phiên bản mới đó.

Ví dụ:

1. PR mở với source SHA A.
2. CI phân tích A và Quality Gate đạt.
3. Tác giả sửa code và push SHA B.
4. CI chạy cho B.
5. Kết quả A vẫn có giá trị lịch sử, nhưng không còn là kết quả hiện hành cho source HEAD B.

Nếu pipeline A hoàn tất sau pipeline B, A không được ghi đè trạng thái hiện hành của PR. Kết quả A nên được lưu như lịch sử hoặc đánh dấu stale/superseded.

Source branch cũng có thể bị rebase hoặc force-push. Khi đó SHA có thể thay đổi dù nội dung thay đổi nhìn thấy trong PR có vẻ nhỏ. CI cần đánh giá đúng SHA mới và cập nhật liên kết tới commit đó.

## 7. Cách target branch thay đổi ảnh hưởng tới PR

Target branch cũng có thể tiến lên trong khi PR đang mở. Source SHA không đổi nhưng target SHA và merge-base có thể thay đổi.

Điều này có thể làm thay đổi:

- Phần diff được nền tảng hiển thị.
- Các xung đột merge.
- Snapshot merge result.
- Kết quả build/test tích hợp.
- Phạm vi mã mới được dùng trong PR analysis, tùy công cụ.
- Trạng thái check cần thiết để merge.

Ví dụ:

~~~text
Thời điểm T1:
main:    A---B---C
feature:     B---D---E
source SHA = E
target SHA = C

Thời điểm T2, target được cập nhật:
main:    A---B---C---F---G
feature:     B---D---E
source SHA = E (không đổi)
target SHA = G (đã đổi)
~~~

Dù source SHA vẫn là E, kết quả merge thử nghiệm từ C và E có thể khác kết quả merge thử nghiệm từ G và E. Pipeline cần xác minh target SHA tại thời điểm publish. Nếu target đã đổi, kết quả cũ có thể vẫn được giữ để truy vết nhưng không nhất thiết còn đủ điều kiện để merge.

Không phải thay đổi target nào cũng làm merge-base đổi. Tuy nhiên, target SHA đổi là tín hiệu cần đánh giá lại theo chính sách repository và cơ chế của nền tảng.

## 8. Phân biệt PR analysis và branch analysis

PR analysis và branch analysis thường phục vụ các mục đích khác nhau:

| Tiêu chí | PR analysis | Branch analysis |
|---|---|---|
| Đối tượng | Một đề xuất thay đổi | Một nhánh tại commit cụ thể |
| Mốc chính | Source SHA, target SHA và diff/merge-base | Branch HEAD và New Code Definition |
| Phạm vi finding | Finding gắn với phần thay đổi của PR theo công cụ | Finding và metrics của nhánh theo scope cấu hình |
| Mục tiêu | Hỗ trợ review và quyết định merge | Theo dõi chất lượng nhánh và thay đổi tích lũy |
| Thời điểm | Khi mở/cập nhật PR hoặc theo sự kiện CI | Khi push, merge hoặc chạy phân tích nhánh |
| Trạng thái | Check gắn với PR/commit cụ thể | Kết quả của branch tại một SHA |

Không nên mặc định PR diff và New Code Period của branch là cùng một phạm vi. PR diff thường dựa vào source/target và merge-base; New Code Period phụ thuộc baseline được cấu hình như previous version, specific analysis, number of days hoặc reference branch.

Một finding có thể được tính trong branch analysis sau merge dù PR đã được phân tích trước đó. Ngược lại, finding trong một PR có thể không còn xuất hiện sau khi tác giả sửa và push commit mới.

## 9. Gắn Quality Gate với đúng commit và PR

Quality Gate chỉ có giá trị cho snapshot và policy đã được đánh giá. Khi publish trạng thái, cần gắn nó với đúng:

- Repository và PR ID.
- Source SHA.
- Target SHA hoặc base SHA.
- Merge-base hoặc merge result SHA nếu có liên quan.
- Analysis ID.
- Quality Profile và Quality Gate version.
- New Code Definition hoặc baseline.

Một trạng thái Passed trên source SHA A không tự động có nghĩa source SHA B đã đạt. Tương tự, check Passed khi target SHA là C có thể cần chạy lại nếu target tiến lên G và chính sách yêu cầu kiểm tra tích hợp mới nhất.

Một số nền tảng gắn check trực tiếp với commit SHA; một số hiển thị trạng thái tổng hợp ở cấp PR. Dù giao diện ra sao, pipeline nên giữ định danh commit và target ref để giải thích check được tạo từ snapshot nào.

### Tránh cập nhật trạng thái từ run cũ

Trước khi publish kết quả PR:

1. Đọc source SHA hiện tại của PR.
2. Đọc target SHA hiện tại.
3. So sánh cả hai với SHA đã phân tích.
4. Nếu source hoặc target đã đổi, lưu kết quả như lịch sử và đánh dấu stale nếu phù hợp.
5. Chỉ publish trạng thái hiện hành khi hai ref vẫn khớp và thao tác cập nhật được thực hiện an toàn.

Kiểm tra và cập nhật nên dùng API gắn với commit hoặc thao tác nguyên tử/CAS nếu hệ thống tự quản lý trạng thái. Chỉ kiểm tra ở đầu job không đủ vì ref có thể thay đổi trong lúc scanner chạy.

## 10. Pull request từ fork

Trong dự án chấp nhận PR từ fork, source branch có thể nằm trong repository của người đóng góp, còn target branch nằm trong repository gốc.

Ví dụ:

| Thành phần | Repository | Branch |
|---|---|---|
| Source | contributor/order-service | feature/search |
| Target | company/order-service | main |

Điều này ảnh hưởng tới cách fetch refs và cách CI checkout. Pipeline cần xác định đúng source repository, source ref, target repository và target ref từ metadata của PR.

Không nên giả định source branch luôn có thể được fetch bằng remote origin. Cũng cần tuân thủ quyền truy cập và chính sách bảo mật của pipeline khi chạy mã từ fork, đặc biệt với secrets và bước có side effect. Phần phân tích mã nên được giới hạn quyền cần thiết và không trao credential triển khai cho job kiểm tra mã không đáng tin cậy.

## 11. Merge queue và merge commit thử nghiệm

Một số repository dùng merge queue hoặc cơ chế tương tự để kiểm tra nhiều PR trong bối cảnh tích hợp trước khi cập nhật nhánh đích. Nền tảng có thể tạo một commit tổng hợp đại diện cho kết quả dự kiến sau khi đưa PR vào hàng đợi.

Trong trường hợp này, cần lưu:

- Source SHA của PR.
- Target/base SHA được dùng khi tạo merge result.
- SHA của synthetic merge commit hoặc queue commit.
- Các parent commit nếu có.
- Run ID và kết quả test/analysis trên snapshot đó.

Merge queue commit không nên bị hiểu nhầm là commit gốc của source branch. Nó là snapshot tích hợp để kiểm tra khả năng merge. Khi hàng đợi thay đổi hoặc PR trước đó được merge, merge result có thể được tạo lại và SHA mới xuất hiện.

Nếu Quality Gate được đánh giá trên source head nhưng build/test chạy trên merge result, báo cáo phải thể hiện hai snapshot và liên kết của chúng. Nếu mọi thứ được gộp thành một trạng thái mà không lưu commit context, điều tra lỗi tích hợp sẽ khó khăn.

## 12. Ví dụ workflow xác định ref và SHA

Một luồng PR analysis có thể gồm:

1. Nhận sự kiện PR từ nền tảng.
2. Lấy repository, PR ID, source repository/ref, target repository/ref.
3. Lấy source SHA và target SHA được sự kiện ghi nhận.
4. Fetch đúng refs từ các remote.
5. Checkout chính xác source SHA hoặc merge result SHA theo mục tiêu pipeline.
6. Ghi lại SHA thực tế bằng git rev-parse HEAD.
7. Tính merge-base nếu công cụ cần xác định PR diff.
8. Chạy build, test và Continuous Inspection.
9. Lưu report kèm source SHA, target SHA, merge-base, analyzed SHA và cấu hình.
10. Trước khi publish check, xác minh source/target refs của PR vẫn khớp.
11. Nếu refs đã đổi, đánh dấu kết quả cũ là stale và để pipeline mới đánh giá snapshot mới.

Sơ đồ:

~~~mermaid
flowchart TD
    A["PR event"] --> B["Read source ref + source SHA"]
    B --> C["Read target ref + target SHA"]
    C --> D["Fetch exact refs"]
    D --> E["Choose analysis snapshot"]
    E --> F["Checkout and verify analyzed SHA"]
    F --> G["Compute merge-base / PR diff"]
    G --> H["Build, test and inspect"]
    H --> I["Store report with all SHAs"]
    I --> J{"Source and target still match?"}
    J -->|Yes| K["Publish check for exact PR snapshot"]
    J -->|No| L["Keep historical result; mark stale"]
~~~

Pipeline thực tế có thể tách build/test merge result và scanner PR head thành các job riêng. Điều quan trọng là mỗi job phải công bố rõ snapshot mà nó đã kiểm tra.

## 13. Các lỗi thường gặp khi xác định nhánh và commit

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng branch name thay cho commit SHA | Kết quả có thể bị gắn vào phiên bản mới hơn | Ghi source/target SHA và analyzed SHA |
| Nhầm source branch với target branch | So sánh ngược chiều hoặc checkout sai mã | Xác minh hướng merge của PR |
| Chỉ lưu source SHA, bỏ target SHA | Không biết diff và merge result dựa trên target nào | Ghi cả hai SHA |
| Không fetch trước khi dùng remote-tracking refs | Merge-base và diff dựa trên refs cũ | Fetch đúng remote và refs trước khi phân tích |
| Dùng diff hai chấm/diff trực tiếp thay cho merge-base diff | Danh sách thay đổi có thể khác PR UI | Xác minh quy tắc diff của nền tảng |
| Nhầm merge result SHA với source HEAD | Gán finding hoặc check sai snapshot | Ghi loại snapshot và parent SHAs |
| Bỏ qua PR từ fork | Fetch sai source ref hoặc không checkout được mã | Lấy source repository/ref từ PR metadata |
| Không phân tích lại khi target thay đổi | Check tích hợp có thể đã cũ | Xác minh target SHA và chạy lại theo policy |
| Run cũ publish sau run mới | Trạng thái PR bị ghi đè | Kiểm tra source/target SHA nguyên tử trước publish |
| Coi PR diff là New Code Period | Đọc sai phạm vi metrics và findings | Phân biệt PR diff với baseline nhánh |

## 14. Checklist xác định nhánh nguồn, nhánh đích và commit

- [ ] Đã xác định đúng repository và pull request ID.
- [ ] Source branch và target branch được hiểu theo đúng hướng merge.
- [ ] Đã ghi source HEAD SHA và target/base SHA tại thời điểm phân tích.
- [ ] Đã xác định merge-base nếu dùng để tính PR diff.
- [ ] Đã xác định CI đang checkout source HEAD hay synthetic merge result.
- [ ] SHA thực tế từ git rev-parse HEAD khớp với snapshot dự kiến.
- [ ] Remote và refs được fetch mới, kể cả khi source branch nằm trong fork.
- [ ] PR diff được tính theo đúng quy tắc của nền tảng.
- [ ] Báo cáo scanner ghi commit, target, merge-base và cấu hình liên quan.
- [ ] Quality Gate/check gắn với đúng commit hoặc PR snapshot.
- [ ] Trước khi publish, source và target refs vẫn khớp với phiên bản được phân tích.
- [ ] Khi source hoặc target đổi, kết quả cũ được giữ lịch sử nhưng không ghi đè trạng thái mới.
- [ ] PR analysis và branch analysis được đọc theo đúng phạm vi.

## Kết luận

Source branch là nơi chứa thay đổi được đề xuất; target branch là nơi nhận thay đổi; source SHA và target SHA xác định chính xác hai snapshot tại thời điểm phân tích. Merge-base thường làm mốc để xác định PR diff, còn merge result là snapshot tích hợp có thể được CI tạo riêng để kiểm tra build và test.

Để Continuous Inspection đưa ra kết quả đáng tin cậy, pipeline cần fetch đúng refs, checkout đúng commit, ghi nhận source/target/merge-base và phân biệt PR head với merge result. Trước khi công bố Quality Gate, phải xác minh các refs vẫn khớp với snapshot đã phân tích. Nhờ vậy, finding và trạng thái check luôn gắn với đúng phiên bản mã, kể cả khi source branch, target branch hoặc merge queue thay đổi trong lúc pipeline đang chạy.

