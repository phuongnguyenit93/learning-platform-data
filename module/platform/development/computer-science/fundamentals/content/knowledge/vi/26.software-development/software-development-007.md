# Quản lý phiên bản, lịch sử thay đổi và truy nguyên nguyên nhân

Một nền tảng học tập đang hoạt động ổn định. Sau khi nhóm phát triển triển khai một bản cập nhật, học viên bắt đầu gặp lỗi: hoàn thành bài L10 nhưng tiến độ vẫn hiện “chưa học”. Có người cho rằng lỗi nằm ở API, người khác nghi ngờ cache, một người nhớ rằng tuần trước đã thay đổi cấu trúc bảng progress. Nếu không biết **thay đổi nào đã xảy ra, khi nào, do ai thực hiện, trong bối cảnh nào và phiên bản nào thực sự chạy**, nhóm rất dễ sửa theo phỏng đoán.

**Quản lý phiên bản (version control)** giúp ghi nhận những trạng thái và sự thay đổi của mã nguồn, cấu hình và tài liệu; **lịch sử thay đổi (change history)** cho phép so sánh, review và tái dựng; **truy nguyên nguyên nhân (root-cause investigation)** kết hợp chứng cứ lịch sử với log, test, dữ liệu, môi trường và dòng thời gian để tìm cơ chế thực sự tạo ra sự cố.

Bài **“Quản lý phiên bản, lịch sử thay đổi và truy nguyên nguyên nhân”**, thuộc chương **Phát triển phần mềm** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, xây dựng năng lực từ các khái niệm khoa học máy tính như **trạng thái, bất biến, đồ thị có hướng, hàm băm, thuật toán tìm kiếm, độ phức tạp và tính tái lập**, rồi kết nối đến quy trình lập trình nhóm, CI/CD, vận hành hệ điều hành, mạng, cơ sở dữ liệu và các lỗi thực tế.

**Mục tiêu học tập:** Sau bài này, người học có thể:
- Phân biệt trạng thái hiện tại, phiên bản, bản vá, commit, branch, tag, release, deployment và sự kiện vận hành.
- Giải thích mô hình dữ liệu Git ở mức nhập môn: working tree, index/staging area, commit, tree, blob, hash, parent và commit DAG.
- Sử dụng những lệnh Git căn bản để tạo phiên bản, xem lịch sử, so sánh thay đổi, cộng tác và phục hồi an toàn.
- Hiểu merge, rebase, cherry-pick, conflict, reset, restore, revert và reflog theo **tác dụng thực**, tránh các thao tác có thể làm mất dữ liệu.
- Truy nguyên thời điểm xuất hiện lỗi bằng diff, blame, log search, bisect, test hồi quy và bằng chứng triển khai.
- Không nhầm **commit gần nhất** với **nguyên nhân gốc**, hay coi một hash Git là bằng chứng tuyệt đối cho nguồn gốc và tính an toàn.
- Thiết kế chuỗi truy vết từ yêu cầu → issue → commit → review → build → artifact → deployment → quan sát/incident → bản sửa.
- Áp dụng quy trình điều tra sự cố có giả thuyết, đối chứng, khả năng tái hiện và ghi nhận bằng chứng.

**Phạm vi:** Git là ví dụ cụ thể vì phổ biến và có mô hình dễ nghiên cứu; những nguyên lý về truy nguyên bằng chứng cũng áp dụng cho các hệ quản lý phiên bản khác. Lệnh shell trong bài chỉ minh họa. Trước khi thao tác trên repository thật, cần kiểm tra trạng thái, tên nhánh, quyền và quy trình của dự án.

## 1. Vì sao phải quản lý phiên bản?

### 1.1. Một chương trình không có một trạng thái duy nhất theo thời gian

Một chương trình thay đổi qua nhiều bước:
- Lần đầu chỉ đọc một file dữ liệu.
- Sau đó thêm tìm kiếm, cache và phân quyền.
- Một lần tối ưu làm giảm độ trễ.
- Một lần sửa lỗi thay đổi hành vi ở trường hợp biên.
- Một bản cập nhật thư viện làm môi trường thực thi thay đổi.

Nếu chỉ giữ thư mục hiện tại, ta biết “bây giờ có gì” nhưng khó trả lời **“phiên bản trước hoạt động ra sao?”**, **“thay đổi nào vừa làm khác hành vi?”** và **“có thể quay về trạng thái đã biết tốt không?”**.

### 1.2. Sao chép thư mục không thay thế version control

Cách làm thủ công:

~~~text
learning-platform/
learning-platform-final/
learning-platform-final-2/
learning-platform-final-really/
learning-platform-fix-nov/
~~~

gây nhiều vấn đề:
- Không biết bản nào là nguồn chính.
- Khó nhận ra chính xác 3 dòng nào đã thay đổi.
- Không có lịch sử rõ về người thực hiện và lý do.
- Khó hợp nhất công việc của hai người.
- Dễ bỏ sót file hoặc sao chép nhầm bí mật.
- Không tái dựng được bản đã triển khai từ một định danh đáng tin.

Hệ quản lý phiên bản biến quá trình thành **một tập thay đổi và lịch sử được tổ chức rõ** thay vì những bản sao tên tùy ý.

### 1.3. Những câu hỏi cần trả lời bằng lịch sử

| Câu hỏi | Chứng cứ phù hợp |
| --- | --- |
| Tệp này khác tuần trước ở đâu? | Diff giữa hai commit hoặc tag |
| Ai đưa đoạn logic kiểm tra quyền vào? | Commit history và review |
| Vì sao dùng cache TTL 60 giây? | Commit message, ADR, issue/PR |
| Khi nào bug bắt đầu xuất hiện? | Reproducible test + git bisect |
| Build production chứa những gì? | Commit ID, dependency lock, artifact digest |
| Có thể hủy một thay đổi vừa merge không? | Revert và kiểm tra tác động |
| Tại sao người dùng thấy dữ liệu cũ? | Deployment timeline, cache/replica logs, config |
| Ai đã phê duyệt thay đổi nhạy cảm? | Review/approval audit theo chính sách |
| Hai phiên bản có cùng source nhưng khác kết quả? | Build environment, dependencies và runtime config |

**Một công cụ không thể trả lời tất cả câu hỏi.** Git ghi lịch sử nội dung trong repository; hệ thống build, môi trường chạy, log, database và issue tracker cung cấp những lớp bằng chứng khác.

### 1.4. Version control hỗ trợ giao tiếp

Một commit nhỏ có mục đích rõ không chỉ là điểm khôi phục. Nó là lời giải thích:
- Vấn đề nào được sửa?
- Điều gì thay đổi?
- Vì sao chọn thiết kế này?
- Test nào xác nhận được?
- Có rủi ro tương thích nào?

Khi làm việc nhóm, những thông tin này giúp người khác **đọc lịch sử như một chuỗi quyết định kỹ thuật**, không chỉ như danh sách tác giả và timestamp.

### 1.5. Quản lý phiên bản không tự chứng minh code đúng

Một commit được lưu đầy đủ vẫn có thể:
- Chứa bug.
- Thiếu test.
- Cấp quyền sai.
- Làm lộ secret.
- Phụ thuộc một package không được khóa phiên bản.
- Không chạy đúng trên production.

Version control hỗ trợ **truy xuất và kiểm toán sự thay đổi**; tính đúng cần validation, review, testing, thiết kế và quan sát vận hành.

## 2. Phiên bản, thay đổi, lịch sử và nguyên nhân: bốn khái niệm khác nhau

### 2.1. Trạng thái (state)

Tại một thời điểm, dự án có một tập tệp và nội dung. Có thể mô hình hóa:

\[
S_t = \{(p_1,c_1),(p_2,c_2),\ldots,(p_n,c_n)\},
\]

trong đó p là đường dẫn file, c là nội dung và t là nhãn thời điểm logic. Đây là mô hình đơn giản của **snapshot nguồn**, chưa bao gồm metadata file, quyền, symlink, dependency từ bên ngoài hoặc trạng thái database.

### 2.2. Thay đổi (change)

Một thay đổi có thể được nhìn như phép biến đổi:

\[
\Delta_t : S_t \rightarrow S_{t+1}.
\]

Ví dụ:
- Sửa điều kiện if.
- Thêm hàm validate.
- Xóa một file cấu hình.
- Đổi tên lớp/biến.
- Cập nhật dependency version.
- Thêm migration schema.

**Diff** mô tả khác biệt giữa hai trạng thái. Nhưng một diff không tự cho biết **ý định** hoặc liệu kết quả là đúng.

### 2.3. Phiên bản (version)

Một phiên bản là một **điểm tham chiếu có thể xác định** tới một trạng thái hoặc bộ artifact. Trong Git, commit ID xác định một commit object và snapshot cây tệp được tham chiếu theo mô hình Git.

Một tên phát hành như v2.4.1 có thể là tag trỏ đến commit, nhưng release còn có thể bao gồm:
- Binary/container artifact.
- Dependency lock và build options.
- Migration plan.
- Cấu hình triển khai.
- Release notes và tài liệu hỗ trợ.

**Tên version của sản phẩm không đồng nghĩa commit ID**, và một commit không tự đồng nghĩa “đã được đưa vào production”.

### 2.4. Lịch sử (history)

Lịch sử không chỉ là một chuỗi diff theo thời gian. Trong các công cụ phân tán như Git, nó là **đồ thị quan hệ cha–con giữa các commit**, có thể chứa nhiều nhánh song song và các commit hợp nhất.

Lịch sử lưu được:
- Những trạng thái đã ghi nhận.
- Quan hệ phát triển.
- Tác giả/người tạo commit theo metadata.
- Thông điệp mô tả thay đổi.
- Dấu thời gian của commit.
- Nội dung được commit.

Lịch sử **không bắt buộc lưu mọi lần nhấn phím, mọi bản chạy thử hoặc mọi file chưa commit**.

### 2.5. Nguyên nhân (cause)

Khi tìm root cause của một bug, ta hỏi:

> Cơ chế nào tạo ra hành vi sai, dưới những điều kiện nào, và vì sao hệ thống không phát hiện/ngăn được?

Đó là câu hỏi **nhân quả**, khác câu hỏi “commit nào thay đổi dòng code này?”. Một commit có thể là **tác nhân kích hoạt (trigger)**, trong khi nguyên nhân nền sâu hơn là:
- Giả định hợp đồng API không đúng.
- Thiếu test trường hợp dữ liệu rỗng.
- Một cache không có invalidation.
- Migration được deploy lệch thứ tự.
- Config production khác staging.
- Một race giữa các tiến trình.

**Truy nguyên nguyên nhân cần bằng chứng và kiểm chứng giả thuyết, không chỉ một tên người hoặc một commit.**

### 2.6. Ba loại thời gian

Cần phân biệt:

1. **Author time:** Thời điểm tác giả tạo/thực hiện thay đổi theo metadata của Git.
2. **Commit time:** Thời điểm một commit object được tạo theo metadata.
3. **Deploy/incident time:** Thời điểm artifact bắt đầu chạy hoặc lỗi được người dùng quan sát trong hệ thật.

Các đồng hồ có thể lệch; rebase/cherry-pick tạo commit mới; deploy có thể diễn ra nhiều giờ/ngày sau commit. Không xác định lỗi bắt đầu bằng cách lấy “commit có timestamp gần lúc báo lỗi” mà chưa biết **phiên bản thực sự được chạy**.

## 3. Git là hệ quản lý phiên bản phân tán

### 3.1. Centralized và distributed theo cách khái quát

Trong một hệ **centralized VCS**, server có thể giữ lịch sử trung tâm và client làm việc chủ yếu với server. Trong một **distributed VCS** như Git, mỗi clone thông thường có một repository cục bộ chứa những objects/refs cần thiết cho lịch sử đã fetch, nên có thể xem commit/diff/branch khi không có mạng.

Điều này **không đảm bảo clone luôn đầy đủ mọi lịch sử**: shallow clone, partial clone hoặc giới hạn fetch có thể làm thiếu object/history cần thiết.

### 3.2. Ba vùng trạng thái thường gặp

~~~text
             File làm việc trên disk
                 WORKING TREE
                      |
                      | git add
                      v
                 INDEX / STAGING
                      |
                      | git commit
                      v
           LOCAL REPOSITORY (commits)
                      |
                      | git push
                      v
             REMOTE REPOSITORY
~~~

Ý nghĩa:
- **Working tree:** File hiện đang sửa trong thư mục làm việc.
- **Index/staging area:** Snapshot dự kiến đưa vào commit tiếp theo, cùng metadata được index theo dõi.
- **Local repository:** Những object và ref cục bộ mô tả lịch sử đã commit.
- **Remote:** Một repository khác để chia sẻ thay đổi, không tự là “nguồn chân lý tuyệt đối” của mọi quy trình.

### 3.3. Staging là lựa chọn nội dung của commit

Bạn sửa hai file: một sửa bug, một là thay đổi thử nghiệm chưa xong. Có thể stage chỉ phần sửa bug và commit độc lập.

~~~text
Working tree:
  src/progress.py      (sửa bug)
  src/recommend.py     (thử nghiệm chưa hoàn tất)

Stage:
  src/progress.py      (đưa vào commit)
  src/recommend.py     (chưa stage)

Commit mới:
  chỉ chứa snapshot tương ứng stage
~~~

**git commit không tự lấy mọi byte trong working tree.** Nó dựa trên snapshot ở index, trừ những chế độ/lệnh cụ thể yêu cầu hành vi khác.

### 3.4. Git lưu snapshot, không chỉ một danh sách patch

Ở mức khái niệm, mỗi commit chỉ tới **một cây trạng thái tệp (tree)**. Khi nội dung file không đổi giữa hai commit, Git có thể tái sử dụng object; nội bộ lưu trữ/pack có thể tối ưu bằng delta compression.

Nói “Git là một tập snapshot” mô tả **mô hình logic**. Không nên suy rằng mỗi commit tạo một bản sao nguyên vẹn tất cả file trên disk hoặc rằng object storage không dùng delta.

### 3.5. Local và remote có thể khác nhau

Bạn có thể commit năm lần local mà chưa push. Người khác chưa thấy các commit ấy ở remote. Ngược lại, remote có thể có commit mới mà local chưa fetch.

Các từ cần phân biệt:
- Commit: Ghi snapshot/history ở repository local.
- Push: Gửi object/cập nhật ref tới remote theo quyền và chính sách.
- Fetch: Lấy những object/ref được chọn từ remote.
- Pull: Thường kết hợp fetch với merge hoặc rebase tùy cấu hình/lệnh.
- Deploy: Đưa artifact vào môi trường chạy; **không phải** một lệnh Git mặc định.

### 3.6. Khi nào Git không đủ?

Git rất phù hợp cho source code, cấu hình dạng text, tài liệu và những file cần review. Nhưng một chương trình còn có:
- Database thay đổi trong khi chạy.
- File upload người dùng.
- Secret được quản lý tách khỏi source.
- Artifact build rất lớn.
- Log và telemetry.
- Trạng thái container/cluster.
- Object storage và dịch vụ ngoài.

Những loại dữ liệu này thường cần **version/schema/migration/backup/observability riêng**. Commit không chụp toàn bộ trạng thái runtime của hệ thống.

## 4. Mô hình object, hash và đồ thị commit của Git

### 4.1. Git objects ở mức nhập môn

Những object cốt lõi:
- **Blob:** Nội dung tệp theo mô hình lưu trữ, không mang tên đường dẫn của file.
- **Tree:** Tập entry ánh xạ tên/path và mode tới blob hoặc tree con.
- **Commit:** Trỏ tới tree, parent commit(s), metadata tác giả/người commit và thông điệp.
- **Tag object (annotated):** Có thể chứa metadata tag, người tag, thông điệp và tham chiếu tới object đích.

Ví dụ tưởng tượng:

~~~text
Commit C3
  tree -> T3
  parent -> C2
  message -> "Fix duplicate progress update"

Tree T3
  src/      -> Tree TS
  tests/    -> Tree TT
  README.md -> Blob BR

Tree TS
  progress.py -> Blob BP3
~~~

Nhờ cùng một blob có thể được nhiều tree tham chiếu, mô hình không cần coi mỗi commit là một thư mục copy vật lý độc lập.

### 4.2. Content-addressed storage

Git object có **object ID dựa trên hàm băm** của biểu diễn object theo quy tắc Git. Nếu nội dung object thay đổi, ID thông thường sẽ khác.

Trực giác:

\[
id = H(\operatorname{type}\ \|\ \operatorname{size}\ \|\ \operatorname{content}),
\]

đây là mô hình tóm tắt ý tưởng, không phải đặc tả encoding đầy đủ cho mọi phiên bản/định dạng hash của Git.

Git truyền thống dùng SHA-1, Git hiện đại có hỗ trợ repository sử dụng SHA-256 theo cấu hình/khả năng tương thích. Không giả định hash luôn 40 ký tự trong mọi repository, hoặc rằng một hash là chữ ký số chứng minh ai đã viết nội dung.

### 4.3. Vì sao sửa một byte có thể đổi nhiều ID?

Nếu nội dung progress.py đổi:
1. Blob chứa nội dung đó đổi ID.
2. Tree tham chiếu blob mới sẽ đổi ID.
3. Commit tham chiếu tree mới sẽ có ID mới.
4. Commit con trỏ tới parent commit khác cũng thường đổi ID nếu cấu trúc lịch sử được viết lại.

Đây là một kiểu **Merkle DAG**: object cha cam kết nội dung tham chiếu của các object bên dưới qua hash. Có ích cho phát hiện thay đổi và xác minh object, nhưng phải đặt trong giả định về thuật toán hash và nguồn dữ liệu đáng tin.

### 4.4. Commit DAG

Một lịch sử đơn giản:

~~~text
C0 --- C1 --- C2 --- C3
                    ^
                    |
                  main
~~~

Một nhánh song song:

~~~text
         F1 --- F2        feature
        /
C0 --- C1 --- C2          main
~~~

Khi merge tạo commit M có hai parent:

~~~text
         F1 --- F2 ------+
        /                 \
C0 --- C1 --- C2 -------- M
                          ^
                          |
                         main
~~~

Vì mỗi commit có thể có một hoặc nhiều parent, lịch sử là **đồ thị có hướng không chu trình (DAG)** theo quan hệ parent của Git, không nhất thiết là một danh sách tuyến tính duy nhất.

### 4.5. Branch là gì?

Trong Git, một branch thông thường là **ref có thể di chuyển** tới commit hiện tại của nhánh, chứ không phải một thư mục sao chép riêng.

~~~text
refs/heads/main    -> C3
refs/heads/feature -> F2
~~~

Khi commit tiếp trên feature, ref feature được cập nhật tới commit mới. Các object cũ vẫn có thể tồn tại trong repository dù không còn branch nào chỉ trực tiếp tới chúng.

### 4.6. HEAD là gì?

HEAD chỉ trạng thái checkout hiện tại, thông thường **tham chiếu tượng trưng tới một branch**, hoặc trực tiếp tới một commit khi ở detached HEAD.

Ví dụ:
- HEAD → refs/heads/main → C3.
- Detached HEAD → C2.

Detached HEAD không tự là lỗi; hữu ích khi xem hoặc thử phiên bản cũ. Nhưng nếu tạo commit trong detached HEAD rồi chuyển đi, cần tạo branch/tag nếu muốn giữ tham chiếu thuận tiện. Reflog và cơ chế lưu object có giới hạn, không bảo đảm giữ mãi những commit không còn tham chiếu.

### 4.7. Tag là mốc ổn định hơn branch theo quy trình

Tag thường dùng để đánh dấu release, chẳng hạn v2.4.1. Khác branch là ref thường được di chuyển khi commit, tag **được kỳ vọng ít khi thay đổi**, nhưng chính sách bảo vệ và tính bất biến thực tế phụ thuộc remote.

Có:
- Lightweight tag: ref tới object.
- Annotated tag: có tag object với metadata.

Không dùng tên tag một mình như bằng chứng tuyệt đối nếu remote cho phép force update hoặc tag chưa được xác thực.

