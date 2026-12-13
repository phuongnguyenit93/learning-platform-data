# Định nghĩa mã mới theo nhánh tham chiếu, phiên bản hoặc mốc phân tích

Trong một repository đã phát triển nhiều năm, hàng nghìn issue có thể tồn tại từ trước khi nhóm bắt đầu áp dụng continuous inspection. Nếu mỗi pull request (PR) đều bị đánh giá dựa trên toàn bộ nợ kỹ thuật đó, một thay đổi nhỏ cũng có thể bị chặn bởi vấn đề mà nó không tạo ra. Ngược lại, nếu nhóm chỉ nhìn vào diff mà không có một mốc tham chiếu rõ ràng, báo cáo có thể phân loại sai issue cũ và mới, làm coverage hoặc duplication khó so sánh giữa các lần phân tích.

Để kiểm soát chất lượng mã mới, công cụ cần biết **mới so với mốc nào**. Mốc này thường được xác định theo nhánh tham chiếu, phiên bản phát hành, một lần phân tích cụ thể hoặc một khoảng thời gian. Mỗi cách phù hợp với nhịp phát triển và cách phát hành khác nhau. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn cách chọn, cấu hình và duy trì định nghĩa mã mới để quality gate đánh giá công bằng, nhất quán và có thể truy vết.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích khái niệm mã mới (new code) và baseline trong continuous inspection.
- Phân biệt diff của PR với định nghĩa mã mới dùng cho phân tích nhánh dài hạn.
- Mô tả cách xác định mã mới theo nhánh tham chiếu, phiên bản, lần phân tích cụ thể và khoảng thời gian.
- Chọn cách định nghĩa phù hợp với trunk-based development, GitFlow và quy trình phát hành theo phiên bản.
- Xác minh dữ liệu Git/SCM, merge base và baseline trong CI.
- Đọc coverage, duplication, complexity và issue theo phạm vi mã mới hoặc toàn bộ codebase.
- Quản lý baseline ban đầu, thay đổi baseline và các trường hợp merge, rebase, rename hoặc thiếu lịch sử Git.

## 2. Mã mới và baseline là gì?

**Mã mới** là phần mã hoặc phần thay đổi được công cụ xem xét kể từ một mốc tham chiếu đã định nghĩa. Tùy sản phẩm, định nghĩa có thể dựa trên các dòng được thêm/sửa, các file mới, issue phát sinh sau một mốc hoặc thay đổi kể từ một phiên bản hay lần phân tích.

**Baseline** là trạng thái hoặc mốc dùng để xác định phần nào được xem là mới. Baseline có thể là một nhánh Git, một phiên bản phát hành, một lần phân tích trước đó hoặc thời điểm trong quá khứ.

Ví dụ, nếu nhánh `main` là baseline của một PR, công cụ sẽ so sánh nhánh đang phát triển với trạng thái tham chiếu thích hợp của `main` để xác định phần thay đổi. Nếu phiên bản `2.4.0` là baseline, các thay đổi kể từ phiên bản đó được xem là mã mới theo định nghĩa dựa trên phiên bản.

Điểm quan trọng là “mã mới” không phải một khái niệm tự xác định. Hai báo cáo có thể đưa ra kết quả khác nhau nếu dùng hai baseline khác nhau, ngay cả khi phân tích cùng một commit.

### Mã mới không đồng nghĩa với toàn bộ diff

Diff của Git cho biết khác biệt giữa hai trạng thái repository. Định nghĩa mã mới của công cụ phân tích có thể sử dụng diff đó, nhưng cũng có thể dựa trên mốc phiên bản hoặc thời gian.

Ngoài ra, công cụ có thể đo phần mã mới theo nhiều cách:

- Dòng được thêm vào.
- Dòng được thêm hoặc sửa.
- File mới hoặc phần mã thuộc file mới.
- Issue được tạo hoặc gắn với dòng mới.
- Metric được tính trên tập mã mới theo quy tắc riêng của analyzer.

Không phải công cụ nào cũng dùng cùng một định nghĩa. Khi thiết lập quality gate, cần đọc rõ tài liệu về cách công cụ nhận diện dòng mới, issue mới và mẫu số của từng metric.

## 3. Các cách xác định mã mới

Các công cụ continuous inspection thường cung cấp một hoặc nhiều lựa chọn dưới đây. Tên gọi và chi tiết triển khai có thể khác nhau.

| Cách xác định | Baseline | Phù hợp khi | Điểm cần chú ý |
|---|---|---|---|
| **Nhánh tham chiếu (reference branch)** | Một nhánh khác, thường là nhánh đích hoặc nhánh chính. | PR, nhánh tính năng và nhóm phát triển tích hợp thường xuyên. | Cần lấy đúng nhánh, lịch sử Git và điểm chung giữa hai nhánh. |
| **Phiên bản trước (previous version)** | Phiên bản phát hành hoặc mốc version được khai báo trước đó. | Sản phẩm phát hành theo phiên bản rõ ràng. | Cần cập nhật version đúng thời điểm và giữ quy ước phát hành nhất quán. |
| **Lần phân tích cụ thể (specific analysis)** | Một lần phân tích được chọn làm mốc. | Muốn bắt đầu theo dõi từ một snapshot xác định hoặc sau một đợt xử lý nợ kỹ thuật. | Cần quản lý lần phân tích baseline và tránh đặt lại tùy tiện. |
| **Khoảng thời gian (number of days / new-code period)** | Một khoảng thời gian lùi từ thời điểm phân tích hiện tại. | Nhóm muốn theo dõi các thay đổi gần đây theo cửa sổ thời gian. | Cửa sổ trượt làm tập mã mới thay đổi theo thời gian; kết quả có thể thay đổi dù commit không đổi. |

Không có lựa chọn tối ưu cho mọi repository. Cần xét nhánh phát triển, chu kỳ phát hành, cách quản lý version, tần suất phân tích và mục tiêu của quality gate.

## 4. Định nghĩa theo nhánh tham chiếu

Với cách này, một nhánh được chọn làm mốc để so sánh với nhánh đang phân tích. Nhánh tham chiếu thường là `main`, `develop` hoặc nhánh đích của PR.

### Cách hoạt động

Giả sử nhánh `feature/search` được tạo từ `main`. Sau một số commit, PR đề xuất hợp nhất `feature/search` vào `main`. Công cụ cần xác định phần thay đổi thuộc nhánh feature so với trạng thái tham chiếu của nhánh đích. Trong Git, điểm chung gần nhất (merge base) là một thành phần quan trọng để hiểu thay đổi của hai nhánh.

```mermaid
flowchart TD
    A[main tại điểm chung] --> B[Nhánh feature/search]
    A --> C[main tiếp tục nhận commit]
    B --> D[PR phân tích]
    C --> D
    D --> E[Xác định merge base và thay đổi]
    E --> F[Đánh giá mã mới của PR]
```

Trong nhiều tích hợp PR, hệ thống SCM cung cấp nhánh đích và metadata PR để scanner xác định phạm vi thay đổi. Với phân tích nhánh dài hạn, tổ chức có thể cấu hình một nhánh tham chiếu ổn định như `main`. Cần kiểm tra cơ chế cụ thể của công cụ: một số công cụ dùng nhánh tham chiếu để xác định new code; một số tích hợp PR dùng diff/merge base riêng.

### Ví dụ Git để xem thay đổi

```sh
git fetch origin main
git merge-base HEAD origin/main
git diff --name-status origin/main...HEAD
```

Các lệnh minh họa việc cập nhật ref `main`, tìm điểm chung và liệt kê khác biệt giữa nhánh hiện tại với nhánh tham chiếu. Đây là cách kiểm tra bằng Git, không thay thế cấu hình new-code definition của analyzer.

### Ưu điểm

- Phù hợp với PR vì câu hỏi tập trung vào thay đổi so với nhánh đích.
- Không cần chờ phiên bản phát hành mới để đánh giá mã vừa viết.
- Có thể giữ định nghĩa tương đối ổn định khi nhóm tích hợp thường xuyên.
- Hữu ích với trunk-based development và nhánh tính năng ngắn hạn.