### 4.8. Git history không phải lịch sử đầy đủ mọi hành động

Git có thể ghi ai là author và committer theo metadata, nhưng:
- Metadata có thể được cấu hình/sửa theo những cơ chế Git.
- Commit có thể được tạo lại bằng rebase hoặc amend.
- Người tạo commit có thể khác người viết phần nội dung.
- Một commit có thể được import từ repository khác.
- Thay đổi chưa commit có thể không xuất hiện trong lịch sử.
- Deploy/cấu hình ngoài repository không nằm trong commit.

**Để điều tra trách nhiệm và nguyên nhân cần kết hợp review, audit và artifact provenance**, không coi author field là chứng cứ pháp lý tự xác thực.

## 5. Quy trình Git hằng ngày: quan sát trước, ghi có chủ đích

### 5.1. Khởi tạo hoặc lấy repository

Ví dụ lệnh:

~~~bash
git init
git clone https://example.invalid/team/learning-platform.git
~~~

Đây là hai tình huống khác nhau: init tạo repository cục bộ trong thư mục đã chọn; clone lấy repository từ một địa chỉ từ xa và checkout theo cấu hình. Đường dẫn example.invalid chỉ là ví dụ và không dùng để clone thực.

Trước khi chạy lệnh làm thay đổi repository thật, hãy biết **đang ở working directory nào** và project có chính sách branch/review gì.

### 5.2. Kiểm tra trạng thái trước khi làm

~~~bash
git status
git branch --show-current
git log -1 --oneline
~~~

Ba câu hỏi:
1. File nào đã sửa, staged hay untracked?
2. Đang ở branch nào?
3. Commit HEAD hiện tại là gì?

Làm quen với **quan sát trước khi thay đổi** sẽ giảm nguy cơ commit nhầm, mất dữ liệu chưa lưu hoặc sửa nhầm branch.

### 5.3. So sánh thay đổi chưa stage và đã stage

~~~bash
git diff
git diff --staged
~~~

Mặc định:
- git diff so working tree với index đối với nội dung được theo dõi.
- git diff --staged so index với HEAD trong trường hợp thường gặp.

Tệp untracked có thể **không hiện trong git diff** cho tới khi được add vào index; cần xem git status. Mô hình này giải thích vì sao “tôi đã sửa file nhưng commit không thấy thay đổi” có thể do chưa stage đúng.

### 5.4. Stage có chọn lọc

~~~bash
git add src/progress.py
git add -p
git diff --staged
~~~

git add -p cho phép xét từng hunk và chọn phần đưa vào index. Tác dụng:
- Chia một buổi làm việc thành nhiều commit có mục đích riêng.
- Tránh commit log/debug tạm.
- Giúp người review hiểu từng logic change.

Nhưng một hunk nhỏ vẫn có thể phụ thuộc hunk khác. Trước khi commit cần kiểm tra staged snapshot có **build/test được và có ngữ nghĩa tự nhất quán**.

### 5.5. Tạo commit

~~~bash
git commit -m "fix(progress): avoid double-counting lesson completion"
~~~

Commit message nên mô tả **ý định và tác dụng**, không chỉ “update file”. Sau commit, kiểm tra:

~~~bash
git status
git log -1 --stat
git show --stat HEAD
~~~

Không tự kết luận working tree sạch nghĩa là project build thành công. Git quản lý nội dung và lịch sử; kiểm thử cần chạy theo quy trình dự án.

### 5.6. Xem trước khi đưa file vào index

Một số file thường không nên commit:
- Secret và token.
- File local chứa thông tin đăng nhập.
- Build artifacts lớn sinh tự động, trừ khi dự án có chính sách.
- Temporary caches.
- File editor/system không liên quan.
- Dữ liệu cá nhân hoặc bản dump production.

**.gitignore** giúp Git không tự theo dõi một số tệp *chưa được track*, nhưng không gỡ tệp đã commit trước đó và không vô hiệu hóa dữ liệu nhạy cảm đã nằm trong lịch sử.

### 5.7. Status không thay thế diff

Một trạng thái:

~~~text
modified: src/progress.py
~~~

chỉ cho biết nội dung đã khác một baseline, không nói **nội dung đã đổi gì** hoặc có liên quan tới chức năng đang sửa không. Cần xem diff; nếu thay đổi ảnh hưởng DB/API, nên kiểm tra cả test/contract.

### 5.8. Một commit tốt phải có ý nghĩa

Ví dụ một commit “sửa bug tính tiến độ” nên chứa:
- Thay đổi logic cần thiết.
- Regression test cụ thể.
- Metadata/tài liệu liên quan nếu cần.

Nếu cùng commit chứa việc đổi giao diện đăng nhập, cập nhật formatter toàn repo và xóa file không liên quan, tìm nguyên nhân về sau khó hơn.

**Atomic commit** ở đây nói về đơn vị thay đổi có mục đích mạch lạc, không đồng nghĩa một transaction phân tán và không nhất thiết chỉ sửa đúng một dòng.

## 6. Đọc lịch sử: log, show, diff và phạm vi so sánh

### 6.1. Lịch sử gọn và đồ thị

~~~bash
git log --oneline --decorate -n 15
git log --graph --oneline --decorate --all
~~~

- --oneline giúp xem tên ngắn và subject.
- --decorate hiển thị refs/tag liên quan.
- --graph biểu diễn quan hệ parent bằng ký tự.
- --all đi qua refs được chọn bởi option; không đồng nghĩa hiện mọi object từng tồn tại.

Khi lịch sử có nhiều nhánh/merge, **đồ thị giúp tránh suy ra một thứ tự tuyến tính sai** chỉ từ danh sách commit.

### 6.2. Xem nội dung commit

~~~bash
git show HEAD
git show --stat HEAD
git show --format=fuller HEAD
~~~

Có thể xem patch, danh sách file và metadata. --format=fuller phân biệt author date và commit date. Metadata ấy là thông tin repository, **không tự chứng minh thời điểm code bắt đầu chạy trên production**.

### 6.3. So sánh hai trạng thái

~~~bash
git diff C1 C2
git diff C1..C2
git diff main feature
~~~

Trong nhiều cách dùng diff cơ bản, hai tên commit là hai endpoint so sánh nội dung. Nên học quy tắc **định danh hai đầu** rõ ràng trước khi dùng cú pháp range phức tạp.

Một câu hỏi khác là so branch feature với **merge base** của feature và main:

~~~bash
git diff main...feature
~~~

Ba dấu chấm trong cú pháp diff thường dùng merge base làm một đầu và feature làm đầu còn lại, **khác với** cách three-dot range của git log. Không dùng hai dạng như nhau một cách máy móc trên mọi lệnh.

### 6.4. Xem thay đổi của một file

~~~bash
git log --oneline -- src/progress.py
git log -p -- src/progress.py
git diff C1 C2 -- src/progress.py
~~~

Phần sau -- là **pathspec**, giúp tách path khỏi tên revision/options trong những lệnh có hỗ trợ. Nếu file đã đổi tên, có thể cần tùy chọn phát hiện rename và điều tra thêm vì Git không lưu “rename event” như một loại object nguyên thủy duy nhất.

### 6.5. Log range và thứ tự parent

~~~bash
git log C1..C2
~~~

Ý nghĩa thường là các commit **reachable từ C2 nhưng không reachable từ C1**, khác với “các thay đổi theo từng dòng giữa hai snapshot”. Một graph có merge có thể khiến phạm vi commit và diff nội dung có câu trả lời khác nhau.

Khi điều tra, nên tách:
- **Which commits are in the range?**
- **What content differs between the endpoints?**
- **What ran in the deployed artifact?**

### 6.6. Tên commit rút gọn và mơ hồ

Một short hash thuận tiện cho log nhưng có thể mơ hồ nếu repository lớn hoặc hash prefix trùng. Khi cần provenance/release, lưu **full commit object ID**, repository identity và artifact digest. Không cắt ngắn tùy ý thành vài ký tự rồi dùng như khóa duy nhất trong hệ lưu trữ ngoài.

### 6.7. Một lịch sử tốt hỗ trợ review và incident response

Ví dụ log:

~~~text
a12b... fix(progress): count unique lesson completions
b34c... test(progress): cover retry of completion request
c56d... refactor(api): extract completion repository
d78e... feat(progress): add summary cache
~~~

Các ID trên chỉ là minh họa. Nhìn tên commit có thể tạo giả thuyết, nhưng để xác định bug cần **xem patch, test, config và phiên bản triển khai**. Log subject không phải kết luận root cause.

## 7. Branch, merge và lịch sử cộng tác

### 7.1. Branch giúp phát triển song song

Giả sử nhóm bảo trì tiến độ trong khi nhóm khác xây bộ gợi ý khóa học:

~~~text
A --- B --- C                main
       \
        D --- E              feature/recommendations
~~~

Mỗi branch là một ref tới commit và có thể phát triển độc lập. Cách làm này giúp:
- Tách công việc chưa hoàn tất khỏi nhánh phát hành.
- Cho phép review trước khi hợp nhất.
- Hỗ trợ nhiều thử nghiệm trên cùng baseline.
- Tạo mốc để test một thay đổi riêng.

Branch **không tự cách ly quyền truy cập file hoặc database**; các developer vẫn cần môi trường phù hợp và quy trình review/CI.

### 7.2. Tạo và chuyển branch

~~~bash
git switch -c feature/progress-summary
git branch --show-current
~~~

git switch -c tạo branch mới từ commit hiện tại và chuyển tới nó. Nếu repository dùng Git phiên bản cũ, có thể thấy các biến thể git checkout, nhưng người mới nên hiểu rõ **hành vi chuyển nhánh** trước khi chạy.

Nếu working tree có thay đổi chưa commit, Git có thể từ chối switch để tránh overwrite hoặc giữ thay đổi tùy nội dung. **Không xóa bừa thay đổi để chuyển branch nhanh hơn**.

### 7.3. Fast-forward merge

Nếu main chưa có commit mới kể từ điểm tách:

~~~text
A --- B                  main
       \
        C --- D          feature
~~~

Khi merge feature vào main, Git có thể chuyển ref main tới D mà không cần merge commit mới:

~~~text
A --- B --- C --- D      main, feature
~~~

Đây là **fast-forward**. Lịch sử commit vẫn còn C, D nhưng không có commit đặc biệt thể hiện thời điểm hợp nhất. Dự án có thể chọn merge commit bắt buộc để ghi dấu review/branch context.

### 7.4. Three-way merge

Khi cả hai branch đều có thay đổi:

~~~text
        C --- D          main
       /
A --- B
       \
        E --- F          feature
~~~

Git có thể tìm **merge base** B, tính thay đổi từ B tới D và từ B tới F, rồi hợp nhất trong một tree kết quả M:

~~~text
        C --- D ----+
       /             \
A --- B              M       main
       \             /
        E --- F ----+
~~~

M là merge commit có hai parent; trong những trường hợp octopus merge có thể nhiều parent. Git không chỉ lấy “file mới hơn theo timestamp”, mà áp dụng thuật toán merge nội dung và metadata theo các quy tắc.

### 7.5. Merge không đảm bảo không có lỗi

Hai branch sửa những dòng không trùng và Git merge tự động thành công. Nhưng:
- Một branch đổi tên API.
- Branch kia vẫn gọi tên API cũ.
- Hai thay đổi không chồng dòng nên không gây textual conflict.
- Project có thể build/test thất bại.

**Không có conflict khi merge không chứng minh chương trình đúng về ngữ nghĩa.** Cần chạy test, static analysis và review kết quả tích hợp.

### 7.6. Merge commit và chứng cứ lịch sử

Merge commit cho biết hai dòng phát triển đã hội tụ vào một điểm. Nó có thể liên kết với PR, review và CI, nhưng Git object tự nó không chứa toàn bộ approval/audit của nền tảng hosting.

Nếu cần truy nguyên:
- Từ merge commit về PR/issue.
- Từ PR về diff đã review.
- Từ merge commit tới CI results.
- Từ commit tới artifact và deploy.

**Quan hệ này phải được lưu/đồng bộ bằng công cụ và quy trình**, không tự phát sinh đầy đủ chỉ vì đã tạo merge commit.

### 7.7. Chiến lược lịch sử không có đáp án duy nhất

Một số nhóm ưu tiên:
- Merge commits: giữ topology và bối cảnh nhánh.
- Squash merge: một PR trở thành một commit mới trên main.
- Rebase/fast-forward: lịch sử tuyến tính gọn.

Đánh đổi:
- Squash có thể giảm nhiễu nhưng mất cấu trúc commit chi tiết trên main.
- Merge giữ topology nhưng graph phức tạp hơn.
- Rebase làm lịch sử dễ đọc nhưng tạo commit ID mới.
- Các chiến lược đều cần **liên kết PR/issue và review** để giữ tính truy vết.

Chọn quy ước theo quy mô nhóm, nhu cầu audit và công cụ CI, không phải vì một biểu đồ đẹp hơn tuyệt đối.

## 8. Conflict: giải quyết khác biệt văn bản và khác biệt ngữ nghĩa

### 8.1. Textual conflict xảy ra khi nào?

Hai branch sửa cùng một vùng theo cách Git không thể tự hợp nhất chắc chắn, chẳng hạn:

~~~text
Base:
  cache_ttl = 60

Branch A:
  cache_ttl = 30

Branch B:
  cache_ttl = 120
~~~

Git không biết policy sản phẩm cần TTL là 30 hay 120 giây. Đây là **quyết định nghiệp vụ**, không phải vấn đề thuật toán có thể tự chọn đúng mọi lần.

### 8.2. Conflict markers

Một file có thể xuất hiện phần đánh dấu:

~~~text
<<<<<<< HEAD
cache_ttl = 30
=======
cache_ttl = 120
>>>>>>> feature/cache-policy
~~~

Đây là ký hiệu minh họa dạng thường gặp. Khi giải quyết, phải thay bằng **giá trị cuối có chủ đích** và xóa conflict markers. Không nên luôn chọn “ours” hay “theirs” mà chưa hiểu cả hai thay đổi.

### 8.3. Quy trình giải conflict có kiểm soát

1. Đọc hai ý định thay đổi và base chung.
2. Xem các test/issue liên quan.
3. Quyết định hành vi cần có sau khi hợp nhất.
4. Sửa file thành trạng thái đúng; có thể cần kết hợp cả hai logic.
5. Chạy format/lint/test thích hợp.
6. Kiểm tra diff và không còn marker.
7. Stage các file đã giải quyết.
8. Hoàn tất merge theo hướng dẫn Git và quy trình nhóm.

Git có thể báo conflict đã được resolve vì marker không còn; **đó chưa là chứng minh business logic đúng**.

### 8.4. Semantic conflict nguy hiểm hơn conflict văn bản

Ví dụ:
- Nhánh A đổi completedLessons từ số đếm sang tập lesson IDs.
- Nhánh B thêm hiển thị tỷ lệ completedLessons / totalLessons.
- Git tự merge vì sửa hai file khác nhau.
- Runtime có thể dùng sai type.

Cần **integration tests, contracts và review kiến trúc** để phát hiện. Đây là minh chứng tại sao version control hỗ trợ nhưng không thay thế kỹ nghệ phần mềm.

### 8.5. Conflict trong tệp máy sinh

Hai branch cùng cập nhật lockfile hoặc generated code. Đôi khi công cụ chuyên dụng cần **regenerate** sau khi chọn phiên bản dependency đúng, thay vì chỉnh tay từng dòng không hiểu ngữ nghĩa.

Một chiến lược:
- Hợp nhất file khai báo nguồn.
- Chạy generator/package manager theo lockfile policy.
- Kiểm tra diff mới.
- Kiểm thử build/compatibility.

Không tự xóa lockfile chỉ để hết conflict nếu dự án cần reproducibility.

### 8.6. Không dùng git checkout -- hoặc reset --hard để “giải conflict nhanh” khi chưa hiểu

Những lệnh có khả năng loại bỏ thay đổi chưa commit. Với repository có nhiều người cùng làm, cần tránh thao tác phá hủy nếu chưa có bản dự phòng và chưa rõ trạng thái.

Có thể dùng chức năng abort của thao tác merge/rebase khi muốn quay về trạng thái trước khi bắt đầu, nhưng phải hiểu ảnh hưởng lên working tree/index và các thay đổi đã tồn tại trước đó.

### 8.7. Binary file và conflict

Với ảnh, video, spreadsheet hoặc file nhị phân, Git thường không thể thực hiện line-based merge có ý nghĩa như với code text. Những file ấy có thể cần:
- File locking có quy trình.
- Chọn một version rồi chỉnh lại thủ công.
- Lưu source design ở định dạng hỗ trợ merge.
- Git LFS hoặc asset storage theo nhu cầu.

Không có nghĩa Git không thể lưu file nhị phân; chỉ là **khả năng review/merge và kích thước lưu trữ khác với source code**.

## 9. Rebase, cherry-pick, amend và lịch sử viết lại

### 9.1. Rebase làm gì?

Một nhánh feature xuất phát từ B nhưng main đã tiến đến D:

~~~text
A --- B --- C --- D       main
       \
        E --- F           feature
~~~

Rebase có thể tạo các commit **E' và F' mới** dựa trên D:

~~~text
A --- B --- C --- D       main
                   \
                    E' --- F'    feature
~~~

Nội dung thay đổi có thể tương đương về mục đích, nhưng commit object/parents thay đổi nên **hash của các commit mới khác bản gốc**.

### 9.2. Rebase khác merge

| Thuộc tính | Merge | Rebase |
| --- | --- | --- |
| Cách xử lý topology | Có thể thêm merge commit với nhiều parent | Replay commit lên base mới |
| Commit IDs cũ | Thường giữ các commit nguồn | Những commit được replay có ID mới |
| Lịch sử kết quả | Thể hiện nhánh song song | Có thể tuyến tính hơn |
| Conflict | Giải một quá trình merge | Có thể giải từng commit replay |
| Rủi ro với shared history | Thường không rewrite commit đã chia sẻ | Rewrite có thể gây diverge và force push |
| Use case | Tích hợp lịch sử đã review | Cập nhật nhánh cá nhân chưa chia sẻ, làm sạch trước PR |

Không dùng rebase như một cách “chữa” bug mà không biết patch/review. Rebase có thể giữ hoặc tạo khác biệt ngữ nghĩa do giải conflict từng bước.

### 9.3. Quy tắc an toàn với shared branch

**Tránh rebase rồi force-push nhánh nhiều người đang dựa vào** nếu không có thỏa thuận và cơ chế bảo vệ. Người khác có thể giữ commit IDs cũ, dẫn tới duplicate history hoặc mất refs nếu đồng bộ sai.

Nếu phải rewrite nhánh đã chia sẻ, cần:
- Thống nhất với nhóm.
- Ghi mốc backup/tag khi phù hợp.
- Kiểm tra ref remote đã thay đổi chưa.
- Dùng cơ chế an toàn hơn force push vô điều kiện, chẳng hạn --force-with-lease theo workflow.
- Tôn trọng branch protection và review.

### 9.4. Force-with-lease không phải bảo hiểm tuyệt đối

git push --force-with-lease cố kiểm tra ref remote so với kỳ vọng cục bộ trước khi thay. Nhưng hiệu quả phụ thuộc đúng ref/kỳ vọng và tương tác với background fetch/automation. Nó **giảm nguy cơ vô tình overwrite** hơn --force mù quáng, nhưng không thay yêu cầu hiểu lịch sử và phối hợp nhóm.

Không dùng nó để vượt branch protection hoặc tự ý rewrite lịch sử đã duyệt.

### 9.5. Cherry-pick

**Cherry-pick** chọn một commit cụ thể và áp dụng patch của nó vào lịch sử branch hiện tại, tạo commit mới theo điều kiện.

~~~bash
git cherry-pick <commit-id>
~~~

Use case: một fix đã nằm trên main cần áp dụng sang release branch. Nhưng:
- Nếu fix phụ thuộc commit khác, cherry-pick đơn lẻ có thể thiếu logic.
- Có thể gặp conflict và đổi ngữ nghĩa.
- Commit ID mới khác commit gốc.
- Hệ có thể gặp double-apply nếu không theo dõi release branches.

Cần ghi quan hệ nguồn fix, test release branch và kiểm tra pipeline.

### 9.6. Amend

~~~bash
git commit --amend
~~~

Amend tạo **commit mới thay commit hiện tại** ở vị trí nhánh, chẳng hạn sửa message hoặc staged content. Nếu commit cũ đã public và người khác dựa vào, amend cũng là **history rewrite**.

Quy tắc thực hành: rất tiện cho commit local chưa chia sẻ; thận trọng với commit đã push/review.

### 9.7. Chỉnh lịch sử khác sửa lỗi

Có hai khái niệm cần tách:
- **Rewrite history:** Tạo commit khác để thể hiện quá khứ theo cách mới; có thể đổi ID.
- **Correct behavior:** Thêm thay đổi để code vận hành đúng, thường cần regression test.

Một commit bị xóa khỏi branch không tự bảo đảm code production trở về an toàn, vì artifact đã deploy và trạng thái DB có thể đã thay đổi.

### 9.8. Rebase và truy nguyên nguồn gốc

Sau rebase/cherry-pick/squash, một dòng code có thể xuất hiện trong commit mới, dù ý tưởng được viết trước đó ở commit cũ. Vì vậy khi điều tra:
- Xem PR và original commits.
- Tìm patch tương đương.
- Kiểm tra commit message/trailers.
- Dùng công cụ tìm kiếm theo nội dung thay đổi.
- Không dựa duy nhất vào commit timestamp và author.

**Lịch sử Git là một đồ thị thay đổi được tổ chức theo refs, không phải bản ghi bất biến về mọi hành động của con người.**

## 10. Remote, fetch, pull, push và giới hạn của đồng bộ lịch sử

### 10.1. Remote là tên của một repository khác

Một project có thể cấu hình remote tên origin:

~~~bash
git remote -v
git fetch origin
~~~

Remote có thể là một dịch vụ quản lý mã nguồn hoặc một Git server riêng. **origin chỉ là tên quy ước**, không tự đồng nghĩa nơi đáng tin nhất hoặc bản duy nhất được phép sửa.

### 10.2. Fetch không tự sửa working tree

Một thao tác fetch lấy thông tin và objects cần thiết, cập nhật remote-tracking refs như origin/main theo cấu hình. Nó thường **không merge các commit ấy vào branch local đang checkout**.

~~~text
main:           A --- B       (local branch)
origin/main:    A --- B --- C (remote-tracking ref sau fetch)
~~~

Có thể xem diff và lịch sử trước khi quyết định tích hợp thay đổi. Đây là cách làm an toàn hơn khi cần hiểu remote đã thay đổi gì.

### 10.3. Pull là tổ hợp thao tác

git pull thường thực hiện fetch rồi tích hợp các commit bằng merge hoặc rebase tùy cấu hình và tùy chọn. Vì thế một lệnh pull không chỉ “tải code về”; nó **có thể thay lịch sử branch và working tree**.

Người mới nên xem:

~~~bash
git status
git fetch origin
git log --oneline --graph --decorate main..origin/main
git diff main origin/main
~~~

rồi tích hợp theo quy trình dự án. Chưa hiểu sự khác biệt merge/rebase thì không nên đặt pull tự động rewrite lịch sử một cách mù quáng.

### 10.4. Push và quyền cập nhật ref

Push gửi những object cần thiết và yêu cầu cập nhật ref trên remote. Remote có thể:
- Chấp nhận hoặc từ chối vì không fast-forward.
- Bắt buộc check CI.
- Yêu cầu review/approval.
- Chặn force push.
- Giới hạn ai có quyền cập nhật main/release tags.

**Một commit đã tạo local không đồng nghĩa đã được đồng nghiệp xem, review hoặc chấp nhận để release.**

### 10.5. Remote-tracking branch không phải branch server sống tức thời

origin/main ở local phản ánh thông tin đã fetch gần nhất, không cập nhật liên tục khi người khác push. Nếu cần ra quyết định force-with-lease hoặc deploy, phải xét **độ mới của ref và quy tắc đồng bộ**.

Đây là một ví dụ nhỏ của bài toán hệ phân tán: hai bản sao lịch sử có thể khác nhau cho tới khi trao đổi thông tin.

### 10.6. Clone không đồng nghĩa đầy đủ

Với shallow clone:

~~~bash
git clone --depth 1 <repository-url>
~~~

chỉ một phần history được lấy ban đầu. Công cụ git bisect/log sâu có thể không đủ commit để điều tra. Partial clone còn có thể tải object theo nhu cầu.

Khi cần truy nguyên một bug từ nhiều tháng trước, phải kiểm tra repository đang có **đủ phạm vi lịch sử và objects** hay không.

### 10.7. Git server có thể bảo vệ quá trình nhưng không phải kết quả cuối

Branch protection/required checks hỗ trợ ngăn một số lỗi quy trình, nhưng:
- Test có thể thiếu.
- Review có thể bỏ sót semantic bug.
- Secret có thể bị đưa vào mã.
- Build pipeline có thể dùng dependency không tái lập.
- Nhánh phát hành hoặc hotfix có thể có chính sách khác.

Các policy này là một **lớp defense in depth cho quá trình phát triển**, không là chứng nhận correctness.

### 10.8. Quy trình branch đơn giản

Một nhóm nhỏ có thể dùng:
1. main luôn được kỳ vọng build/test tốt.
2. Mỗi thay đổi đi qua feature/fix branch.
3. PR mô tả vấn đề, giải pháp, test và rủi ro.
4. CI chạy tự động trước merge.
5. Review bởi người có trách nhiệm thích hợp.
6. Merge theo chiến lược đã thống nhất.
7. Release artifact được gắn với commit và tag.

Không cần quy trình phức tạp chỉ để có “nhiều branch”. Mục tiêu là **truy nguyên và kiểm soát chất lượng**, không là số lượng nhánh.

## 11. Pull request, code review và CI: lịch sử có giải thích

### 11.1. Pull request không chỉ là diff

Một PR/Merge Request nên trả lời:
- Vấn đề hoặc mục tiêu.
- Phạm vi của thay đổi.
- Bất biến/contract nào bị ảnh hưởng.
- Test nào đã viết/chạy.
- Có migration, backward compatibility hoặc flag không?
- Cần deploy theo thứ tự nào?
- Có thể rollback bằng cách nào?
- Ai có quyền phê duyệt?

Diff là bằng chứng về **những dòng thay đổi**, nhưng PR còn chứa lý do và quy trình kiểm tra.

### 11.2. Review chú trọng tính đúng và rủi ro

Một checklist theo góc nhìn người review:
- API contract có đổi không?
- Logic đã bao quát trường hợp null/empty/concurrent chưa?
- Thay đổi dữ liệu có giữ uniqueness/transaction invariant không?
- Có thêm race/độ trễ hoặc tác dụng phụ không?
- Test fail trên code cũ và pass trên code mới không?
- Code có lộ dữ liệu hoặc thiếu authorization không?
- Log/metrics có giúp debug nếu xảy ra sự cố không?
- Có ảnh hưởng cấu hình ở nhiều môi trường không?

Không chỉ review naming, formatting hay số dòng. Những thuộc tính này hữu ích nhưng **không đủ để xác nhận một thay đổi an toàn**.

### 11.3. CI và build status

**Continuous Integration (CI)** có thể chạy:
- Unit tests.
- Integration/contract tests.
- Static analysis.
- Type checking.
- Lint/format checks.
- Security/dependency checks.
- Build artifact.
- Migration validation hoặc schema compatibility tests.

CI cần gắn kết quả với **đúng commit/merge candidate**. Nếu branch được cập nhật sau lần test, kết quả cũ chưa chứng minh commit mới đã đạt. Với merge queue, có thể cần test tổ hợp cuối cùng chứ không chỉ từng nhánh độc lập.

### 11.4. “CI xanh” là chứng cứ có phạm vi

CI pass chứng minh **tập test/check đã chạy thành công** trong môi trường đó. Nó không chứng minh:
- Không còn bug.
- Không có race ở production.
- Mọi browser/network đều hỗ trợ.
- DB production có cùng dữ liệu như fixture.
- Hệ không có lỗi phân quyền.
- Một dependency ngoài không thay đổi hành vi.

Nên lưu test coverage và test design theo rủi ro, không biến màu xanh CI thành khẳng định tuyệt đối.

### 11.5. Traceability qua issue, PR, commit

Một đường liên kết tốt:

~~~text
Issue LP-318:
  "Retry completion làm tăng tiến độ hai lần"
            |
            v
PR #842:
  giải pháp: uniqueness + idempotency
            |
            v
Commit:
  fix(progress): deduplicate completion events
            |
            v
CI run:
  unit + concurrency tests passed
            |
            v
Release v2.4.1
            |
            v
Deployment:
  production, artifact digest ...
~~~

Các mã issue/PR chỉ minh họa. Điều quan trọng là **liên kết có thể đi ngược hai chiều**: từ sự cố production về thay đổi nguồn, và từ thay đổi nguồn tới artifact/triển khai.

### 11.6. Review comment và quyết định bị mất khỏi Git thế nào?

Git commit thường không lưu toàn bộ thread thảo luận trong dịch vụ hosting. Nếu tổ chức cần audit lâu dài, cần chính sách retention/export hoặc reference tới issue/ADR. Nếu repository được chuyển sang hosting khác, **commit history có thể còn nhưng PR review comments không tự đi theo**.

Vì vậy đừng đặt mọi lý do thiết kế quan trọng duy nhất trong một chat thread ngắn hạn. Những quyết định lớn nên được ghi trong **ADR hoặc tài liệu repository** phù hợp.

### 11.7. Changeset nhỏ dễ kiểm chứng hơn

Một PR thay đổi 8.000 dòng từ nhiều mục tiêu khó review hơn PR nhỏ, có mục đích nhất quán. Tuy nhiên chia nhỏ không được làm các trạng thái trung gian không build/test được hoặc tạo migration không an toàn.

Tiêu chí tốt không chỉ là “ít dòng”, mà là **mỗi thay đổi có một contract và kiểm thử rõ**.

### 11.8. Deployment không tự xảy ra sau merge

Nhiều hệ:
- Merge lên main chưa deploy.
- Release branch mới được build.
- Một environment chạy artifact cũ.
- Có canary/blue-green.
- Feature flag bật ở thời điểm khác.
- Database migration được áp dụng riêng.

Để điều tra production, phải biết **artifact digest và config/flag/migration** thực tế, không suy “main HEAD hiện tại chính là production”.

## 12. Commit message và cách ghi lý do để truy nguyên

### 12.1. Mục tiêu của thông điệp commit

Một message tốt giúp người đọc tương lai hiểu:
- **What:** Những thay đổi chính.
- **Why:** Vấn đề/ràng buộc làm thay đổi cần thiết.
- **Scope:** Thành phần bị ảnh hưởng.
- **Verification:** Test hoặc bằng chứng nếu cần.
- **Related work:** Issue/ADR/PR.

Ví dụ:

~~~text
fix(progress): prevent duplicate completion count

Completion requests may be retried after a timeout. Counting
every request increments progress twice for the same lesson.

Insert a unique completion record and derive the aggregate
from accepted records. Add a regression test for concurrent
retries.

Refs: LP-318
~~~

Message này hữu ích hơn “fix bug” vì giải thích **cơ chế lỗi và lựa chọn sửa**.

### 12.2. Subject ngắn, body diễn giải lý do

Một quy ước được nhiều nhóm dùng:
- Subject ngắn và rõ mục đích.
- Dòng trống.
- Body nói thêm lý do/đánh đổi.
- Trailers cho issue, co-author hoặc thông tin quy trình khi cần.

Không cần áp một chuẩn tên message cho mọi dự án, nhưng nên **nhất quán và có khả năng tìm kiếm**.

### 12.3. Không viết một điều không thể chứng minh

Tránh message kiểu:
- “Fix all bugs.”
- “100% secure.”
- “Performance improved everywhere.”
- “Fully backward-compatible” khi chưa có kiểm tra.

Nên ghi thay đổi **đã thực hiện** và test **đã chạy**. Commit message là tài liệu kỹ thuật, không là quảng cáo.

### 12.4. Phân biệt symptom và mechanism

Ví dụ:
- Symptom: UI hiện 12/20 sau khi học viên hoàn thành bài thứ 13.
- Mechanism: API ghi completion thành công nhưng cache summary được xây trước transaction và không invalidation đúng.
- Fix: Sau commit, phát invalidation hoặc gắn version kiểm tra read path.
- Test: Một test đọc ngay sau completion và một test retry concurrent.

Một message ghi rõ mechanism giúp người điều tra sau này phân biệt **bản vá symptom** với **sửa điều kiện tạo lỗi**.

### 12.5. Breaking change

Nếu thay đổi API đổi ý nghĩa field completedCount:
- Nêu rõ contract cũ/mới.
- Migration plan.
- Compatibility/deprecation window.
- Các consumer cần cập nhật.
- Ảnh hưởng dữ liệu lịch sử.

Commit subject có thể theo quy ước breaking change nếu nhóm dùng, nhưng **chỉ tên message không thay thế versioning và migration**.

### 12.6. Không nhét secrets hoặc dữ liệu cá nhân vào commit message

Lịch sử thường được sao chép, fork và backup. Không nên viết:
- Access token.
- Private keys.
- Password.
- Full nội dung bài nộp riêng tư.
- Dữ liệu cá nhân không cần thiết.

Nếu một lỗi có dữ liệu nhạy cảm, mô tả bằng **mã issue/tài liệu có phân quyền**, không chép dữ liệu vào history không cần thiết.

### 12.7. Một commit không phải hóa đơn chứng minh ai chịu lỗi

Metadata author/committer giúp liên hệ công việc, nhưng nhiều người có thể tham gia:
- Đề xuất requirement.
- Review.
- Triển khai.
- Chọn feature flag.
- Thiết kế DB schema.
- Viết test.
- Vận hành hệ.

Truy nguyên nguyên nhân là để **khắc phục điều kiện hệ thống và học từ sự cố**, không nhằm mặc định quy trách nhiệm cá nhân cho dòng cuối cùng được sửa.

## 13. Tìm thay đổi theo nội dung: log search, pickaxe và path history

### 13.1. Tìm commit theo message

~~~bash
git log --oneline --grep="progress"
git log --oneline --grep="LP-318"
~~~

Đây là điểm bắt đầu nếu dự án có commit message/issue IDs tốt. Nhưng:
- Message có thể không nhắc đúng từ khóa.
- Từ ngữ có thể đổi qua thời gian.
- Một fix có thể được squash/rebase.
- Tác giả không nêu root cause trong message.

Vì vậy tìm message không phải phương pháp duy nhất.

### 13.2. Tìm lịch sử một file

~~~bash
git log --oneline -- src/progress.py
git log -p -- src/progress.py
~~~

Lệnh log theo path giúp thu hẹp phạm vi. Nhưng nếu file đổi tên, copy, split hoặc logic di chuyển sang file khác, history theo một path có thể **không phản ánh toàn bộ nguồn gốc chức năng**.

### 13.3. Rename detection là suy luận từ nội dung

Git thường phát hiện rename dựa trên mức độ tương tự của nội dung giữa hai snapshot, không lưu một “rename object” độc lập cho mỗi lần đổi tên. Khi muốn xem qua rename, có thể dùng:

~~~bash
git log --follow -- src/progress.py
~~~

--follow thường dùng cho một path và có giới hạn ở một số dạng merge/history. Không nên coi “Git báo rename” là bằng chứng không thể tranh cãi về danh tính file nếu nhiều file cùng nội dung hoặc bị chia/tách lớn.

### 13.4. Pickaxe: tìm commit làm số lần xuất hiện chuỗi thay đổi

~~~bash
git log -S"completedCount" --oneline
git log -S"completedCount" -p
~~~

Option -S tìm những thay đổi mà **số lần xuất hiện** của chuỗi được quan tâm thay đổi giữa hai trạng thái theo phạm vi Git xét. Nó hữu ích để tìm lúc một identifier/biểu thức được thêm/xóa.

Lưu ý: nếu một dòng dùng chuỗi được sửa nhưng tổng số lần xuất hiện giữ nguyên, -S có thể không cho kết quả như mong muốn.

### 13.5. Grep theo nội dung diff

~~~bash
git log -G"completedCount.*\+" --oneline
~~~

-G tìm patch có dòng thêm/bớt khớp một biểu thức chính quy theo quy tắc của Git. Nó khác -S và có thể hữu ích khi chuỗi vẫn tồn tại nhưng **biểu thức thay đổi**.

Regex cụ thể phải được quote đúng theo shell trên môi trường thực. Lệnh là minh họa; khi chạy cần kiểm tra syntax, escaping và phiên bản công cụ.

### 13.6. Diff có thể làm mất bối cảnh

Một patch cho thấy:
~~~text
- cache.invalidate(course_id)
+ cache.invalidate_later(course_id)
~~~

Nhưng nguyên nhân có thể còn nằm ở:
- Event queue được xử lý bất đồng bộ.
- Thứ tự DB transaction.
- Tính không có giới hạn độ trễ của replica.
- Logic front-end chờ version.
- Feature flag bật riêng trên production.

Nên xem **callers, tests, config và timeline**, không chỉ một diff snippet.

### 13.7. Thay đổi file không có nghĩa thay đổi hành vi

Một commit formatter sửa hàng nghìn dòng nhưng không đổi ngữ nghĩa dự định; một dependency update chỉ sửa 3 dòng lockfile có thể đổi hành vi lớn.

Vì vậy:
- Đánh giá patch theo semantics.
- Kiểm tra dependency graph.
- Tìm test/behavioral evidence.
- Không dùng số dòng thay đổi như thước đo nguyên nhân.

### 13.8. Khi không tìm thấy commit gây lỗi

Có thể sự cố không đến từ Git history đang xét:
- Environment variables bị sửa qua console.
- Database đổi trạng thái.
- Service ngoài thay response.
- Cache hoặc queue backlog.
- Timezone/clock behavior.
- Một release binary không được build từ commit đã nghĩ.
- Feature flag có cấu hình riêng.
- Dữ liệu tăng qua ngưỡng gây performance regression.

Lúc đó cần mở rộng phạm vi bằng chứng sang **deployment logs, audit, configs, DB schemas, metrics và các external dependencies**.

## 14. git blame: ai thay dòng này và tại sao chưa đủ

### 14.1. Chức năng của blame

~~~bash
git blame src/progress.py
git blame -L 50,90 src/progress.py
~~~

Blame thường quy chiếu từng dòng được chọn trong snapshot hiện tại đến commit đã thay đổi dòng ấy theo thuật toán lịch sử. Đây là công cụ để **bắt đầu đi từ dòng code sang commit giải thích**, không phải để tự động chỉ người có lỗi.

### 14.2. Một dòng hiện tại có thể có lịch sử phức tạp

Ví dụ:
- Developer A viết thuật toán đúng lúc ban đầu.
- Developer B chuyển nguyên đoạn sang file mới.
- Developer C chạy formatter.
- Developer D đổi config khiến thuật toán chạy ở case trước đây không có.

Blame của dòng hiện tại có thể cho thấy C hoặc B tùy cách di chuyển/format và tùy tùy chọn, dù **điều kiện gây lỗi** gắn với config D hoặc một assumption cũ.

### 14.3. Tùy chọn bỏ qua thay đổi whitespace

~~~bash
git blame -w src/progress.py
~~~

-w giúp bỏ qua một số khác biệt whitespace khi truy tìm nguồn gốc. Với code được formatter chỉnh nhiều, điều này có thể hữu ích.

Một số cấu hình có thể dùng ignore-revs-file để bỏ qua commit format lớn trong blame, nhưng cần bảo trì danh sách theo chính sách và không “bỏ qua” những commit thật sự đổi semantics.

### 14.4. Theo dòng được chuyển hoặc copy