### Rủi ro và cách xử lý

- **Nhánh tham chiếu không được fetch:** scanner không tìm thấy ref hoặc merge base. Cấu hình CI để fetch đúng nhánh và đủ lịch sử.
- **Chọn nhầm nhánh:** so sánh với `develop` trong khi PR đích là `main` có thể đưa thay đổi không liên quan vào phạm vi. Xác minh nhánh đích của PR.
- **Shallow clone:** lịch sử bị rút gọn có thể làm merge base hoặc blame không chính xác. Lấy đủ lịch sử theo yêu cầu analyzer.
- **Rebase hoặc merge thường xuyên:** điểm chung thay đổi và diff có thể thay đổi. Chạy phân tích lại trên commit mới nhất của PR.
- **Nhánh tham chiếu quá xa:** nếu nhánh feature tồn tại lâu, nhiều thay đổi từ nhánh chính có thể làm kết quả khó diễn giải. Tích hợp thường xuyên và giữ PR nhỏ.

## 5. Định nghĩa theo phiên bản phát hành

Với sản phẩm có version rõ ràng, baseline có thể là phiên bản trước đó. Khi nhóm chuyển từ `2.4.0` sang `2.5.0`, các thay đổi được đưa vào phiên bản mới được xem là mã mới so với mốc `2.4.0`.

### Cách hoạt động

1. Nhóm hoàn tất một phiên bản phát hành và ghi nhận version làm baseline.
2. Các commit tiếp theo được phân tích so với baseline version đó.
3. Khi phát hành phiên bản mới, nhóm cập nhật mốc theo quy ước của công cụ.
4. Các báo cáo sau đó đánh giá phần mã được đưa vào phiên bản kế tiếp.

Ví dụ:

| Thời điểm | Phiên bản | Vai trò |
|---|---|---|
| Phát hành trước | `2.4.0` | Baseline đã được chốt. |
| Đang phát triển | `2.5.0-rc.1` | Các thay đổi sau `2.4.0` được theo dõi như mã mới. |
| Phát hành | `2.5.0` | Nhóm chốt kết quả và chuẩn bị cập nhật baseline cho chu kỳ tiếp theo. |
| Chu kỳ kế tiếp | `2.6.0` | Theo dõi thay đổi kể từ mốc `2.5.0`. |

### Ưu điểm

- Gắn chất lượng mã mới với một chu kỳ phát hành có ý nghĩa với sản phẩm.
- Thuận tiện khi báo cáo chất lượng cho từng release.
- Không phụ thuộc trực tiếp vào nhánh feature tồn tại bao lâu.
- Có thể kết hợp với release notes, change log và kế hoạch phát hành.

### Rủi ro và cách xử lý

- **Quên cập nhật version:** mã từ nhiều chu kỳ bị dồn vào một phạm vi new code. Tích hợp cập nhật baseline vào checklist phát hành.
- **Version không đồng nhất:** các nhánh dùng tên hoặc mốc version khác nhau. Xác định nguồn version chuẩn và cách xử lý prerelease.
- **Nhiều nhánh phát hành song song:** mỗi nhánh có thể cần baseline riêng. Ghi rõ version tham chiếu cho từng dòng phát hành.
- **Thay đổi chưa phát hành kéo dài:** phạm vi mã mới tăng lớn. Dùng thêm PR analysis theo nhánh đích để phản hồi sớm.

Định nghĩa theo phiên bản thường phù hợp với sản phẩm có chu kỳ release rõ ràng. Với dịch vụ triển khai liên tục mà không có version nghiệp vụ ổn định, nhánh tham chiếu có thể phù hợp hơn.

## 6. Định nghĩa theo một lần phân tích cụ thể

Một lần phân tích cụ thể (specific analysis) là snapshot được chọn làm baseline. Công cụ xem những thay đổi hoặc vấn đề xuất hiện sau snapshot đó là mới, theo cơ chế mà sản phẩm hỗ trợ.