Một số tùy chọn như -M và -C cho phép Git thử phát hiện dòng code được di chuyển hoặc copy theo mức tương tự. Chúng không tạo bằng chứng tuyệt đối vì việc định danh “cùng một dòng logic” khi code bị chia, thay tên hoặc sửa lớn là một bài toán suy luận.

### 14.5. Quy trình từ blame tới bằng chứng

1. Xác định một dòng thật sự liên quan tới symptom.
2. Chạy blame trên đúng commit/artifact của phiên bản lỗi.
3. Mở commit được blame chỉ tới.
4. Đọc toàn patch, message và PR.
5. Xem test/contract tại thời điểm commit đó.
6. Kiểm tra điều kiện dữ liệu/config khi sự cố xảy ra.
7. Thử tái hiện lỗi trên baseline trước/sau nếu có thể.
8. Ghi **cơ chế gây lỗi**, không chỉ tên tác giả.

### 14.6. Blame đối với branch sai có thể gây kết luận sai

Nếu production đang chạy release/2.4 nhưng bạn blame main HEAD đã có thêm ba tháng thay đổi, dòng hiện tại có thể khác hoàn toàn phiên bản lỗi.

Nên định danh source commit của artifact lỗi trước:

~~~bash
git blame <production-commit> -- src/progress.py
~~~

Cú pháp có thể cần điều chỉnh nếu file path ở revision khác; ý tưởng là blame **đúng phiên bản đang điều tra**.

### 14.7. Blame không thấy mọi nguyên nhân ở runtime

Một dòng:

~~~python
if cache_enabled:
    return cache.get(progress_key)
~~~

có thể tồn tại từ lâu và đúng khi cache_enabled=false. Lỗi chỉ xuất hiện khi flag bật cho một tenant. Blame code chỉ giúp biết khi nào dòng được thêm; cần **audit config rollout** để biết khi nào điều kiện thực thi đổi.

**Truy nguyên dòng code và truy nguyên lần kích hoạt bug là hai câu hỏi khác nhau.**

## 15. git bisect: dùng tìm kiếm nhị phân trên lịch sử để khoanh commit

### 15.1. Bài toán

Một bản đã biết tốt ở commit G, bản hiện tại đã biết lỗi ở commit B. Giả sử có N commit ứng viên trên một đoạn lịch sử tuyến tính thích hợp.

Nếu test mỗi commit từ đầu đến cuối, có thể cần O(N) lần kiểm tra. Với **binary search** và một predicate có tính ổn định/phù hợp, ta có thể giảm số lần test xuống xấp xỉ:

\[
O(\log_2 N)
\]

trên lịch sử tuyến tính đơn giản. Git bisect áp dụng ý tưởng tìm kiếm trên đồ thị commit để thu hẹp vùng thay đổi, nhưng không phải mọi trường hợp đều đúng như chia đôi một array.

### 15.2. Định nghĩa good và bad rõ ràng

Một predicate ví dụ:
- **Good:** Chạy test “retry completion không làm completedCount tăng hai lần” và test pass.
- **Bad:** Test cho kết quả đếm trùng.

Không chọn “good = hệ có cảm giác chạy ổn” và “bad = đôi khi hơi chậm” nếu không có tiêu chí đo. Một predicate càng mơ hồ càng dễ dẫn tới kết luận sai.

### 15.3. Chuẩn bị trước khi bisect

Trước khi chuyển commit liên tục:
- Đảm bảo working tree không có thay đổi chưa lưu hoặc đã có cách bảo vệ.
- Biết branch/current commit ban đầu.
- Chuẩn bị script test tự động nếu được.
- Khóa dependency/test environment khi có thể.
- Xác định good và bad commits thực sự đã được kiểm thử.
- Biết có migration/schema compatibility làm test build cũ không chạy không.

**Không dùng bisect trên workspace còn thay đổi quý giá chưa commit rồi bỏ qua cảnh báo của Git.**

### 15.4. Ví dụ quy trình thủ công

~~~bash
git bisect start
git bisect bad <bad-commit>
git bisect good <good-commit>

# Git checkout một commit ứng viên.
# Chạy cùng một phép kiểm tra và ghi nhận kết quả.

git bisect good
# hoặc
git bisect bad

# Lặp theo hướng dẫn tới khi có commit nghi vấn.
git bisect reset
~~~

Dòng chứa placeholder là minh họa và cần thay bằng commit IDs thật. Sau khi xong, **git bisect reset** giúp trở lại trạng thái trước bisect theo workflow Git; vẫn cần xem status.

### 15.5. Bisect tự động bằng script

~~~bash
git bisect start <bad-commit> <good-commit>
git bisect run ./scripts/check_progress_regression.sh
git bisect reset
~~~

Kịch bản test cho bisect thường dùng exit code:
- 0: good.
- 1..127 trừ 125: bad theo convention được hỗ trợ.
- 125: skip (không thể kiểm tra commit).
- Những mã khác có quy định đặc biệt; nên xem help Git để tránh script đưa kết quả sai.

Không để script dùng ngẫu nhiên hoặc gọi production thật. Nó nên **tái hiện một tiêu chí có thể kiểm chứng và có môi trường cô lập**.

### 15.6. Bisect cho kết quả “first bad commit” dưới giả định nào?

Để kết luận mạnh, cần giả định gần như:
- Good/bad predicate xác định được trên mỗi trạng thái.
- Môi trường test tương đương nhau.
- Lỗi xuất hiện sau một điểm và vẫn tồn tại theo phạm vi lịch sử xét.
- Không có nhiều lần lỗi xuất hiện rồi được sửa rồi lại tái xuất theo cách làm predicate không đơn điệu trên đường xét.
- Commit được test có đủ dependency/schema để chạy.

Nếu một bug chỉ xuất hiện khi feature flag được bật vào ngày khác, bisect code có thể chỉ tìm commit đưa mã vào, **không tìm được sự kiện kích hoạt thực tế**.

### 15.7. Flaky tests làm bisect sai

Nếu test fail với xác suất 20% vì race, một lần run trên commit tốt có thể bị đánh dấu bad và khiến bisect đi sai hướng.

Biện pháp:
- Chạy nhiều lần theo tiêu chí ổn định đã chọn.
- Tách phụ thuộc network/thời gian bên ngoài.
- Dùng seeded test data và environment cố định.
- Thu thập log khi fail.
- Nếu chưa kết luận, dùng skip thay vì đoán good/bad.
- Xem lại độ ổn định của test trước khi tin kết quả.

### 15.8. Commit không build được

Một commit giữa chặng có thể không build được vì dependency registry không còn, migration chưa áp dụng hoặc toolchain không phù hợp. Trong bisect, có thể đánh dấu **skip**, nhưng nhiều skip liên tiếp có thể khiến kết quả không còn duy nhất.

Không tự coi **build failure** của commit cũ là “đã gây bug production” nếu predicate của bạn là duplicate progress. Hai loại lỗi khác nhau.

### 15.9. Kết quả bisect vẫn cần phân tích cơ chế

Giả sử bisect đưa ra commit F, trong đó:
- Một cache mới được thêm.
- Test bắt đầu fail.
- Nhưng cache đúng theo thiết kế nếu write path phát invalidation.

Root cause có thể là **thiếu hợp đồng invalidation giữa hai service** hoặc thứ tự triển khai sai. F là **bằng chứng về thay đổi làm test chuyển trạng thái**, chưa chắc là lời giải thích đầy đủ.

### 15.10. Đồ thị commit và nhiều nhánh

Với merge history, Git bisect hoạt động trên tập commit reachable và chọn những điểm thử theo đồ thị; không phải chỉ chia đôi số dòng của git log --oneline. Merge commits, revert và cherry-pick có thể làm kết quả khó hiểu.

Nếu nghi lỗi xuất hiện trong **tích hợp hai nhánh** chứ không trong từng nhánh riêng, cần kiểm tra merge commit, CI của merge candidate và interaction giữa các patch.

### 15.11. Khi không nên dùng bisect ngay

- Chưa biết phiên bản production đang chạy.
- Không có reliable regression predicate.
- Lỗi chỉ do dữ liệu production không có trong test.
- Bug phụ thuộc ngày/giờ, mạng, load hoặc sự cố bên ngoài.
- Lịch sử quá nông hoặc không có build environment cho commit cũ.

Khi ấy bước trước là **thu thập bằng chứng, tạo reproducer và tìm baseline tốt/xấu đáng tin**. Bisect là công cụ tăng tốc **sau khi có câu hỏi kiểm thử rõ**.

## 16. Tái hiện lỗi và bằng chứng: không đoán trước khi kiểm chứng

### 16.1. Symptom là quan sát, không phải nguyên nhân

Ví dụ học viên phản ánh:

> “Sau khi hoàn thành L10, trang tiến độ vẫn hiển thị 12/20 thay vì 13/20.”

Những giả thuyết có thể:
- Request hoàn thành không tới server.
- DB transaction rollback.
- Bản ghi đã lưu nhưng summary query sai.
- Cache giữ trạng thái cũ.
- Replica đọc chậm.
- Front-end dùng dữ liệu cũ.
- Logic loại trừ bài chưa được xuất bản.
- Một thay đổi deployment chưa áp dụng ở tất cả vùng.

**Một symptom có nhiều cơ chế khả dĩ.** Kỹ năng điều tra là thiết kế phép đo phân biệt giả thuyết, không tìm một commit có tên nghe hợp lý rồi kết luận.

### 16.2. Điều kiện tái hiện tối thiểu

Một mô tả tốt:
- Phiên bản API/artifact.
- Trạng thái và schema DB đầu vào.
- Vai trò/quyền của người học.
- Chuỗi request với ID và thời điểm tương đối.
- Feature flags/cấu hình.
- Cache/replica/queue state nếu liên quan.
- Kết quả kỳ vọng và kết quả thực.
- Có tái hiện được bao nhiêu lần.

Ví dụ:

~~~text
Given:
  Student U42 enrolled in Course C7
  Completed lessons = {L01..L12}
  Lesson L13 published and not completed
  API version = release 2.4.1

When:
  POST completion(U42,L13) -> HTTP 200
  GET progress(U42,C7) immediately

Expected:
  count = 13

Observed:
  count = 12 on one API region

Notes:
  Retry GET after 60 seconds -> count = 13
~~~

Đây là bằng chứng gợi ý **độ mới của đọc/cache**, nhưng chưa đủ để khẳng định cache là nguyên nhân: replica lag cũng có thể gây triệu chứng.

### 16.3. Thay đổi một biến để phân biệt giả thuyết

Một số phép đối chứng:
- Đọc trực tiếp nguồn có thẩm quyền và so với API.
- Bypass cache trong môi trường test.
- Đọc từ leader/replica khác theo policy.
- Kiểm tra event đã được consume.
- Tắt feature flag trên staging.
- So request route trước và sau deployment.
- Đọc trạng thái DB ở thời điểm hợp lệ.

Chú ý **không bypass kiểm tra quyền trên production** để debug; thực hiện đối chứng bằng công cụ/quyền dành cho vận hành và dữ liệu được phép.

### 16.4. Regression test cho bug thật

Một regression test tốt nên:
1. Fail trên phiên bản có bug theo cùng điều kiện.
2. Pass trên phiên bản đã sửa.
3. Kiểm tra hành vi nghiệp vụ, không chỉ chi tiết nội bộ.
4. Chạy ổn định, không lệ thuộc clock thật nếu có thể giả lập.
5. Có tên giải thích lỗi đã từng xảy ra.
6. Không dùng dữ liệu cá nhân thật.
7. Bao gồm concurrency/timing nếu nguyên nhân là race.

Mục tiêu của regression test là **ngăn lớp lỗi quay lại**, không chỉ tái tạo một input cụ thể rồi xóa test sau khi sửa.

### 16.5. Trạng thái DB phải được kiểm soát

Nếu test dùng cùng database có dữ liệu của run trước, kết quả có thể khác nhau. Có thể dùng transaction rollback trong test, database/container cô lập hoặc fixtures/migrations tái lập.

Dữ liệu đầu vào phải được version hóa khi thích hợp; **chỉ checkout commit cũ không tái tạo DB production cùng thời điểm**.

### 16.6. Reproducibility và determinism

Một chương trình có thể có các nguồn không xác định:
- Randomness.
- Timezone/clock.
- Thread scheduling.
- Network timeout.
- Hash iteration order của runtime hoặc bản version.
- External API responses.
- CPU architecture/floating-point behavior.
- DB query plan và dữ liệu.

Khi tìm bug:
- Dùng seeded randomness.
- Mock time khi hợp lý.
- Giảm phụ thuộc external service.
- Ghi version/feature flag.
- Lưu request IDs và trace IDs.
- Chạy nhiều lần khi nghi flaky race.

**Tái lập môi trường là một phần của lập luận nhân quả**, không chỉ là tiện ích test.

## 17. Dòng thời gian triển khai và sự cố

### 17.1. Commit time không phải deploy time

Một timeline minh họa:

~~~text
08:00  Commit F được merge vào main
08:20  CI build image digest D1
09:10  Staging chạy image D1
10:00  DB migration M12 applied ở production
10:15  Production rollout 20% image D1
10:18  Lỗi tiến độ xuất hiện ở một phần user
10:25  Rollout dừng
10:30  Feature flag cache_v2 tắt
10:33  Tỷ lệ lỗi giảm
~~~

Nếu nhìn mỗi commit time 08:00 sẽ bỏ qua sự kiện migration, canary và feature flag. Một sự cố có thể do **tương tác nhiều thay đổi triển khai khác thời điểm**.

### 17.2. Những nguồn dữ liệu cần liên kết

| Nguồn | Câu hỏi |
| --- | --- |
| Git commits/tags | Nội dung source khác ở đâu? |
| PR/ADR/issue | Tại sao và ai đã review thay đổi? |
| CI build record | Từ commit nào, toolchain/dependency nào? |
| Registry artifact digest | Artifact thực được deploy là gì? |
| Deployment events | Khi nào, ở môi trường/pod/region nào? |
| Feature flag audit | Logic nào được bật cho cohort nào? |
| Migration history | Schema/data đã biến đổi thế nào? |
| Application logs/traces | Request đi qua code path nào? |
| Metrics | Bất thường bắt đầu ở đâu/với tỷ lệ nào? |
| DB/queue/cache metrics | Replica lag, backlog, lock, cache misses? |
| Incident ticket | Giả thuyết, hành động và quyết định đã ghi? |

Không dùng một nguồn đơn lẻ để tái dựng toàn bộ sự cố.

### 17.3. Correlation khác causation

Lỗi bắt đầu lúc bản cập nhật D1 được deploy. Điều đó tạo **tương quan thời gian**, chưa chứng minh D1 gây lỗi.

Có thể có sự kiện đồng thời:
- Tăng traffic do chiến dịch.
- External API bị chậm.
- Cache cluster thay cấu hình.
- Một migration độc lập chạy đúng lúc.
- Release D1 chỉ kích hoạt latent bug cũ.
- Kết quả quan sát bị trễ do dashboard.

Cần phép thử phân biệt: rollback D1 có làm hết lỗi không, chỉ cohort chạy D1 bị lỗi hay không, test trên D1 với dữ liệu tương ứng có fail không, và cơ chế nào giải thích kết quả.

### 17.4. Giữ audit trail

Một incident timeline nên ghi:
- Thời gian theo timezone thống nhất và độ tin cậy timestamp.
- Người/hệ thực hiện thao tác.
- Những thay đổi môi trường.
- Bằng chứng/metric.
- Ảnh hưởng tới user.
- Quyết định mitigation.
- Kết quả đo sau mỗi thay đổi.

Không đưa password/token hoặc thông tin riêng tư không cần thiết vào incident ticket. Giữ **request IDs và mã artifact** thường có ích hơn chép raw payload nhạy cảm.

### 17.5. Cùng source commit có thể có nhiều artifact

Nếu build không reproducible hoặc dependency không được khóa, hai bản build từ commit C có thể khác nhau. Ngay cả build reproducible, config khi chạy vẫn có thể khác.

Vì vậy deployment record nên lưu:
- Source repository + full commit ID.
- Build run identifier.
- Artifact immutable digest.
- Runtime/config/flag version theo policy.
- Migration/schema version liên quan.

“Đã deploy commit C” là mô tả chưa đủ nếu không biết **binary/container nào và môi trường nào**.

### 17.6. Canary và so sánh hai nhóm

Canary rollout đưa artifact mới tới một phần traffic. Nếu chỉ cohort canary có lỗi, đó là bằng chứng mạnh rằng **tập thay đổi giữa hai cohort** liên quan. Nhưng vẫn cần xét:
- Cohort có đặc tính user khác nhau không?
- Cache/DB shard có khác không?
- Routing/region có khác không?
- Feature flags có thật giống nhau không?

Canary là một thí nghiệm vận hành hữu ích, nhưng không tự là randomized controlled experiment được thiết kế chặt chẽ trong mọi tổ chức.

### 17.7. Rollback và quan sát lại

Nếu tắt flag hoặc rollback artifact làm tỷ lệ lỗi giảm, đó là một tín hiệu mạnh giúp khoanh phạm vi. Nhưng:
- Có thể lỗi cũng tự hết do cache TTL.
- Dữ liệu đã ghi sai có thể vẫn cần sửa.
- Rollback binary cũ có thể không tương thích schema mới.
- Hàng đợi công việc có thể đang chứa message theo version mới.

Cần **xác minh hồi phục bằng metric và invariant**, không chỉ thấy deployment công cụ báo thành công.

### 17.8. Sự cố không chỉ là code bug

Một hệ thống học tập có thể bị:
- Sự cố DNS/network.
- Hết disk/inode.
- Hết connection pool.
- Certificate hết hạn.
- Queue chậm.
- Read replica trễ.
- DB index/plan thay đổi do dữ liệu tăng.
- Config secret rotation sai.
- Quota storage hoặc API limit.

Git log vẫn hữu ích nếu thay đổi config/IaC có trong source, nhưng nguyên nhân thực có thể nằm **ngoài Git**. Đừng ép mọi sự cố có một commit gây lỗi.

## 18. Truy nguyên nguyên nhân gốc: từ giả thuyết tới cơ chế kiểm chứng

### 18.1. Phân biệt trigger, direct cause và systemic cause

Một cách phân tích:
- **Trigger:** Điều kiện làm lỗi bắt đầu xuất hiện, ví dụ bật cache_v2.
- **Direct mechanism:** Read path trả summary cũ vì cache key không chứa version và invalidation đến muộn.
- **Contributing factors:** Thiếu test read-after-write, replica lag không được giám sát, thiếu rollout guardrail.
- **Systemic cause:** Quy trình thay đổi API/cache chưa yêu cầu contract consistency và integration test tương ứng.

Không phải incident nào cũng có đúng một “root” duy nhất. Thường có **mạng lưới điều kiện góp phần**, và hành động phòng ngừa cần giải quyết nhiều lớp.

### 18.2. Phương pháp hỏi “vì sao?” có kiểm chứng

Ví dụ:
1. Vì sao tiến độ hiện cũ? → API lấy value cache cũ.
2. Vì sao cache cũ còn tồn tại? → Invalidation event chưa tới worker.
3. Vì sao event chưa tới? → Queue backlog tăng do consumer lỗi.
4. Vì sao consumer lỗi? → Schema event mới không tương thích.
5. Vì sao không phát hiện? → Thiếu contract test giữa producer/consumer và cảnh báo lag.

Đây là một **chuỗi giả thuyết cần bằng chứng**, không phải chỉ kể một câu chuyện nghe hợp lý. Mỗi bước nên có log, test, phiên bản schema hoặc metric tương ứng.

### 18.3. Bằng chứng mạnh và yếu

Bằng chứng yếu:
- “Có vẻ lỗi do commit gần nhất.”
- “Người viết module này chắc đã làm sai.”
- “Sau khi restart thì chạy, vậy do RAM.”
- “Tôi không tái hiện được nên chắc không còn.”

Bằng chứng mạnh hơn:
- Test nhỏ tái hiện lỗi trên artifact D1 và pass trên D0.
- Traces cho thấy cùng request đọc từ một replica lag.
- Patch code xác định đường thiếu invalidation.
- Replay event trước/sau schema migration thể hiện consumer fail.
- Một mitigation thay đúng điều kiện làm lỗi biến mất theo nhiều lần kiểm tra.

### 18.4. Root cause không đồng nghĩa “tìm người gây lỗi”

Truy nguyên dựa trên bằng chứng nhằm **giảm khả năng tái diễn**, không phải xác định một cá nhân để đổ lỗi. Một developer có thể viết code theo requirement đúng tại thời điểm đó; environment hoặc contract về sau đổi làm giả định không còn đúng.

Một postmortem có ích ghi:
- Tác động.
- Dòng thời gian.
- Cơ chế kỹ thuật.
- Những yếu tố góp phần.
- Điều đã hoạt động tốt và điều chưa.
- Action items có owner và tiêu chí hoàn tất.
- Những gì còn chưa chắc chắn.

### 18.5. Từ root cause tới phòng ngừa

Nếu bug do missing cache invalidation, một kế hoạch hợp lý có thể bao gồm:
- Sửa read/write contract.
- Test read-your-writes/concurrent retries.
- Bổ sung version token cho summary.
- Giám sát projection/cache lag.
- Canary/rollback trigger.
- Tài liệu hóa consistency SLO.
- Đối soát dữ liệu đã bị ảnh hưởng.

Chỉ sửa một dòng và đóng incident mà **không cập nhật cơ chế phát hiện** có thể khiến lỗi lặp trong một service khác.

### 18.6. Root cause và unknowns

Nếu không đủ dữ liệu do log retention, thiếu artifact, build không tái lập hoặc cache đã hết hạn, hãy ghi rõ **điều chưa thể chứng minh**. Không nên biến giả thuyết khả dĩ nhất thành sự thật chắc chắn.

Có thể có kết luận ở các mức:
- Confirmed: test/bằng chứng xác nhận trực tiếp.
- Strongly supported: nhiều nguồn độc lập phù hợp.
- Plausible: hợp lý nhưng thiếu xác minh.
- Ruled out: có đối chứng phù hợp loại trừ.

Độ chắc chắn là một phần chất lượng báo cáo kỹ thuật.

### 18.7. Những câu hỏi trước khi tuyên bố nguyên nhân

1. Phiên bản lỗi thực sự là artifact nào?
2. Đã tái hiện bug trên môi trường kiểm soát chưa?
3. Có một baseline tốt đáng tin không?
4. Có thay đổi dữ liệu/config/traffic cùng lúc không?
5. Điều gì sẽ quan sát khác nếu giả thuyết của tôi sai?
6. Bằng chứng có nhất quán ở các replica/region không?
7. Một bản vá có giải quyết cơ chế hay chỉ che symptom?
8. Có test và monitoring để phát hiện tái diễn không?

**Tư duy phản chứng** — tìm điều kiện làm giả thuyết thất bại — thường hữu ích hơn chỉ tìm chứng cứ ủng hộ ý tưởng ban đầu.

## 19. Phục hồi thay đổi: restore, revert, reset, reflog và rollback

### 19.1. Trước mọi thao tác khôi phục

Hãy trả lời:
- Thay đổi ở working tree, index hay đã commit?
- Commit đã được push/merge hoặc người khác dựa vào chưa?
- Cần hủy **nội dung code**, hủy **một commit cụ thể** hay hủy **deployment**?
- Có dữ liệu quan trọng chưa commit hoặc file untracked không?
- Có migration/ghi dữ liệu production đã diễn ra không?

Đây là các câu hỏi khác nhau; **không có một lệnh reset dùng đúng cho mọi trường hợp**.

### 19.2. restore: khôi phục nội dung file có chọn lọc

Ví dụ:

~~~bash
git restore -- src/progress.py
~~~

Trong cách dùng mặc định thường gặp, nó khôi phục nội dung file trong working tree từ index, **làm mất những sửa đổi chưa stage ở file ấy**. Do đó chỉ chạy khi thật sự muốn bỏ phần thay đổi đó.

Để lấy nội dung từ một commit xác định, cần dùng --source và có thể chỉ định --staged/--worktree theo nhu cầu. Không nên đoán default cho một đường khôi phục có giá trị.

### 19.3. Unstage khác discard

Một trường hợp file đã stage nhưng muốn đưa khỏi index, giữ nội dung ở working tree:

~~~bash
git restore --staged -- src/progress.py
~~~

Thường dùng để **bỏ stage** mà không xóa nội dung đang làm việc. Nó không giống git restore không có --staged. Cần đọc status/diff ngay sau khi thao tác để chắc chắn.

### 19.4. revert: hủy hiệu ứng bằng commit mới

~~~bash
git revert <commit-id>
~~~

Revert tạo một thay đổi mới nhằm **đảo ngược patch của commit được chọn** so với trạng thái lịch sử đang áp dụng. Nó giúp giữ audit trail trên branch đã chia sẻ, không xóa commit gốc khỏi lịch sử.

Tuy nhiên revert có thể:
- Gặp conflict nếu code sau đó đã thay đổi.
- Không đảo được side effects ở database hay hệ ngoài.
- Cần xử lý đặc biệt với merge commit (chọn mainline parent theo quy tắc).
- Làm ảnh hưởng logic đã dựa trên patch cũ.

**Revert không tự tương đương rollback toàn hệ thống.**

### 19.5. reset: thay đổi ref HEAD và có thể index/working tree

Các chế độ thường gặp:

| Lệnh khái niệm | Branch/HEAD | Index | Working tree |
| --- | --- | --- | --- |
| reset --soft TARGET | Di chuyển ref tới target | Giữ nguyên theo trạng thái trước | Giữ nguyên |
| reset --mixed TARGET | Di chuyển ref tới target | Cập nhật theo target | Giữ nguyên |
| reset --hard TARGET | Di chuyển ref tới target | Cập nhật theo target | Cập nhật theo target, có thể mất thay đổi |

Bảng là cách hiểu phổ biến cho reset ở branch bình thường; còn có các chế độ/đường dùng khác. **reset --hard có thể làm mất thay đổi được theo dõi chưa commit**, nên tuyệt đối không dùng để “dọn trạng thái” khi chưa xem status và chưa bảo vệ công việc.

### 19.6. Revert hay reset với shared history?

- Với commit đã merge trên main và được nhiều người dùng, **revert** thường là lựa chọn an toàn hơn vì không rewrite các commit đã chia sẻ.
- Với commit local chưa push và có mục đích sửa cách chia history, reset/rebase/amend có thể phù hợp khi hiểu tác dụng.
- Với branch release, cần tuân thủ quy trình hotfix và tagging.

Không dùng force push để xóa dấu vết bug khỏi lịch sử chính chỉ vì muốn log “đẹp”. Audit trail rất hữu ích cho incident response.

### 19.7. Reflog: lịch sử thay đổi refs cục bộ

Git reflog thường ghi những lần cập nhật HEAD/branch refs trong repository local, ví dụ:
- Commit.
- Checkout/switch.
- Reset.
- Rebase.
- Một số thao tác di chuyển ref.

Có thể xem:

~~~bash
git reflog
~~~

Nếu vô tình reset khỏi một commit còn tồn tại, reflog có thể giúp tìm ID cũ để tạo branch khôi phục. Nhưng:
- Reflog là **local**, không tự được push/share.
- Entries có thể hết hạn theo cấu hình.
- Garbage collection có thể dọn objects không còn reachable.
- Không bảo đảm cứu được mọi file chưa commit hoặc dữ liệu ngoài repository.

**Reflog là khả năng cứu hộ có giới hạn, không là backup bền vững.**

### 19.8. Stash: lưu thay đổi tạm, không thay cho commit rõ ràng

~~~bash
git stash push -m "WIP before checking release"
git stash list
~~~

Stash có thể giúp cất tạm trạng thái working tree/index theo tùy chọn, nhưng cần biết:
- Untracked/ignored files không mặc định được xử lý giống tracked files.
- Apply/pop có thể conflict.
- Có nguy cơ quên stash hoặc mất ref khi dọn.
- Không phải nơi quản lý công việc lâu dài có review/audit.

Nếu một thay đổi quan trọng, tạo **commit WIP trên branch an toàn** hoặc backup có kiểm soát có thể dễ truy nguyên hơn.

### 19.9. Rollback ứng dụng cần nhiều lớp

Giả sử deploy v2.4.1 gặp lỗi:
- Đổi image về v2.4.0 có thể trả lại code cũ.
- DB migration mới có thể không tương thích với binary cũ.
- Dữ liệu đã ghi theo schema mới có thể cần xử lý.
- Queue messages đã tạo có thể khác format.
- Cache/search projection có thể giữ state từ version mới.
- Feature flags và secrets vẫn ở trạng thái mới.

Vì vậy “git revert + deploy” không phải một rollback plan đầy đủ. Cần **compatibility, migration, data recovery và verification**.

### 19.10. Expand–migrate–contract cho schema

Một chiến lược để giảm rủi ro:
1. **Expand:** Thêm schema mới nhưng vẫn giữ tương thích với client/version cũ.
2. **Migrate:** Backfill và chuyển dần read/write logic.
3. **Verify:** Kiểm tra dữ liệu/metrics, bảo đảm consumer đã sẵn sàng.
4. **Contract:** Loại bỏ schema cũ khi chắc chắn không còn cần.

Điều này giúp binary cũ/mới có thể cùng hoạt động trong một khoảng rollout, giảm tình huống muốn rollback nhưng DB đã không tương thích.

### 19.11. Roll-forward đôi khi an toàn hơn rollback

Khi đã có dữ liệu production theo schema mới, quay binary cũ có thể nguy hiểm. Một hotfix (roll-forward) có thể phù hợp hơn nếu:
- Có thể cô lập nguyên nhân nhanh.
- Có test/mitigation cụ thể.
- Schema mới đang được consumer dùng.
- Rollback sẽ làm mất hoặc hiểu sai dữ liệu.

Không có quy tắc “rollback luôn đúng”; quyết định dựa trên **tính tương thích và rủi ro mất dữ liệu**.

## 20. Tag, release, SemVer và quản lý tương thích

### 20.1. Tag đánh dấu mốc lịch sử

~~~bash
git tag -a v2.4.1 -m "Release 2.4.1"
git show v2.4.1
~~~

Một annotated tag thường có message/metadata và tham chiếu tới object được tag. Tag giúp team nói rõ **mốc source** của release, nhưng không thay artifact digest và build record.

### 20.2. Release khác commit và tag

Một release thường gồm:
- Source commit/tag.
- Binary/container artifact.
- Version dependencies/toolchain.
- Notes: features, fixes, breaking changes.
- Migration và deployment guidance.
- Compatibility matrix.
- Known issues/rollback guidance.

Không phải mọi dự án đều tạo binary; nhưng ý tưởng release là **một bản có mục tiêu phân phối/sử dụng** với hợp đồng rõ, không chỉ một ref Git.

### 20.3. Semantic Versioning ở mức nhập môn

**Semantic Versioning (SemVer)** thường dùng dạng:

\[
MAJOR.MINOR.PATCH
\]

đối với những hệ định nghĩa một **public API** và tuân thủ quy tắc:
- **MAJOR:** Thay đổi không tương thích ngược với public API.
- **MINOR:** Thêm chức năng tương thích ngược với public API.
- **PATCH:** Sửa lỗi tương thích ngược với public API.

Ví dụ: 2.4.1 là major=2, minor=4, patch=1. Đây là ý nghĩa theo chuẩn SemVer, **không phải mọi sản phẩm dùng ba con số đều tự tuân thủ SemVer**.

### 20.4. Thế nào là public API?

Không chỉ REST endpoints:
- Library exported functions/types.
- CLI arguments/output.
- Event schemas.
- Database contracts nếu consumer phụ thuộc.
- Configuration keys.
- Behavior được tài liệu hóa.
- Protocol hoặc file format.

Nếu thay đổi một behavior mà consumer đang dựa vào, cần xác định nó có thuộc **hợp đồng public** được công bố hay không. Đặt nhãn patch cho thay đổi breaking chỉ vì ít dòng code là không đúng SemVer.

### 20.5. Major version 0 và prerelease

Theo SemVer, **0.y.z** dùng trong giai đoạn phát triển ban đầu, public API chưa được coi là ổn định theo quy ước của chuẩn.

Prerelease identifiers có thể gắn sau dấu gạch ngang, ví dụ:

~~~text
2.5.0-alpha.1
2.5.0-rc.2
2.5.0
~~~

SemVer định nghĩa quy tắc thứ tự ưu tiên cho prerelease. Không suy chỉ từ timestamp/tag name rằng hai release build thực tế có cùng semantics nếu không có quy trình.

### 20.6. SemVer và migration DB

Một API version có thể từ 2.4.0 lên 2.4.1 nhưng schema DB cũng cần migration. Một migration tăng thêm column có thể backward-compatible, nhưng loại bỏ column ngay có thể phá binary cũ dù version sản phẩm được gắn patch.

Nên tách:
- API compatibility.
- Schema compatibility.
- Data compatibility.
- Deployment compatibility.
- Message/event compatibility.

**Một số version duy nhất không tự chứng minh tất cả lớp tương thích.**

### 20.7. Changelog

Changelog có thể nhóm:
- Added.
- Changed.
- Deprecated.
- Removed.
- Fixed.
- Security.

Điểm quan trọng:
- Viết cho người sử dụng/consumer, không chỉ copy commit subjects.
- Nêu breaking changes và migration.
- Gắn issue/PR khi hữu ích.
- Tránh công khai chi tiết nhạy cảm chưa được xử lý.
- Đặt release date và artifact/tag rõ ràng.

Một commit message phục vụ developer; **release notes phục vụ người cần nâng cấp/vận hành**, hai đối tượng đọc khác nhau.

### 20.8. Rollback contract của release

Một release tốt có thể trả lời:
- Có chạy song song với version trước không?
- Migration có ngược được không?
- Có thay định dạng dữ liệu trên disk không?
- Feature flags nào mặc định bật?
- Cần backup và checkpoint nào?
- Có thể rollback chỉ bằng artifact switch không?
- Nếu cần roll-forward, đường sửa tối thiểu là gì?

Không đợi đến lúc sự cố mới xác định **schema cũ đã không đọc được dữ liệu mới**.

## 21. Từ commit tới artifact: provenance và phát hành có thể kiểm chứng

### 21.1. Tại sao commit ID chưa đủ?

Cùng một commit source C có thể được build:
- Trên JDK/Python/Node version khác.
- Với dependency mới vì chưa lock.
- Với flags khác.
- Trên architecture khác.
- Có environment variables khác.
- Có bước code generation khác.

Kết quả binary/container có thể khác nhau. Vì vậy cần **provenance chain** từ source tới artifact thực.

### 21.2. Một chuỗi bằng chứng triển khai

~~~text
Repository + full commit ID
             |
             v
Build workflow (id, parameters, toolchain)
             |
             v
Dependency lock / resolved package digests
             |
             v
Build and test results
             |
             v
Artifact immutable digest
             |
             v
Signature/attestation (nếu quy trình có)
             |
             v
Deployment event (environment/region/percent)
             |
             v
Runtime config + feature flag version
             |
             v
Request traces / incident metrics
~~~

Khi điều tra lỗi, đọc ngược từ **pod/container process đang chạy** về artifact digest rồi source commit là bằng chứng mạnh hơn việc nhìn main HEAD.

### 21.3. Artifact digest khác tag

Một container image tag như:

~~~text
learning-api:2.4.1
~~~

có thể được registry cho phép cập nhật để trỏ tới image khác, tùy policy. **Content digest** dựa trên nội dung artifact có thể xác định chính xác image manifest tương ứng theo giao thức.

Một triển khai cần tính tái lập cao nên ghi **digest**, không dựa duy nhất vào tag có thể di chuyển.

### 21.4. Build reproducibility

**Reproducible build** thường nói đến khả năng tái tạo cùng artifact theo một định nghĩa output với source và build environment/input đã cố định.

Nguồn gây khác biệt:
- Timestamp được nhúng vào binary.
- Build path.
- Random IDs.
- Unpinned dependencies.
- Thứ tự file không ổn định.
- Compiler/linker flags và version.
- Timezone/locale.
- Network downloads thay đổi.

Khả năng tái lập giúp kiểm chứng artifact nhưng **không tự chứng minh code không có lỗ hổng**.

### 21.5. Source provenance và identity

Một commit hash xác định nội dung object trong repo dưới giả định về hash/định dạng, nhưng **không chứng minh ai đã phê duyệt, ai đã build hay máy build có bị compromise**.

Có thể bổ sung:
- Ký commit/tag theo quy trình.
- Protected branches và reviews.
- CI chạy trong runner được kiểm soát.
- Artifact signing/attestations.
- Dependency SBOM.
- Audit release approvals.

Các cơ chế này phải có **trust roots, key management và verification**, không chỉ có chữ “signed” trong UI.

### 21.6. Software Bill of Materials (SBOM)

Một **SBOM** liệt kê các thành phần phần mềm/phụ thuộc theo định dạng và phạm vi xác định, giúp:
- Biết artifact chứa library nào.
- Truy vết phiên bản bị ảnh hưởng khi có advisory.
- Đánh giá license/compliance theo quy trình.
- Kết nối dependency thay đổi với sự cố.

SBOM có thể thiếu thành phần runtime/download động nếu pipeline không thu thập, nên phải hiểu **phạm vi và độ đầy đủ** của bản ghi.

### 21.7. Release provenance cần được lưu đủ lâu

Sau vài tháng, CI logs hoặc artifacts cũ có thể bị xóa theo retention. Nếu điều tra một lỗi xuất hiện lại, mất build metadata sẽ khó truy nguyên.

Cần chính sách:
- Retain release artifacts/digests và SBOM đủ theo nhu cầu.
- Lưu CI build ID và source mapping.
- Bảo vệ quyền sửa/xóa attestation.
- Có backup và cơ chế verify artifact.
- Không nhúng secrets vào logs.

**Lịch sử Git dài hạn chưa đủ nếu artifact provenance chỉ được giữ vài ngày.**

### 21.8. Truy nguyên không đồng nghĩa tin tuyệt đối

Ngay cả có signature, phải xem:
- Khóa thuộc ai?
- Có bị lộ/thu hồi không?
- Ai được quyền ký?
- Chữ ký bao trùm payload nào?
- Metadata có chống replay/tampering không?
- Chính sách build có được thực thi hay chỉ là giấy tờ?

Bằng chứng provenance mạnh khi có **chuỗi xác minh và chính sách bảo vệ nhất quán**, không chỉ xuất hiện một nhãn security.

## 22. Lịch sử mã nguồn khác lịch sử dữ liệu, schema và cấu hình

### 22.1. Những trạng thái có vòng đời độc lập

Một hệ thống thật có thể có nhiều dòng phiên bản:

~~~text
Source commit:         C241
Container artifact:    digest D721
Database schema:       migration 042
Application config:    config revision 18
Feature flags:         cache_v2 enabled for cohort B
Data state:            completion records at time T
Queue protocol:        event schema version 3
Client application:    mobile 2.3.8
~~~

Dù source commit giữ nguyên, những thành phần khác có thể thay đổi. Truy nguyên production cần **tập trạng thái liên quan**, không chỉ một hash.

### 22.2. Database migrations

Một migration có thể:
- Thêm cột/index.
- Chuyển dữ liệu từ field cũ sang field mới.
- Tạo unique constraint.
- Thay kiểu.
- Gộp/tách bảng.

Nên version hóa **mã migration** trong repo, đồng thời theo dõi **migration nào thật sự đã chạy** trên từng DB/environment.

Git history cho biết migration file đã thay đổi thế nào; **migration history table/audit** mới biết một instance DB đã áp những migration nào và tình trạng thành công ra sao.

### 22.3. Schema và dữ liệu không thể rollback như text file

Giả sử migration biến một field:

~~~text
Trước:
  completedCount = 12

Sau:
  completedLessonIds = ["L01", ..., "L12"]