### Khi nào phù hợp?

- Khi bắt đầu áp dụng quality gate và muốn ghi nhận hiện trạng sau một đợt quét đầy đủ.
- Khi nhóm hoàn tất một đợt xử lý nợ kỹ thuật và muốn bắt đầu đo phần phát sinh tiếp theo.
- Khi sản phẩm không có version phát hành đáng tin cậy nhưng cần một mốc quản trị xác định.
- Khi cần so sánh chất lượng kể từ một quyết định hoặc mốc thay đổi cụ thể.

### Quy trình thiết lập

1. Chạy full scan trên commit đã chọn.
2. Kiểm tra phạm vi source, test, generated code và cấu hình analyzer.
3. Xác minh báo cáo đã hoàn tất và lưu đúng commit SHA.
4. Đánh dấu lần phân tích đó làm baseline theo cơ chế công cụ hỗ trợ.
5. Ghi lý do, người phê duyệt và thời điểm thiết lập.
6. Chạy các phân tích tiếp theo và xác nhận chúng dùng đúng snapshot.

### Rủi ro

Nếu baseline được đặt lại mỗi khi gate fail, nhóm có thể vô tình biến issue mới thành issue cũ và che giấu sự suy giảm. Chỉ thay baseline khi có lý do quản trị rõ ràng, chẳng hạn kết thúc một đợt cải tiến hoặc thay đổi định nghĩa phạm vi. Mọi lần thay đổi cần có audit trail và giải thích được ảnh hưởng đến xu hướng.

## 7. Định nghĩa theo khoảng thời gian

Một số công cụ cho phép định nghĩa mã mới bằng số ngày, chẳng hạn những thay đổi được tạo trong 30 ngày gần nhất. Đây là cửa sổ thời gian trượt (rolling window): khi thời gian trôi qua, các thay đổi cũ tự rời khỏi phạm vi new code.

### Ví dụ

Nếu cửa sổ là 30 ngày và hôm nay là ngày 30, phạm vi mã mới gồm các thay đổi nằm trong khoảng thời gian được công cụ xác định từ ngày 1 đến ngày 30. Khi sang ngày 31, các thay đổi ngoài cửa sổ sẽ không còn được xem là mới, dù source code không thay đổi.

### Ưu điểm

- Không cần cập nhật version sau mỗi release.
- Hữu ích khi muốn tập trung vào thay đổi gần đây trong nhóm phát triển liên tục.
- Dễ hiểu với báo cáo vận hành theo tuần hoặc tháng.

### Hạn chế

- Cùng một commit có thể có kết quả new-code khác nhau theo ngày phân tích.
- Issue có thể rời khỏi phạm vi chỉ vì hết thời gian, không phải vì đã được sửa.
- Nhóm release không đều có thể có cửa sổ không khớp với chu kỳ sản phẩm.
- Chất lượng mã cũ có thể không được chú ý nếu nhóm chỉ xem cửa sổ gần đây.

Vì vậy, cửa sổ thời gian nên được dùng khi tổ chức thực sự muốn đo thay đổi gần đây. Không nên diễn giải việc một issue biến mất khỏi new-code report là issue đã được khắc phục. Cần theo dõi issue tổng thể và full scan song song.

## 8. Phân biệt PR diff và new-code definition trên nhánh

Đây là hai phạm vi liên quan nhưng không nhất thiết giống nhau.

| Khía cạnh | PR diff | New-code definition của nhánh |
|---|---|---|
| Mốc so sánh | Thường là nhánh đích và merge base của PR. | Nhánh tham chiếu, version, snapshot hoặc khoảng thời gian đã cấu hình. |
| Mục đích | Đánh giá thay đổi đang chờ merge. | Theo dõi mã mới trên một nhánh qua nhiều lần phân tích. |
| Thời gian tồn tại | Gắn với vòng đời PR. | Có thể kéo dài qua nhiều commit và lần phân tích. |
| Kết quả | Finding và metric liên quan đến thay đổi PR theo tích hợp. | New-code report theo định nghĩa của nhánh. |
| Rủi ro | Thiếu metadata PR hoặc merge base sai. | Baseline lỗi thời, version không cập nhật hoặc cửa sổ thời gian trượt. |