~~~

Nếu dữ liệu mới đã ghi thêm L13/L14 và code cũ chỉ hiểu counter, “git revert migration source file” không tự tạo lại counter chính xác cho mọi record. Cần **kế hoạch chuyển đổi dữ liệu và tương thích**, có thể không đảo ngược đầy đủ nếu đã mất thông tin.

### 22.4. Data lineage

**Data lineage** mô tả dữ liệu kết quả được tạo từ nguồn và phép biến đổi nào. Ví dụ:

~~~text
Completion events
      |
      | deduplicate by (studentId, lessonId)
      v
Canonical completion records
      |
      | aggregate by course
      v
Progress summary
      |
      | cache with version + TTL
      v
Student dashboard
~~~

Nếu summary sai, lịch sử Git có thể giúp tìm phiên bản thuật toán aggregate, nhưng còn cần:
- Input events thực tế.
- Schema version.
- Job/queue watermark.
- Dedupe rules.
- Cache/version state.
- Thời gian chạy/reprocessing.

**Truy nguyên dữ liệu và truy nguyên mã nguồn bổ sung cho nhau.**

### 22.5. Event sourcing và audit logs

Một hệ **event-sourced** có thể lưu lịch sử các sự kiện nghiệp vụ để dựng lại trạng thái, ví dụ:
- StudentEnrolled.
- LessonCompleted.
- CertificateIssued.

Nhưng event-sourced không tự nghĩa:
- Mọi event luôn đúng.
- Không có duplicate.
- Có thể replay vô hạn.
- Dữ liệu không bao giờ cần xóa theo policy.
- Mọi read model cập nhật tức thì.

Phải định nghĩa event schema/version, idempotency, ordering, retention, quyền và reconciliation. Git không thay event store; event store không thay lịch sử code.

### 22.6. Audit không phải just logging

Audit trail cho thay đổi quyền hoặc điểm cần:
- Ai thực hiện và qua cơ chế xác thực nào.
- Tài nguyên nào bị tác động.
- Trạng thái trước/sau theo policy.
- Thời gian và request ID.
- Thao tác được chấp nhận/từ chối.
- Bằng chứng không dễ sửa và quyền truy cập phù hợp.

Một log text trên cùng máy có thể bị rotate/mất hoặc sửa bởi tài khoản có quyền. Muốn audit có giá trị cần **chính sách bảo vệ, retention và kiểm tra**, không chỉ thêm logger.info.

### 22.7. Configuration as Code và giới hạn

Infrastructure as Code hoặc config trong Git giúp review và diff một phần cấu hình. Nhưng:
- Secret thường ở secret manager riêng.
- Dynamic flags có thể thay qua dashboard.
- Tham số môi trường được inject khi deploy.
- Chính sách network/identity có thể bị thay ngoài pipeline.
- External service cấu hình ở hệ khác.

Nếu production không tuân một nguồn cấu hình có thẩm quyền, một commit IaC chưa chắc thể hiện trạng thái thực. Cần **drift detection và audit changes**.

### 22.8. Đồng hồ, phiên bản và thứ tự sự kiện

Một bản ghi có timestamp gần thời điểm bug có thể không phản ánh thứ tự nhân quả vì clock skew, queue delay hoặc replay. Để truy vết:
- Dùng event IDs và version của aggregate.
- Ghi causal/correlation IDs.
- Ghi ingest time và event time riêng nếu cần.
- Hiểu offset/watermark khi xử lý stream.
- Không dùng timestamp đơn lẻ làm duy nhất bằng chứng thứ tự trong hệ phân tán.

Đây là nối kết giữa **lịch sử thay đổi trong repository** và **nhất quán/dòng thời gian trong hệ phân tán**.

### 22.9. Trace ID và request ID

Một API call đi qua:

~~~text
Browser
  -> Gateway
    -> Progress API
      -> Database
      -> Queue
        -> Aggregation worker
          -> Cache
~~~

Nếu log của các thành phần có **trace ID/request ID** chung, điều tra có thể nối các bước. Nhưng:
- Một event async có thể chạy lâu sau request.
- Correlation ID phải được truyền và validate phù hợp.
- Không nên dùng trace ID làm authorization token.
- Log phải redacted và có retention.

Trace ID giúp liên kết chứng cứ, **không tự chứng minh bug bắt đầu từ service xuất hiện đầu tiên trong trace**.

## 23. Dependency, môi trường và tính tái lập của phiên bản

### 23.1. Git có version source, không khóa mọi phụ thuộc

Giả sử repository chứa:

~~~text
requirements.txt:
  some-library>=1.0
~~~

Hai lần cài cách nhau một tháng có thể lấy phiên bản library khác, tùy package repository và resolver. Build từ cùng commit có thể dẫn đến behavior khác.

Đây là lý do cần quản lý **dependency versions và lockfiles** theo công cụ/dự án.

### 23.2. Lockfile có ích như thế nào?

Một lockfile có thể ghi:
- Phiên bản dependency đã resolve.
- Transitive dependency graph.
- Registry/source.
- Checksums hoặc integrity metadata tùy hệ.

Nó giúp lập lại environment hơn so với chỉ range constraints, nhưng còn phụ thuộc:
- Platform/architecture.
- Runtime/toolchain version.
- Registry availability.
- Native system libraries.
- Script trong quá trình install.
- Hành vi package manager/version.

**Có lockfile không tự chứng minh build reproducible tuyệt đối**.

### 23.3. Container cũng là artifact có phiên bản

Một Dockerfile được Git quản lý, nhưng nếu FROM một tag có thể đổi hoặc download package không pin, build sau có thể khác.

Nên:
- Dùng base image digest nếu policy yêu cầu.
- Khóa dependency.
- Ghi build toolchain.
- Hạn chế network downloads không xác định.
- Test trên image thực sẽ deploy.
- Ghi image digest vào deployment record.

### 23.4. Khi cùng commit nhưng test khác kết quả

Giả sử commit C pass ở laptop nhưng fail trên CI:
- Version runtime khác?
- Locale/timezone?
- Filesystem case-sensitive?
- Line endings?
- Parallelism/scheduler?
- Database driver?
- Dependency transitive?
- Seeded randomness?
- External service responses?

Cần tạo **environment matrix** và thu thập đủ thông tin để so sánh, không kết luận ngay “Git làm mất code”.

### 23.5. Data fixtures và seed

Nếu test tiến độ phụ thuộc dữ liệu:
- Học viên U42.
- Khóa C7.
- Danh sách bài L01..L20.
- Completion events.
- Feature flags.

Những fixture đó phải được tạo bằng script hoặc định dạng versioned phù hợp, có xác định **kết quả kỳ vọng**. Không copy raw production dump có dữ liệu cá nhân lên máy developer chỉ để tái hiện nhanh.

### 23.6. Build cache là một nguồn sai biệt

CI có thể cache dependency hoặc compile output để tăng tốc. Nếu cache key không phản ánh input quan trọng, một build có thể dùng output cũ.

Với sự cố khó tái hiện, thử **clean build có kiểm soát**, đối chiếu artifact digest và cache metadata. Không coi clean build luôn là giải pháp; cần tìm cơ chế để sửa cache key/invalidations.

### 23.7. Reproducible tests và kiểm thử lỗi môi trường

Một test phụ thuộc clock thật:

~~~python
def is_expired(expires_at):
    return current_time() > expires_at
~~~

có thể fail gần ranh giới thời gian. Tốt hơn là inject clock:

~~~python
def is_expired(expires_at, now):
    return now > expires_at
~~~

Test có thể dùng một now cố định để xác minh biên. Nguyên lý tương tự với random, network và filesystem: **tách dependency không ổn định để tạo thí nghiệm có thể tái lập**.

### 23.8. Software supply chain và cập nhật dependency

Một dependency update nhỏ có thể:
- Sửa lỗ hổng bảo mật.
- Đổi API/behavior.
- Thêm dependency transitive.
- Tăng kích thước binary.
- Tạo regression do incompatibility.

Cần review lockfile diff, changelog liên quan, security advisories và test. **Tìm nguyên nhân qua lịch sử phải xét cả thay đổi dependency**, không chỉ source trong src/.

## 24. Bảo mật và quản trị lịch sử phiên bản

### 24.1. Git giữ lịch sử: secret bị commit có thể còn mãi trong clone

Nếu một developer vô tình commit API token, xóa token trong commit sau **không xóa mọi bản sao cũ** khỏi Git history. Commit cũ có thể vẫn reachable qua tag, branch, pull request refs hoặc clone của người khác.

Phản ứng cần:
1. **Thu hồi/rotate secret** tại hệ cấp quyền.
2. Kiểm tra phạm vi lộ và audit sử dụng.
3. Ngăn lộ thêm bằng secret scanning.
4. Cân nhắc rewrite/purge history theo quy trình phối hợp khi cần.
5. Kiểm tra các bản sao/cache/CI logs theo phạm vi.
6. Ghi incident phù hợp mà không chép secret vào báo cáo.

Rewrite history **không thay thế revoke**, vì không thể đảm bảo mọi bản sao đã xóa secret.

### 24.2. Gitignore không phải cơ chế xóa lịch sử

Thêm .env vào .gitignore có thể ngăn Git theo dõi file mới chưa tracked theo pattern, nhưng:
- Một file .env đã được track tiếp tục được track cho tới khi thay đổi index.
- Nội dung cũ vẫn tồn tại trong commit history.
- File có thể đã bị copy sang CI logs/artifacts.
- Secret đã lộ vẫn phải rotate.

Hệ thống bảo vệ secrets cần quy trình **lưu trữ, phát hành, thu hồi và phân quyền**, không chỉ .gitignore.

### 24.3. Least privilege với repository

Một repository có thể chứa business logic quan trọng và infrastructure manifests. Quyền phù hợp:
- Người đọc nguồn có thể không được push.
- Người push feature không tự sửa main.
- Thay đổi production/release cần review.
- CI token chỉ có scope cần thiết.
- Branch protection và release tag policy được thực thi.
- Access logs/approval được giữ theo yêu cầu.

**Git cho phép ghi objects nhưng quyền trên server quyết định ai có thể cập nhật refs** theo workflow.

### 24.4. Signed commits, tags và kiểm tra chữ ký

Ký commit/tag có thể tăng khả năng xác minh rằng một đối tượng được ký bởi khóa nhất định. Tuy nhiên:
- Key phải được quản lý và xác thực chủ sở hữu.
- Chữ ký không chứng minh logic đúng.
- Một khóa bị lộ có thể ký thay.
- Review/CI/authorization vẫn cần thiết.
- Quy trình verify ở phía nhận phải thực sự kiểm tra chữ ký và trust policy.

Một nhãn “Verified” từ hosting cần được hiểu theo **chính sách xác thực của nền tảng đó**, không là kết luận về an toàn mã nguồn.

### 24.5. Dependency confusion và nguồn package

Nếu build tải package từ nguồn không được kiểm soát, một tên dependency có thể bị resolve sang artifact không mong muốn theo cấu hình registry. Cần:
- Khai báo nguồn/registry rõ.
- Pin versions và integrity metadata.
- Dùng registry mirror/private policy khi phù hợp.
- Giới hạn quyền của build scripts.
- Giám sát dependency updates và provenance.

Git giúp ghi input, nhưng **không tự kiểm soát mọi artifact ngoài mạng** được build tải về.

### 24.6. License và lịch sử nguồn gốc

Khi copy code từ dự án khác:
- Xác định license và điều kiện phân phối.
- Lưu attribution khi cần.
- Không cố xóa lịch sử tác giả để che nguồn gốc.
- Kiểm tra quyền sử dụng đoạn mã/binary.
- Theo dõi dependency license qua SBOM.

Truy nguyên nguồn gốc không chỉ phục vụ debug; nó còn hỗ trợ **quản trị, bảo mật và tuân thủ**.

### 24.7. Lịch sử có dữ liệu cá nhân

Tên tác giả và email trong Git metadata có thể là dữ liệu cá nhân. Một tổ chức cần policy phù hợp về:
- Email dùng khi commit.
- Repository access.
- Retention và export.
- Việc di chuyển repository ra ngoài.
- Trích dẫn log trong báo cáo.
- Yêu cầu pháp lý/nhân sự áp dụng.

Không tự dán toàn bộ git log kèm email vào báo cáo công khai nếu không cần thiết.

### 24.8. Supply-chain incident không luôn có commit gây lỗi trong repo chính

Một dependency bị thay đổi hoặc một build runner bị compromise có thể tạo artifact không mong muốn dù source commit trong repo chính không đổi. Vì thế root cause có thể nằm ở:
- Package release.
- Registry.
- Build environment.
- Artifact signing/verification.
- CI secret scope.
- Deployment credential.

Đây là lý do cần **artifact provenance và bảo vệ pipeline** bên cạnh Git history.

### 24.9. Force push có thể làm mất truy vết

Nếu cho phép rewrite branch chính:
- Refs bị thay đổi.
- PR review refs và các local clones có thể diverge.
- Một commit từng được deploy có thể không còn trên lịch sử main.
- Incident investigator khó lần từ artifact về source nếu thiếu record.

Bảo vệ main/release tags và giữ immutable artifact references giúp tránh trường hợp **hợp thức hóa lịch sử sau khi đã triển khai**.

### 24.10. Bảo mật repo là quá trình nhiều lớp

Một quy trình tối thiểu có thể kết hợp:
- Branch protection.
- Required reviews/checks.
- Secret scanning.
- Dependency scanning.
- Least-privilege CI tokens.
- Signed release artifacts.
- Backup/retention.
- Audit và incident response.
- Reproducible build/tracing.

**Không một cơ chế riêng lẻ chứng minh toàn bộ chuỗi phát triển an toàn**.

## 25. Một quy trình làm việc nhóm có khả năng truy nguyên

### 25.1. Một yêu cầu mới đi từ đâu?

Ví dụ yêu cầu:

> “Khi học viên hoàn thành một bài, hệ thống phải hiển thị tiến độ mới ngay trong cùng phiên, kể cả khi người dùng nhấn nút lại.”

Nhóm cần tạo:
1. Requirement/issue có tiêu chí chấp nhận rõ.
2. Thiết kế API/consistency và ràng buộc duy nhất.
3. Branch thay đổi.
4. Test fail trên code cũ.
5. Thay đổi code/migration.
6. PR với bằng chứng test.
7. CI/review.
8. Merge/release.
9. Canary/monitoring.
10. Liên kết từ issue tới artifact và deploy.

Một chuỗi liên kết như vậy giúp về sau trả lời **không chỉ dòng code nào đổi**, mà còn **vì sao, đã kiểm tra thế nào và được đưa ra khi nào**.

### 25.2. Tiêu chí chấp nhận có thể kiểm thử

Không nên chỉ viết:
~~~text
Progress should work better.
~~~

Tốt hơn:

~~~text
Given learner U42 has completed L01..L12
When U42 submits completion for L13 twice with same intention
Then exactly one completion for (U42,L13) exists
And the read-after-write progress summary for U42 returns 13
And cross-user progress remains inaccessible
~~~

Các câu Given/When/Then không tự là ngôn ngữ thực thi, nhưng giúp biến requirement thành **hành vi có thể kiểm chứng**.

### 25.3. Thay đổi nhỏ, độc lập và có chiến lược migration

Một sequence có thể:
- Commit A: Add unique constraint và test.
- Commit B: Dedupe completion writes.
- Commit C: Versioned progress summary.
- Commit D: UI handles pending/read-your-writes.

Nhưng mỗi commit hoặc ít nhất mỗi merge candidate phải giữ trạng thái phù hợp với quy trình build/deploy. Nếu constraint cần backfill trước, không nên áp dụng tùy tiện trước khi dữ liệu cũ được dọn.

### 25.4. Tránh vô tình gộp sửa lỗi với thay đổi không liên quan

Một hotfix yêu cầu xử lý retry không nên kèm:
- Nâng toàn bộ dependency không cần thiết.
- Refactor UI mới.
- Đổi tên 50 package.
- Sửa mọi formatter warnings.
- Thêm feature gợi ý khóa học.

Không phải mọi thay đổi lớn đều sai, nhưng **độ rộng change set làm tăng số giả thuyết khi xảy ra regression**.

### 25.5. Ownership và review không chỉ theo người viết

Một thay đổi có thể cần review từ:
- Người phụ trách API contract.
- Người phụ trách database migration.
- Người phụ trách bảo mật/phân quyền.
- Người phụ trách vận hành rollout.
- Người hiểu người dùng và nghiệp vụ.

Một code owner chính giúp xác định tuyến review, nhưng **nhiều chuyên môn khác nhau có thể cùng cần thiết**.

### 25.6. Feature flags giúp tách phát hành mã và kích hoạt

Một thay đổi có thể đã deploy nhưng chưa bật:
~~~text
Code release: v2.4.1 deployed
Flag: progress_cache_v2 = off

Later:
Flag: progress_cache_v2 = on for 5% learners
~~~

Nếu lỗi chỉ xuất hiện sau khi bật flag, việc xem code commit time là chưa đủ. Cần **versioned flag config/audit và cohort mapping**. Feature flag không là bản thay thế cho rollback data/schema.

### 25.7. Truy vết thay đổi yêu cầu tương thích lịch sử

Nếu project liên tục squash/rebase/force-push:
- PR ID phải còn liên kết tới commit kết quả.
- CI phải test đúng merge candidate.
- Release tag/manifest phải lưu artifact ID.
- Incident tooling phải truy được bản deployed dù main đã thay đổi.

Không nhất thiết phải cấm mọi squash hoặc rebase. Cần **bảo tồn chuỗi chứng cứ mà tổ chức thực sự cần**.

### 25.8. Postmortem cập nhật quy trình

Giả sử incident cho thấy thiếu kiểm thử read-after-write:
- Thêm contract test vào CI.
- Thêm checklist bắt buộc khi sửa cache.
- Cập nhật monitoring lag.
- Đặt metric cho rollout.
- Tạo remediation ticket có owner và deadline theo quy trình.
- Theo dõi completion chứ không chỉ ghi ticket.

Giá trị của postmortem là **học và giảm rủi ro hệ thống**, không phải chỉ lưu một file kể lại sự cố.

## 26. Case study xuyên suốt: tiến độ học bị đếm sai sau một release

### 26.1. Bối cảnh giả định

Một nền tảng có:
- Progress API.
- Database chứa bảng lesson_completions.
- Summary cache theo student/course.
- Background worker nhận sự kiện CompletionRecorded.
- Frontend hiển thị completedCount.

Người học U42 hoàn thành L13. API trả thành công, nhưng trang vẫn hiển thị 12/20.

### 26.2. Lịch sử thay đổi liên quan

Giả sử lịch sử:

~~~text
C100  feat(progress): initial completion endpoint
C101  test(progress): initial happy path
C102  refactor(progress): introduce summary repository
C103  feat(cache): add progress summary caching
C104  feat(event): invalidate summary after completion
C105  feat(queue): process invalidation asynchronously
C106  fix(progress): handle duplicate completion requests
~~~

Các commit IDs chỉ là **mốc giả định**, không đại diện repository thật. Ghi nhớ: bản đang chạy có thể chỉ tới C105 dù main đã tới C106.

### 26.3. Bước 1 — Xác định artifact thực chạy

Từ deployment record:
- Region A chạy image digest D105 được build từ C105.
- Region B chạy D104.
- Feature flag async_invalidation bật ở A.
- Migration progress_cache_schema_v2 đã chạy.

Đây là thông tin quan trọng: cùng API endpoint nhưng **hai region không đồng nhất phiên bản** trong giai đoạn rollout.

### 26.4. Bước 2 — Xác định điểm khác nhau

Phép đối chứng:
- Cùng dữ liệu test, gọi POST rồi GET ở region B: tiến độ cập nhật ngay.
- Ở region A: GET ngay trả cũ, sau khoảng 30 giây cập nhật.
- Đọc DB authoritative sau POST: completion L13 đã tồn tại đúng một bản ghi.
- Queue lag ở A tăng bất thường trong cùng thời gian.

Những dữ kiện này làm mạnh giả thuyết **summary cache/invalidation lag** và làm yếu giả thuyết DB không lưu completion. Nhưng cần kiểm tra tiếp.

### 26.5. Bước 3 — Đọc diff giữa hai bản

~~~bash
git diff C104 C105 -- src/progress/
git show C105
~~~

Giả sử C105 chuyển invalidation từ synchronous call sang queue:

~~~text
Before:
  commit_completion()
  invalidate_progress_cache()

After:
  commit_completion()
  enqueue_cache_invalidation()
~~~

Sự thay đổi có thể ảnh hưởng yêu cầu **read-your-writes**, nhưng ta chưa biết worker có xử lý ngay không hoặc API có kiểm tra version không.

### 26.6. Bước 4 — Kiểm tra contract và event worker

Contract API được công bố trước đó:
- Sau response HTTP 200, GET progress trong cùng session phải thấy completion mới.
- Dashboard quản trị có thể eventual.

Worker queue:
- Một số event phiên bản 2 bị consumer cũ từ chối.
- Dead-letter queue tăng.
- Không có cache version guard.
- GET ở region A đọc cache value cũ.

Đây là chuỗi cơ chế có khả năng giải thích symptom.

### 26.7. Bước 5 — Tái hiện có kiểm soát

Trên staging:
1. Nạp dữ liệu U42/C7/L13 bằng fixture.
2. Chạy C104, test read-after-write pass.
3. Chạy C105 với async_invalidation=on, delay worker có chủ đích.
4. Test đọc ngay fail.
5. Cho worker bắt kịp, test đọc sau 30 giây pass.
6. Chạy test lại với một phương án sửa version guard, đọc ngay pass theo hợp đồng.

Chú ý test phải ghi cả **response commit, cache version và trạng thái DB**, không chỉ HTTP status.

### 26.8. Bước 6 — Bisect nếu phạm vi commit chưa rõ

Nếu chưa biết C105:
- Chọn C104 là good và C106 hoặc một commit đã tái hiện là bad **sau khi kiểm tra đúng behavior**.
- Dùng regression test để bisect.
- Nếu test không chạy được ở một commit do migration, mark skip phù hợp.
- Khi bisect xác định C105 là first bad theo predicate, mở patch và phân tích.

**Một bisect result chỉ hỗ trợ kết luận về biến đổi của predicate**, không tự cho biết tại sao queue bị backlog hoặc vì sao contract bị bỏ quên.

### 26.9. Bước 7 — Giảm ảnh hưởng

Có thể cân nhắc:
- Tắt flag async_invalidation nếu đường đồng bộ cũ còn tương thích.
- Route GET progress qua nguồn đủ mới theo contract.
- Thêm version check và fallback khi cache cũ.
- Sửa consumer để xử lý event schema.
- Giới hạn backlog/khôi phục queue.
- Roll-forward hotfix hoặc rollback artifact nếu schema tương thích.

Trước khi chọn phải kiểm tra **rủi ro DB migration, traffic và dữ liệu đã ghi**. Chỉ xóa cache có thể tạm giảm symptom nhưng không sửa nguyên nhân nếu invalidation tiếp tục lỗi.

### 26.10. Bước 8 — Bản sửa và regression tests

Một giải pháp giả định:
- Write path trả progress version sau commit.
- GET của cùng session yêu cầu version không cũ hơn giá trị vừa ghi; nếu cache chưa đủ mới, đọc nguồn có thẩm quyền hoặc trả trạng thái chờ theo contract.
- Event consumer xử lý version tương thích và idempotent.
- Có alert cho queue/projection lag.

Tests:
- Read-after-write trong cùng session.
- Duplicate completion retry.
- Queue event delayed/out-of-order.
- Cache miss/stale.
- Cross-tenant authorization.
- Migration compatibility với hai version API.

### 26.11. Bước 9 — Truy vết release và rollback

Hotfix được merge qua PR, CI chạy trên merge candidate, build artifact digest D107, canary ở A rồi mở rộng. Deployment record nối:
- Issue.
- PR.
- Fix commit.
- Release tag.
- Image digest.
- Feature flag revision.
- Migration status.
- Monitoring result.

Nếu lỗi tái phát sau ba tháng, có thể **đi từ metric/trace của pod về đúng source và lý do sửa**.

### 26.12. Bước 10 — Postmortem không đổ lỗi

Một kết luận có thể viết:

~~~text
Impact:
  Khoảng 8% GET progress trong giai đoạn canary tại vùng A
  trả summary cũ sau completion thành công.

Trigger:
  async_invalidation enabled cho cohort A.

Mechanism:
  Consumer không xử lý một số event schema mới;
  read path không kiểm tra cache version.

Contributing factors:
  Contract test chỉ kiểm tra read-after-write với worker chạy ngay.
  Alert queue lag chưa được cấu hình.
  Rollout dùng cohort có dữ liệu phức tạp hơn staging.

Remediation:
  Version-aware reads; consumer compatibility;
  delayed-event regression tests; queue lag alerts;
  rollout guardrail và tài liệu consistency SLO.

Verification:
  Reproducer fail trước fix, pass sau fix;
  P95 và stale-read metrics trở lại ngưỡng mục tiêu.
~~~

Các con số là ví dụ giả định, không phải báo cáo sự cố đã xảy ra. Cấu trúc tập trung **cơ chế, bằng chứng và cải tiến**.

### 26.13. Điểm rút ra

- Git diff giúp tìm **thay đổi code**.
- CI/tests giúp chứng minh **behavior trong môi trường kiểm soát**.
- Deployment/audit cho biết **thay đổi nào thực sự chạy và lúc nào**.
- Logs/metrics cho biết **cơ chế runtime**.
- DB/queue/cache state cho biết **dữ liệu nào đã được đọc/ghi**.
- Postmortem nối các bằng chứng thành **giả thuyết nhân quả có thể kiểm tra**.

Kết luận tốt nhất không phải “commit C105 có lỗi” mà là **“việc chuyển invalidation sang async làm vi phạm hợp đồng read-your-writes vì consumer lag không được xử lý và read path thiếu kiểm tra version”**.

## 27. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách hiểu đúng |
| --- | --- | --- |
| “Git chỉ là nơi backup code” | Git còn tổ chức lịch sử và cộng tác | Dùng commit DAG, diff, review, refs |
| “Git lưu mọi lần sửa trong editor” | Chỉ thay đổi được ghi vào commit/stash theo thao tác | Lịch sử không bao phủ mọi hành động |
| “Working tree và index luôn giống nhau” | File có thể đã sửa nhưng chưa stage | Xem status, diff và diff --staged |
| “git commit tự lấy mọi file đang sửa” | Commit thường lấy snapshot index | Stage có chọn lọc |
| “Untracked file luôn hiện trong git diff” | Diff thường chỉ xét tracked content | Xem git status và add phù hợp |
| “Một commit là bản copy thư mục vật lý” | Git dùng objects và tree references | Phân biệt model logic với storage |
| “Git chỉ lưu patch” | Mô hình commit trỏ tới tree snapshot | Hiểu snapshot/content addressing |
| “Hash chứng minh ai đã viết code” | Hash xác định nội dung object, không xác thực identity | Kết hợp signature/provenance/review |
| “Git chỉ dùng SHA-1 mãi mãi” | Có hỗ trợ object format SHA-256 | Xem repository configuration |
| “Branch là một thư mục khác” | Branch thường là ref trỏ commit | Mô hình nhánh theo graph |
| “Tag và branch là như nhau” | Tag thường là mốc release, branch di chuyển khi commit | Dùng đúng refs/policy |
| “HEAD luôn là tên một branch” | Có detached HEAD | Hiểu direct vs symbolic ref |
| “Clone luôn chứa mọi lịch sử” | Có shallow/partial clone | Kiểm tra history coverage |
| “Remote-tracking ref luôn mới nhất” | Chỉ phản ánh lần fetch gần đây | Fetch/verify trước quyết định |
| “git pull chỉ download file” | Có thể fetch rồi merge/rebase | Hiểu integration strategy |
| “Push thành công đồng nghĩa code đã release” | Merge/push/deploy là các sự kiện khác nhau | Lưu deployment mapping |
| “Merge không conflict nghĩa không có bug” | Semantic conflict vẫn có thể xảy ra | Chạy integration tests |
| “Merge luôn tạo commit mới” | Có fast-forward | Hiểu topology và policy |
| “Rebase không đổi commit ID” | Replay tạo commit mới | Tránh rewrite shared history tùy tiện |
| “Squash giữ toàn bộ topology ở main” | Thường gộp thành commit mới | Lưu liên kết PR/original commits |
| “Cherry-pick di chuyển commit gốc” | Thường tạo commit mới trên branch đích | Theo dõi source commit |
| “Amend là sửa object cũ tại chỗ” | Tạo commit mới | Thận trọng với published commit |
| “Force-with-lease an toàn tuyệt đối” | Phụ thuộc expected ref và workflow | Phối hợp và bảo vệ shared refs |
| “Conflict markers xóa hết thì logic đúng” | Text resolution có thể sai semantics | Test và review result |
| “Formatter sửa nhiều dòng là nguyên nhân lỗi” | Số dòng không đo mức tác động | Xem behavior, dependencies |
| “Commit mới nhất gây lỗi mới nhất” | Có config/data/deploy/feature flag | Dựng timeline, tái hiện |
| “Commit timestamp bằng deployment time” | Build/canary/flag có thể diễn ra sau | Ghi artifact/deployment event |
| “git blame xác định người có lỗi” | Dòng có thể được di chuyển/format, bug do điều kiện khác | Blame là manh mối, không là phán quyết |
| “Blame main HEAD là đúng cho lỗi trên release cũ” | Hai phiên bản có thể khác | Dùng deployed commit |
| “git bisect luôn tìm root cause” | Tìm commit thay đổi predicate dưới giả định | Phân tích mechanism sau bisect |
| “Bisect dùng được với test ngẫu nhiên” | Flaky tests làm đánh dấu sai | Stabilize predicate, repeat/skip |
| “Mọi commit cũ đều build được hôm nay” | Dependency/toolchain có thể đã mất | Reproducible environment/skip |
| “Good/bad của bisect là tất cả tiêu chí chất lượng” | Predicate là một behavior cụ thể | Định nghĩa thật rõ |
| “Bug xuất hiện là chỉ có một commit sai” | Có latent bug + config/traffic | Điều tra nhiều điều kiện |
| “git revert xóa commit gốc” | Revert tạo commit mới đảo effect | Bảo tồn audit trail |
| “git reset --hard chỉ dọn branch” | Có thể mất thay đổi chưa commit | Hiểu scope và sao lưu |
| “restore --staged giống restore thường” | Một thao tác thay index, một thao tác thay working tree theo default | Xác nhận đối tượng được sửa |
| “reflog là backup vĩnh viễn” | Local, có expiration và GC | Dùng recovery có giới hạn |
| “Stash là nơi lưu công việc lâu dài” | Có thể conflict/quên/expire | Dùng branch/commit có chủ đích |
| “Rollback code đảo mọi DB changes” | Dữ liệu/migration có thể không tương thích | Có rollback/roll-forward plan |
| “Tag name bảo đảm artifact bất biến” | Tag/ref có thể di chuyển nếu policy cho phép | Lưu digest và bảo vệ refs |
| “Một commit = một release = một deployment” | Nhiều build/environments/flags có thể khác | Lưu mapping xuyên các tầng |
| “SemVer patch nghĩa không thể có migration” | Cần xét compatibility contract | Tách API/schema/data/deploy |
| “SemVer là đặt ba số bất kỳ” | Có quy tắc theo public API | Áp dụng đúng major/minor/patch |
| “CI xanh chứng minh không có lỗi” | Test có coverage hữu hạn | Review, observability, canary |
| “PR diff chứa tất cả lý do quyết định” | Review/ADR/issue có thông tin ngoài Git | Giữ links và retention |
| “Dependency lock bảo đảm mọi máy build giống hệt” | Còn toolchain, OS, source và timestamp | Xây reproducibility policy |
| “Image tag luôn chỉ một artifact” | Tag có thể bị đổi mapping | Ghi immutable digest |
| “Hash commit là bảo đảm supply-chain secure” | Build runner/dependency có thể bị compromise | Provenance/signature/CI isolation |
| “.gitignore xóa secret đã commit” | Lịch sử và clone còn giữ | Revoke/rotate và xử lý history |
| “Rewrite Git history thu hồi được secret” | Secret có thể đã bị copy ra ngoài | Rotate secret tại nguồn quyền |
| “Đã có replica là có backup” | Xóa nhầm có thể lan sang replica | Backup và thử restore |
| “Git history lưu được DB transaction history” | Đây là hai dòng phiên bản khác nhau | Migration/audit/event logs riêng |
| “Log timestamp luôn cho biết causal order” | Clock skew, queue delay và replay | Dùng request IDs/versions |
| “Tương quan thời gian đủ chứng minh nguyên nhân” | Nhiều thay đổi đồng thời | Đối chứng và phản chứng |
| “Restart làm hết lỗi chứng minh do RAM” | Restart có thể reset cache/connection/routing | Thu thập thêm bằng chứng |
| “Khôi phục thành công thì không cần postmortem” | Có thể còn latent causes và missing detection | Sửa nguyên nhân và guardrails |
| “Nguyên nhân gốc luôn là người sửa code” | Bug thường là hệ quả nhiều điều kiện | Blameless, evidence-based RCA |
| “Mọi lỗi đều có thể khép lại với một nguyên nhân chắc chắn” | Có thể thiếu log/artifact/test | Ghi mức độ chắc chắn |

### 27.1. Nhìn chữ “đã lưu”, “đã phát hành”, “đã triển khai” cho đúng

Ba phát biểu sau không tương đương:

~~~text
Commit đã được tạo ở local.
Commit đã được merge vào main.
Artifact chứa commit đã được deploy tới production.
~~~

Thậm chí câu cuối vẫn cần biết **vùng/cohort/feature flag/config**. Những khái niệm khác nhau này là nguồn gốc của rất nhiều kết luận sai khi debug.

### 27.2. Không biến lịch sử thành bằng chứng một chiều

Một commit nghi vấn chỉ tạo giả thuyết. Cần:
- Có test trước/sau.
- Biết môi trường.
- Biết dữ liệu đầu vào.
- Biết deployment artifact.
- Kiểm tra các nguyên nhân khác.
- Ghi điều chưa chứng minh.

**Truy nguyên kỹ thuật là một quá trình kiểm chứng giả thuyết, không phải cuộc thi tìm hash nhanh nhất.**

## 28. Checklist truy nguyên thay đổi và điều tra sự cố

### 28.1. Trước khi sửa code

- [ ] Đã ghi symptom, tác động và điều kiện tái hiện?
- [ ] Đã xác định release, artifact digest và source commit đang chạy?
- [ ] Đã kiểm tra working tree trước khi thao tác Git?
- [ ] Đã nắm status/ref/branch hiện tại?
- [ ] Đã phân biệt lỗi dữ liệu, API, cache, DB, network hay config?
- [ ] Đã ghi request/trace IDs có thể liên kết với log?
- [ ] Đã xác định dữ liệu/tenant/phiên bản bị ảnh hưởng?
- [ ] Đã tránh dùng dữ liệu cá nhân thật trong test không cần thiết?

### 28.2. Khi xem lịch sử

- [ ] Đã dùng log/diff để xem phạm vi thay đổi thực tế?
- [ ] Đã tìm theo path, message hoặc pickaxe theo giả thuyết?
- [ ] Đã xem merge base và branch topology?
- [ ] Đã kiểm tra PR/ADR/issue cùng test liên quan?
- [ ] Đã xem dependency/lockfile và config changes?
- [ ] Đã dùng blame trên đúng deployed commit nếu cần?
- [ ] Đã biết có squash/rebase/cherry-pick làm đổi commit IDs không?
- [ ] Đã kiểm tra history đủ sâu, không phải shallow clone thiếu phạm vi?

### 28.3. Khi tạo reproducer

- [ ] Có baseline good và bad đã xác minh?
- [ ] Predicate pass/fail rõ ràng?
- [ ] Test data và environment có thể tái lập?
- [ ] Có khóa dependency/runtime và kiểm soát clock/randomness khi cần?
- [ ] Test fail trên version có lỗi, pass trên version sửa?
- [ ] Nếu flaky, có chạy nhiều lần và ghi xác suất?
- [ ] Có transaction/concurrency cases phù hợp?
- [ ] Có phân biệt lỗi build cũ với behavior đang điều tra?

### 28.4. Khi dùng bisect hoặc thao tác lịch sử

- [ ] Working tree sạch hoặc công việc chưa lưu đã được bảo vệ?
- [ ] Đã xác định bad/good commits?
- [ ] Có hiểu revert/reset/restore/rebase khác nhau không?
- [ ] Đã tránh rewrite shared branch?
- [ ] Có gọi bisect reset sau khi hoàn tất?
- [ ] Có biết skip khi không kiểm chứng được một commit?
- [ ] Có ghi commit nghi vấn cùng bằng chứng, không kết luận vội?
- [ ] Có tránh force push ngoài quy trình team?

### 28.5. Khi giảm ảnh hưởng production

- [ ] Đã xác định tác động của rollback binary tới DB/schema?
- [ ] Có feature flag/canary/traffic routing an toàn?
- [ ] Có nguy cơ ghi trùng hoặc mất dữ liệu do retry?
- [ ] Có cách kiểm tra quyền và dữ liệu private sau mitigation?
- [ ] Có sao lưu và khả năng phục hồi nếu migration gây hỏng?
- [ ] Có metric để xác nhận symptom giảm đúng không?
- [ ] Có cần cleanup/reconcile dữ liệu đã sai?
- [ ] Có communication plan theo severity?

### 28.6. Khi phát hành bản sửa

- [ ] Regression test được bổ sung?
- [ ] PR có giải thích mechanism và trade-off?
- [ ] Required CI/review chạy trên đúng candidate?
- [ ] Source commit, build ID, artifact digest được ghi?
- [ ] Có changelog/release notes cho người sử dụng?
- [ ] Có migration/compatibility/rollback plan?
- [ ] Có cảnh báo và dashboard cho cơ chế lỗi?
- [ ] Có audit release/approval khi thuộc yêu cầu tổ chức?

### 28.7. Khi viết postmortem

- [ ] Có tách symptom, trigger, direct mechanism và systemic causes?
- [ ] Dòng thời gian có nguồn và timezone rõ?
- [ ] Có nêu rõ các giả thuyết đã loại trừ?
- [ ] Có mô tả điều gì chưa chắc chắn?
- [ ] Không quy kết lỗi cá nhân thiếu bằng chứng?
- [ ] Action items có owner, tiêu chí thành công và ưu tiên?
- [ ] Có xem lại test, rollout và monitoring?
- [ ] Có giữ retention phù hợp cho logs và artifact evidence?

### 28.8. Quy trình quyết định đơn giản

~~~text
Có một regression mới?
        |
        v
Xác định artifact/env và symptom
        |
        v
Có test tái hiện tin cậy?
     /              \
    Có              Không
     |                |
     v                v
Chọn good/bad       Thu thập log,
baseline            data, config,
     |              tạo reproducer
     v                |
Xem diff/log         |
và bisect nếu hợp     |
     |                |
     +-------+--------+
             |
             v
    Kiểm tra cơ chế bằng đối chứng
             |
             v
    Mitigate/rollback/roll-forward
             |
             v
    Regression tests + provenance
             |
             v
    Postmortem và ngăn tái diễn
~~~

Một nhánh điều tra có thể quay lại bước thu thập chứng cứ nhiều lần. **Không bắt buộc dùng bisect cho mọi sự cố** nếu nguyên nhân đã xác định bằng dữ liệu/metrics khác.

## 29. Bài tập thực hành và hướng giải

### Bài tập 1 — Phân biệt ba vùng của Git

Bạn sửa src/progress.py, chạy git add src/progress.py, rồi lại sửa thêm một dòng nhưng chưa chạy git add lần hai. Nếu commit ngay, thay đổi nào được lưu?