Ví dụ, một PR được tạo từ `main` nhưng nhánh `develop` có nhiều commit chưa merge vào `main`. Nếu PR diff được tính đúng theo `main`, thay đổi từ `develop` không nên tự động bị coi là nội dung của PR. Một báo cáo nhánh `develop` dùng baseline khác có thể bao gồm những thay đổi đó. Hai báo cáo khác nhau không nhất thiết là lỗi; cần đọc rõ baseline và mục đích của từng báo cáo.

## 9. Chọn định nghĩa theo chiến lược phát triển

| Chiến lược phát triển | Cách định nghĩa thường phù hợp | Lý do |
|---|---|---|
| **Trunk-based development** | Nhánh tham chiếu là `main`; PR so với nhánh đích. | Nhánh chính là nguồn tích hợp thường xuyên và thay đổi nhỏ. |
| **Feature branch ngắn hạn** | PR diff với nhánh đích; nhánh dài hạn có thể dùng `main` làm reference branch. | Mỗi PR cần đo phần thay đổi cụ thể. |
| **GitFlow** | PR so với `develop` hoặc nhánh đích thực tế; release branch có thể dùng version baseline. | Có nhiều nhánh tích hợp và phát hành với mục đích khác nhau. |
| **Release theo version** | Previous version hoặc specific analysis gắn với release. | Chất lượng mã mới cần được tổng hợp theo chu kỳ sản phẩm. |
| **Continuous deployment** | Reference branch và PR diff; có thể dùng cửa sổ thời gian cho báo cáo xu hướng gần đây. | Thay đổi được triển khai thường xuyên, version có thể không phải mốc nghiệp vụ. |
| **Repository lâu năm, nợ kỹ thuật lớn** | Chốt baseline ban đầu bằng specific analysis, sau đó gate mã mới theo reference branch hoặc version. | Không buộc PR mới xử lý toàn bộ nợ cũ, đồng thời vẫn theo dõi được phần phát sinh. |

Đây là gợi ý lựa chọn. Một tổ chức có thể kết hợp nhiều định nghĩa cho các mục đích khác nhau, nhưng cần ghi rõ định nghĩa nào áp dụng cho PR, nhánh chính, release report và dashboard.

## 10. Thiết lập baseline ban đầu cho repository cũ

Khi bật continuous inspection lần đầu, full scan có thể phát hiện nhiều vấn đề đã tồn tại. Trước khi bật gate cho mã mới, nhóm cần thiết lập baseline có thể giải thích.

### Các bước đề xuất

1. **Xác định phạm vi phân tích.** Chọn source, test, generated code và thư mục loại trừ theo chính sách.
2. **Chốt cấu hình.** Xác nhận analyzer version, quality profile, rule và cách tính metric.
3. **Chạy full scan.** Phân tích một commit ổn định trên nhánh chính hoặc nhánh được chọn.
4. **Kiểm tra dữ liệu.** Xác minh SCM, coverage report, dependency metadata và kết quả phân tích đầy đủ.
5. **Phân loại nợ cũ.** Ưu tiên issue nghiêm trọng; tạo backlog cho phần còn lại.
6. **Chọn baseline.** Dùng reference branch, version hoặc specific analysis phù hợp với cách phát triển.
7. **Bật gate mã mới.** Bắt đầu với điều kiện có độ tin cậy và khả năng hành động cao.
8. **Theo dõi sau rollout.** Kiểm tra các PR đầu tiên và điều chỉnh cấu hình nếu phát hiện baseline hoặc phạm vi sai.

Baseline ban đầu không phải cơ chế miễn trách nhiệm cho mọi issue cũ. Lỗ hổng bảo mật hoặc lỗi có tác động nghiêm trọng vẫn cần được xử lý theo chính sách, dù chúng không nằm trong new-code scope.