**Hướng giải:** Commit thường lấy snapshot của **index/staging area**. Phần đã stage từ lần git add trước có trong commit, còn dòng mới chưa stage nằm trong working tree và thường **không có trong commit**. Dùng git diff để xem phần chưa stage và git diff --staged để xem phần sắp commit.

### Bài tập 2 — Trạng thái untracked

Bạn tạo file tests/test_retry.py nhưng git diff không hiển thị nó. File đã bị mất chưa?

**Đáp án:** Chưa thể kết luận. Tệp mới **untracked** có thể hiện trong git status nhưng không có trong git diff giữa tracked working tree và index. Kiểm tra status và chỉ git add khi file thực sự nên đưa vào commit. Không dùng reset --hard hay xóa file chỉ vì diff không hiện.

### Bài tập 3 — Tìm commit của một thay đổi

Bạn cần biết commit nào đã thêm identifier completedCount. Lệnh nào là điểm bắt đầu phù hợp?

**Hướng giải:** Có thể dùng:

~~~bash
git log -S"completedCount" --oneline
git log -p -- src/progress.py
~~~

-S tìm commit làm thay đổi số lần xuất hiện chuỗi theo quy tắc Git; kiểm tra patch/PR khi có kết quả. Nếu chỉ thay biểu thức mà số lần xuất hiện giữ nguyên, cân nhắc -G hoặc log theo path.

### Bài tập 4 — Branch và commit DAG

Cho sơ đồ:

~~~text
A --- B --- C           main
       \
        D --- E         feature
~~~

Hãy nêu merge base gần nhất của main và feature trong sơ đồ và số parent của một merge commit thông thường khi hợp nhất E vào C.

**Đáp án:** Merge base là **B**; merge commit M thông thường có **hai parent** chỉ tới C và E. Nhưng nếu branch main chưa tiến từ B và Git có thể fast-forward thì không cần merge commit mới; sơ đồ hiện tại cả hai đã phát triển nên không phải trường hợp fast-forward đơn giản.

### Bài tập 5 — Fast-forward

Lịch sử chỉ có A—B ở main và feature A—B—C—D. Nếu main chưa có thay đổi khác, có thể fast-forward tới D không?

**Đáp án:** Có, nếu D là descendant của B và policy/lệnh cho phép fast-forward. Ref main di chuyển tới D, không bắt buộc tạo merge commit. Điều này **không làm mất** C/D; chúng nằm trong lịch sử main sau khi ref di chuyển.

### Bài tập 6 — Merge conflict nhưng không có bug?

Hai branch sửa hai file khác nhau. Git tự merge và trả thành công. Có thể bỏ qua CI và review không?

**Đáp án:** Không. Có thể có **semantic conflict**: branch A đổi API, branch B gọi API cũ. Merge không conflict chỉ nói engine ghép được snapshots; cần integration tests và review behavior.

### Bài tập 7 — Rebase có làm đổi commit ID?

Feature có commits E/F tách từ B. Main đã tới D. Rebase feature lên D tạo E'/F'. Các commit IDs E/F có còn là IDs của E'/F' không?

**Đáp án:** Thường **không**, vì parent graph và commit objects thay đổi. E'/F' là commit mới. Với branch đã chia sẻ, rewrite có thể khiến lịch sử diverge; nên phối hợp và hạn chế force push.

### Bài tập 8 — Cherry-pick hotfix

Một fix H trên main cần đưa vào release/2.4 mà không lấy tất cả tính năng main mới. Có thể dùng thao tác nào và cần kiểm tra gì?

**Đáp án:** Có thể dùng **cherry-pick H** vào release branch, tạo commit mới có tác dụng patch tương ứng. Cần kiểm tra dependency của H, conflict, test release branch, compatibility schema và giữ liên kết với PR/source commit. Không cho rằng commit ID được giữ nguyên.

### Bài tập 9 — Một commit quá nhiều mục đích

Một PR vừa sửa lỗi tính tiến độ, vừa đổi UI đăng nhập và nâng 30 dependencies. Vì sao khó truy nguyên về sau?

**Đáp án:** Khi bug xuất hiện có nhiều cơ chế thay đổi đồng thời, diff/review/bisect khó cô lập. Nếu các việc độc lập, nên chia thành các change sets có mục đích và test riêng, **nhưng không tạo trạng thái trung gian hỏng** chỉ để giảm số dòng.

### Bài tập 10 — So sánh diff và log range

Một người nói git log A..B và git diff A B luôn trả cùng nội dung. Đúng không?

**Đáp án:** Không. Log range mô tả **tập commit reachable từ B nhưng không từ A**, còn diff mô tả **sự khác biệt nội dung giữa hai snapshots**. Merge/revert có thể khiến danh sách commit và khác biệt nội dung không tương ứng một–một.

### Bài tập 11 — Commit timestamp

Commit C được tạo thứ Hai. Bug xuất hiện chiều thứ Năm. Có thể kết luận bug chỉ bắt đầu tồn tại thứ Hai không?

**Đáp án:** Chưa. Code có thể chưa được build/deploy tới thứ Năm; feature flag hoặc migration có thể bật sau; runtime data thay đổi. Cần xem **artifact digest, deploy/flag/audit timeline** và điều kiện tái hiện.

### Bài tập 12 — git blame có phải quy trách nhiệm?

Blame cho thấy dòng if mới được sửa bởi Developer A, nhưng lỗi chỉ xuất hiện sau khi B bật feature flag. Ai là nguyên nhân?

**Đáp án:** Không thể quy kết từ hai thông tin ấy. Cần xác định **cơ chế kỹ thuật**: điều kiện if hoạt động ra sao khi flag bật, requirement/test trước đó thế nào và những điều kiện góp phần. Blame là manh mối lịch sử, không là phán quyết trách nhiệm cá nhân.

### Bài tập 13 — Tính số bước của bisect

Một lịch sử tuyến tính lý tưởng có 128 commit ứng viên, một phép test xác định và tính đơn điệu tốt/xấu. Tìm kiếm nhị phân cần khoảng bao nhiêu lượt chia đôi trong trường hợp lý tưởng?

**Đáp án:** Vì \(128=2^7\), cần khoảng **7 lần chia đôi** để thu hẹp 128 khả năng xuống 1 theo mô hình lý tưởng, cộng những lượt kiểm tra baseline/đầu mút tùy quy trình. Git bisect trên commit DAG thực và các skip có thể khác.

### Bài tập 14 — Flaky test

Test bug fail ở 20% lần chạy dù code không đổi. Có nên đánh dấu một commit là bad sau đúng một lần fail?

**Đáp án:** Không nên nếu đang yêu cầu bisect có kết quả tin cậy. Cần ổn định environment, tăng số lần chạy theo tiêu chí, ghi logs, hoặc dùng skip nếu chưa phân loại được. **Bisect với predicate ngẫu nhiên dễ cho commit sai**.

### Bài tập 15 — Good baseline không chắc tốt

Một team lấy commit đầu tháng làm good chỉ vì không có ticket lỗi, nhưng chưa chạy reproducer trên commit đó. Rủi ro?

**Đáp án:** Commit ấy có thể **đã chứa bug** nhưng chưa có dữ liệu/traffic kích hoạt. Cần chạy cùng regression predicate và điều kiện tái hiện trên good candidate. “Không có ticket” không phải bằng chứng test pass.

### Bài tập 16 — Revert hay reset?

Một commit H đã merge lên main, nhiều người đã fetch. Team muốn hủy hiệu ứng của H nhưng giữ audit trail. Nên ưu tiên phương án nào?

**Đáp án:** **git revert H** thường phù hợp hơn rewrite shared history bằng reset/force push, vì tạo commit mới đảo patch và vẫn thấy lịch sử. Cần kiểm tra conflict, thay đổi sau H và các tác dụng ngoài source; revert code **không tự rollback database**.

### Bài tập 17 — Mất thay đổi chưa commit

Một developer định chạy git reset --hard HEAD để “làm sạch” repository, trong khi progress.py chứa hai giờ làm việc chưa commit. Hậu quả có thể là gì?

**Đáp án:** --hard có thể **loại bỏ thay đổi tracked chưa commit** trong working tree/index theo target. Phải xem git status/diff, tạo commit/stash/backup có kiểm soát trước nếu muốn giữ công việc. Không coi reflog là nơi chắc chắn cứu được các chỉnh sửa chưa commit.

### Bài tập 18 — Bỏ stage nhưng giữ nội dung

Bạn đã git add nhầm file cấu hình local, muốn bỏ stage mà không xóa chỉnh sửa trong working tree. Lệnh nào là lựa chọn phù hợp?

**Đáp án:** Có thể dùng:

~~~bash
git restore --staged -- path/to/config
~~~

Nó thay index theo nguồn phù hợp, thường giữ working tree. Sau đó kiểm tra git status và bảo đảm file không chứa secret đã được commit ở lịch sử khác.

### Bài tập 19 — Reflog và commit mồ côi

Bạn reset branch khỏi một commit vừa tạo local. git log trên branch không còn thấy nó. Có khả năng nào tìm lại?

**Hướng giải:** Kiểm tra **git reflog** để tìm HEAD/ref cũ, tạo branch/trỏ ref tới commit còn tồn tại nếu xác minh đúng. Nhưng reflog local có retention/expiration và garbage collection; không hứa cứu được mọi thay đổi.

### Bài tập 20 — Rollback sau migration

Release mới đã chuyển completedCount sang completedLessonIds và nhiều record được ghi theo schema mới. Team chỉ deploy binary cũ để rollback. Vấn đề gì?

**Đáp án:** Binary cũ có thể **không đọc/ghi đúng schema/dữ liệu mới**. Cần kiểm tra expand–migrate–contract compatibility, backup, kế hoạch chuyển dữ liệu/roll-forward và test. Rollback source artifact không tự đảo migration và dữ liệu.

### Bài tập 21 — SemVer

Một library công bố public API ổn định ở v2.4.1. Bản mới thêm một hàm public tương thích ngược, không phá hợp đồng cũ. Theo SemVer nên tăng phần nào?

**Đáp án:** Thông thường tăng **MINOR** thành v2.5.0 (giả sử không có yêu cầu khác). Sửa lỗi tương thích ngược thường tăng PATCH; breaking public API tăng MAJOR. Quy tắc dựa trên **hợp đồng public**, không số dòng diff.

### Bài tập 22 — Tag và artifact digest

Một tag v2.4.1 trỏ tới commit C, nhưng hai image build từ C có digest D1 và D2 khác nhau. Khi điều tra pod đang chạy, biết tag là đủ chưa?

**Đáp án:** Chưa. Cần biết **artifact digest thực được deploy**, build ID, toolchain/dependency/config. Cùng source commit không tự bảo đảm binary giống nhau nếu input build khác. Tag có thể được cấu hình thay đổi trên remote nên cần policy bảo vệ.

### Bài tập 23 — .gitignore và secret

Một developer vô tình commit token rồi thêm .env vào .gitignore và xóa token ở commit tiếp theo. Token đã an toàn chưa?

**Đáp án:** Chưa. Secret có thể tồn tại trong commit cũ, clone, CI logs hoặc artifacts. Cần **revoke/rotate token**, audit truy cập, cập nhật secret management/scanning và cân nhắc xử lý history theo quy trình. Xóa khỏi HEAD không thu hồi quyền của token đã lộ.

### Bài tập 24 — CI xanh nhưng production lỗi

Một PR pass unit tests và build. Sau deploy, production gặp lỗi do queue consumer dùng event schema cũ. “CI xanh” có sai không?

**Đáp án:** CI pass đúng **những check đã chạy**, nhưng test suite thiếu hợp đồng tương thích producer/consumer hoặc rollout. Cần contract/integration tests, schema versioning, canary, monitoring lag và kế hoạch migration. Không đồng nhất CI xanh với chứng minh toàn hệ đúng.

### Bài tập 25 — Lịch sử dữ liệu

Một bản progress summary là 12 dù bảng completion đã có 13 record. Git log cho thấy code aggregate không đổi. Có thể loại trừ hoàn toàn bug được không?

**Đáp án:** Không. Cần kiểm tra **event processing, cache lag, query conditions, replica, data corruption hoặc deployment config**. Cùng source không đồng nghĩa dataflow đúng. Truy nguyên data lineage và job/watermark bên cạnh commit history.

### Bài tập 26 — Correlation và causation

Lỗi xuất hiện lúc 10:18, sau khi canary deploy lúc 10:15. Có thể tuyên bố chắc chắn canary gây lỗi không?

**Đáp án:** Chưa. Có tương quan thời gian mạnh, nhưng còn migration, traffic, flag, external service hoặc cache expiry. Cần **so cohort, artifact, metrics, reproducer và đối chứng**, đồng thời ghi mức độ chắc chắn của kết luận.

### Bài tập 27 — Khả năng tái hiện

Một regression chỉ fail trên laptop của một người, không fail trên CI. Hãy nêu ít nhất bốn biến môi trường cần so sánh.

**Hướng giải:** Runtime/compiler version, dependency lock, OS/architecture, timezone/locale, filesystem case sensitivity, build flags, database/fixture state, random seed, concurrency, external API responses, environment variables, feature flags. Có thể dùng container/test environment cố định và seed để thu hẹp.

### Bài tập 28 — Source provenance

Một image production được gắn tên learning-api:latest. Team muốn tìm commit tương ứng nhưng tag đã bị cập nhật. Nên lưu gì ở lần deploy sau?

**Đáp án:** Lưu **immutable artifact digest**, source repository/full commit ID, CI build run, toolchain/dependency information, environment/config/flag version và deployment event. Tên tag mutable không đủ làm chứng cứ có thể truy nguyên.

### Bài tập 29 — Postmortem

Một báo cáo viết “Developer A sửa dòng sai gây toàn bộ sự cố. Đã restart service và vấn đề hết”. Báo cáo còn thiếu gì?

**Đáp án:** Thiếu symptom/impact, timeline, artifact/config, direct mechanism, các yếu tố góp phần, bằng chứng tái hiện/đối chứng, nguyên nhân restart có hiệu lực, dữ liệu cần repair, detection gaps, regression tests, action items và mức độ chưa chắc chắn. Nên dùng **blameless, evidence-based analysis**, không quy cá nhân từ blame.

### Bài tập 30 — Thiết kế quy trình tổng hợp

Một nền tảng học tập có 20 developer, ba môi trường dev/staging/prod, database thường xuyên migrate, CI/CD, feature flags và dịch vụ cache/queue. Yêu cầu: **có thể truy nguyên bất kỳ regression nào tới phiên bản thực chạy, khôi phục an toàn và giảm tái diễn**. Hãy đề xuất quy trình từ yêu cầu đến incident.

**Hướng giải tham khảo:**

**1. Yêu cầu:** Mỗi feature/fix có issue với behavior, invariant, tiêu chí chấp nhận và impact. Có link tới ADR nếu thay kiến trúc.

**2. Mã nguồn:** Sử dụng feature branch, commits có mục đích rõ, PR/approval, review API/database/security. Không đưa secrets vào Git; dùng secret scanning.

**3. Kiểm thử:** Regression/unit/integration/contract tests gắn với commit và merge candidate; concurrency/feature flag/migration tests cho đường nhạy cảm. Khóa dependencies, lưu test configuration.

**4. Lịch sử:** Git refs, merge strategy, tags/release branches có chính sách. Rebase/force push chỉ trong phạm vi cho phép và phải giữ PR→commit mapping.

**5. Build:** CI tạo immutable artifact, ghi full commit ID, build ID, digest, dependency lock/SBOM và test results. Artifact được lưu đủ thời hạn cần điều tra.

**6. Deploy:** Ghi environment, region, rollout cohort, image digest, migration version, feature flag revision và thời điểm. Canary theo dõi metric trước khi rollout toàn bộ.

**7. Vận hành:** Trace IDs nối request qua API/DB/cache/queue, metrics replica/queue/cache lag, errors, latency và business invariants. Audit logs có quyền/retention.

**8. Incident:** Xác định ảnh hưởng/phiên bản thực chạy; thu thập logs/metrics và config; tạo reproducer; dùng diff/log/blame/bisect phù hợp; phân biệt trigger với direct/systemic causes; thử phản chứng.

**9. Mitigation:** Rollback artifact, tắt flag hoặc roll-forward hotfix tùy schema/data compatibility. Kiểm tra transaction, retry/idempotency, dữ liệu bị ảnh hưởng và phục hồi sau thao tác.

**10. Phòng ngừa:** Bổ sung regression/contract tests, monitor, checklist review, rollout guardrail, ADR, postmortem có action items và bằng chứng hoàn tất.

**Tiêu chí thành công:** Từ một request lỗi ở production có thể tìm được **artifact digest → build/source commit → PR/issue → tests/decision → mitigation**, và từ một commit biết được **nó đã deploy ở đâu, khi nào, theo cấu hình nào**. Quy trình vẫn cần nhận diện điều chưa chắc chắn thay vì khẳng định một commit tự giải thích mọi nguyên nhân.

## 30. Tổng kết

**Quản lý phiên bản** là phương pháp lưu và tổ chức trạng thái nguồn theo thời gian; **lịch sử thay đổi** là nguồn chứng cứ về nội dung và quan hệ phát triển; **truy nguyên nguyên nhân** là phương pháp kết hợp lịch sử ấy với điều kiện runtime, dữ liệu và thử nghiệm để giải thích một hành vi quan sát được.

Ở mức khoa học máy tính:
- Git vận hành theo **objects, content-addressing và commit DAG**.
- Branch/tag là **refs** tới trạng thái, không phải thư mục sao chép độc lập.
- Diff mô tả **khác biệt nội dung**, log range mô tả **quan hệ reachable trong graph**.
- Bisect tận dụng **tìm kiếm theo phép chia đôi** khi có good/bad predicate đáng tin.
- Root-cause analysis yêu cầu **lập giả thuyết, đối chứng và tính tái lập**, không dừng ở sự trùng thời gian.

Ở mức kỹ nghệ phần mềm:
- Staging và commits có mục đích giúp review và phục hồi.
- Merge, rebase, cherry-pick, reset, revert và reflog có **tác dụng khác nhau**, cần kiểm tra scope trước khi dùng.
- PR/CI/issue/ADR giúp lưu lý do, kiểm tra và trách nhiệm quyết định.
- Tag/SemVer/changelog mô tả release và compatibility, nhưng deployment phải có **artifact digest cùng cấu hình thực**.
- Database schema, dữ liệu, queue và feature flags có lịch sử **khác với Git source**.
- Security, dependency locks, signed artifacts, SBOM và audit giúp mở rộng truy nguyên sang **chuỗi cung ứng phần mềm**.

Khi gặp một regression, quy trình đáng tin là: **xác định artifact thật → thu thập symptom và dữ liệu → tạo phép thử tái hiện → khoanh thay đổi bằng log/diff/bisect → xác minh cơ chế bằng đối chứng → chọn mitigation an toàn → viết regression test → lưu postmortem và cải tiến quy trình**.

Một commit có thể trả lời **“mã đã thay đổi như thế nào?”**; một deployment record trả lời **“thay đổi nào thực sự chạy?”**; metrics/traces và test trả lời **“vì sao người dùng quan sát hành vi ấy?”**. Ba câu hỏi cần được nối lại, không đánh đồng.

Hãy luôn tự hỏi: **“Tôi đang xem đúng phiên bản không?”, “Tệp này đã stage hay chỉ ở working tree?”, “Thay đổi này có giữ nguyên behavior khi merge không?”, “Test có thật sự phân biệt good/bad không?”, “Có dữ liệu/config ngoài Git ảnh hưởng không?”, “Khôi phục code có làm hỏng schema mới không?”, “Tôi có bằng chứng về nguyên nhân hay chỉ thấy tương quan?”**.

Nắm vững những câu hỏi ấy giúp nhóm phần mềm **cộng tác có kiểm soát, tái hiện được lỗi, truy nguyên thay đổi bằng chứng và phục hồi hệ thống mà không đánh đổi tính đúng hoặc sự an toàn của dữ liệu**.