## 11. Ảnh hưởng đến coverage, duplication, complexity và issue

Các metric có thể được báo cáo cho toàn bộ codebase và cho mã mới. Hai phạm vi trả lời hai câu hỏi khác nhau.

| Metric | Toàn bộ codebase | Mã mới |
|---|---|---|
| **Coverage** | Tỷ lệ mã được test thực thi trong toàn dự án theo phương pháp đo. | Mức coverage của phần mã thuộc baseline mới; hữu ích để đặt mục tiêu cho PR/release tiếp theo. |
| **Duplication** | Nợ kỹ thuật do logic lặp đã tích lũy. | Mức duplication được thêm vào hoặc thuộc phạm vi mã mới theo cách công cụ tính. |
| **Complexity** | Các module/hàm phức tạp trong toàn repository. | Độ phức tạp của phần thay đổi hoặc code được xem là mới. |
| **Issues** | Tổng issue đang tồn tại trong phạm vi phân tích. | Issue được công cụ xác định là mới theo baseline và quy tắc gán dòng. |

Không nên so sánh coverage toàn codebase với coverage mã mới như hai giá trị cùng mẫu số. Một repository có coverage tổng thể 58% nhưng coverage mã mới 90% có thể đang cải thiện đúng hướng. Ngược lại, coverage mã mới cao không chứng minh phần cũ đã an toàn.

### Ví dụ theo phiên bản

Giả sử tại baseline `3.1.0`, coverage tổng thể là 62%. Trong chu kỳ `3.2.0`, nhóm thêm một module mới có coverage 88%. Báo cáo new code có thể cho thấy coverage phần mới đạt 88%, trong khi coverage tổng thể chỉ tăng nhẹ vì module cũ chiếm phần lớn codebase. Cả hai số đều hữu ích nhưng không thể thay thế nhau.

### Metric phụ thuộc định nghĩa mã mới

Nếu công cụ tính mã mới theo dòng được thêm, một dòng sửa trong hàm cũ có thể không được tính giống cách tính theo dòng thêm/sửa. Nếu dùng version baseline, mọi thay đổi sau release có thể được tính mới dù file đã tồn tại nhiều năm. Vì vậy, hãy kiểm tra quy tắc tính từng metric và cách issue được gắn với dòng mã.

## 12. Các tình huống Git cần lưu ý

### Merge commit

Khi một nhánh feature merge nhánh chính vào giữa quá trình phát triển, merge base và diff có thể thay đổi. CI cần phân tích commit PR mới nhất với đúng nhánh đích, tránh so sánh nhầm với một snapshot không còn đại diện.

### Rebase

Rebase tạo lại commit trên một điểm gốc khác. Nội dung diff có thể giữ nguyên nhưng SHA và lịch sử thay đổi. Scanner nên chạy lại sau rebase và báo cáo phải gắn với commit mới.

### Rename và move file

SCM có thể nhận diện rename dựa trên heuristic. Công cụ có thể xem nội dung file được chuyển là mã cũ, mã mới hoặc một phần thay đổi tùy cách xác định. Kiểm tra report sau khi di chuyển file lớn để bảo đảm metric và issue không bị phân loại bất thường.

### Delete file

Xóa file thường làm giảm mã trong repository nhưng không phải lúc nào cũng được tính như “mã mới”. Việc xóa có thể giải quyết issue hoặc giảm duplication; cần đọc cách công cụ cập nhật issue và metric sau khi file bị xóa.

### Cherry-pick giữa các nhánh

Một commit được cherry-pick có thể xuất hiện ở hai nhánh với SHA khác nhau. Baseline dựa trên nhánh tham chiếu có thể nhận diện khác nhau tùy lịch sử và nội dung. Khi báo cáo bất thường, kiểm tra patch equivalence, merge base và lịch sử SCM.

### Shallow clone và thiếu ref

CI thường tối ưu thời gian checkout bằng cách lấy ít lịch sử. Điều này có thể khiến analyzer không xác định được blame, merge base hoặc reference branch. Cấu hình fetch-depth và fetch ref theo yêu cầu công cụ; xác nhận log cho biết baseline đã được nhận diện đúng.

## 13. Vận hành baseline và thay đổi định nghĩa

Baseline là một phần của chính sách chất lượng, vì vậy mọi thay đổi cần có chủ sở hữu và lịch sử.

Khi thay đổi baseline, hãy ghi:

- Định nghĩa cũ và định nghĩa mới.
- Lý do thay đổi, ví dụ chuyển từ mốc version sang reference branch.
- Nhánh, repository và nhóm bị ảnh hưởng.
- Commit, version hoặc lần phân tích làm mốc.
- Thời điểm có hiệu lực và người phê duyệt.
- Ảnh hưởng đến issue, coverage, duplication, complexity và quality gate.
- Cách giải thích xu hướng trước/sau thay đổi để tránh kết luận sai.

Không nên thay baseline chỉ để làm giảm số issue mới hoặc đưa gate về trạng thái pass. Nếu baseline thay đổi do kết thúc một chu kỳ cải tiến, hãy lưu báo cáo trước đó và giải thích rằng chuỗi metric đã chuyển sang một mốc đo mới.

## 14. Tích hợp định nghĩa mã mới vào CI

Pipeline cần checkout đúng commit, lấy đủ metadata SCM và truyền đúng baseline cho scanner.

```mermaid
flowchart TD
    A[PR hoặc commit được tạo] --> B[CI checkout đúng revision]
    B --> C[Fetch nhánh tham chiếu và lịch sử cần thiết]
    C --> D[Xác định baseline / new-code definition]
    D --> E[Build, test và chạy scanner]
    E --> F[Phân loại findings và tính metric]
    F --> G[Quality gate trên mã mới]
    G --> H[PR status và báo cáo]
    H --> I[Merge hoặc sửa và chạy lại]
```

### Checklist cho CI

- Checkout đúng commit mà PR đang đề xuất.
- Fetch nhánh đích hoặc reference branch theo yêu cầu analyzer.
- Lấy đủ lịch sử Git nếu công cụ cần merge base hoặc blame.
- Cấu hình đúng project key, branch và PR metadata.
- Truyền đúng version hoặc specific analysis baseline nếu dùng các cách này.
- Xác minh coverage report thuộc cùng commit và đúng source set.
- Kiểm tra scanner log để phát hiện cảnh báo không tìm thấy reference branch hoặc SCM metadata.
- Lưu report, commit SHA, analyzer version và định nghĩa baseline để truy vết.

### Ví dụ lệnh Git trong CI

```sh
git fetch --no-tags origin main
git merge-base HEAD origin/main
git diff --stat origin/main...HEAD
```

Ví dụ này chỉ minh họa việc lấy nhánh tham chiếu và kiểm tra phạm vi khác biệt. Lệnh fetch, depth và tên nhánh phải được điều chỉnh theo provider CI/SCM và cấu hình thực tế. Scanner có thể yêu cầu thêm ref hoặc lịch sử đầy đủ hơn.

## 15. Chọn định nghĩa: ví dụ quyết định

Giả sử một nhóm duy trì dịch vụ API, triển khai liên tục và có các PR nhỏ hằng ngày. Nhánh `main` là nhánh tích hợp chính; version sản phẩm chủ yếu phục vụ quản lý release, không phải lúc nào cũng được tạo khi có thay đổi.

Nhóm có thể chọn:

- Dùng PR diff với nhánh đích để đánh giá thay đổi đang chờ merge.
- Dùng `main` làm reference branch cho phân tích nhánh dài hạn nếu công cụ hỗ trợ.
- Chạy full scan định kỳ trên `main` để theo dõi nợ kỹ thuật toàn bộ.
- Dùng version baseline cho báo cáo release khi cần tổng hợp chất lượng của một phiên bản sản phẩm.

Nếu nhóm phát triển một thư viện được phát hành theo version và phải duy trì nhiều nhánh hỗ trợ, previous version hoặc specific analysis trên từng release branch có thể phù hợp hơn. Cùng một tổ chức có thể dùng định nghĩa khác nhau cho service, library và ứng dụng mobile, miễn là cách đo được công bố và nhất quán trong từng phạm vi.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Không định nghĩa baseline. | Mỗi lần phân tích có thể hiểu mã mới khác nhau. | Chọn reference branch, version, analysis snapshot hoặc period rõ ràng. |
| Dùng nhánh tham chiếu sai với đích PR. | Finding ngoài phạm vi thay đổi có thể bị tính nhầm. | Dùng đúng nhánh đích và xác minh merge base. |
| Chọn previous version nhưng quên cập nhật. | Phạm vi new code tích lũy qua nhiều release. | Đưa cập nhật version vào quy trình phát hành. |
| Đặt lại specific analysis để làm gate pass. | Issue mới bị chuyển thành issue cũ và xu hướng bị sai lệch. | Quản lý baseline có phê duyệt và audit trail. |
| Dùng cửa sổ thời gian nhưng coi issue biến mất là đã sửa. | Nợ kỹ thuật bị che khi hết hạn cửa sổ. | Theo dõi issue tổng thể và full scan song song. |
| CI clone quá nông hoặc thiếu target branch. | Merge base, blame hoặc new-code scope không chính xác. | Fetch đủ ref và lịch sử theo yêu cầu scanner. |
| Nhầm PR diff với new-code period của nhánh. | Hai báo cáo khác phạm vi bị xem là lỗi. | Ghi rõ mục đích và baseline của từng loại report. |
| So sánh metric trước/sau khi đổi baseline mà không ghi chú. | Xu hướng chất lượng bị diễn giải sai. | Gắn version định nghĩa và thời điểm thay đổi vào báo cáo. |

## 17. Checklist chọn và duy trì baseline

### Chọn định nghĩa

- [ ] Đã xác định mục tiêu: kiểm soát PR, theo dõi nhánh, đo theo release hay theo dõi thay đổi gần đây.
- [ ] Đã chọn reference branch, version, specific analysis hoặc time period phù hợp.
- [ ] Định nghĩa mã mới của công cụ đã được đọc và hiểu rõ.
- [ ] Đã phân biệt PR diff với new-code definition trên nhánh.
- [ ] Các repository có chiến lược phát triển khác nhau được cấu hình phù hợp.

### Xác minh dữ liệu

- [ ] CI checkout đúng commit và có metadata PR/SCM.
- [ ] Reference branch và merge base được xác định chính xác.
- [ ] Lịch sử Git đủ sâu; không có lỗi do shallow clone hoặc thiếu ref.
- [ ] Version hoặc specific analysis baseline được cập nhật đúng quy trình.
- [ ] Coverage report và các artifact thuộc cùng commit với lần phân tích.
- [ ] Rename, delete, merge, rebase và cherry-pick được kiểm tra khi có thay đổi lớn.

### Quản trị và cải tiến

- [ ] Baseline có owner, lý do và lịch sử thay đổi.
- [ ] Quality gate tập trung vào mã mới nhưng rủi ro nghiêm trọng ở mã cũ vẫn có quy trình xử lý.
- [ ] Metric mới và metric toàn codebase được hiển thị riêng.
- [ ] Issue không bị coi là đã sửa chỉ vì rời khỏi cửa sổ thời gian hoặc thay đổi baseline.
- [ ] Thay đổi định nghĩa được thông báo và giải thích trong báo cáo xu hướng.

Định nghĩa mã mới là nền tảng để continuous inspection đánh giá công bằng từng thay đổi. Khi baseline phản ánh đúng nhánh, phiên bản hoặc mốc phân tích mà nhóm đang sử dụng, quality gate có thể tập trung vào vấn đề được tạo ra gần đây; full scan và báo cáo tổng thể vẫn giúp quản lý nợ kỹ thuật tích lũy. Điều quan trọng là giữ định nghĩa minh bạch, dữ liệu SCM chính xác và mọi lần thay đổi baseline đều có thể giải thích.
