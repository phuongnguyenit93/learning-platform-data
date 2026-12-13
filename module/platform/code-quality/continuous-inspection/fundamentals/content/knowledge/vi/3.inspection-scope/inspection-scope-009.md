# Xác nhận có dữ liệu thực sự được phân tích trước khi kết luận

Một lần chạy phân tích mã có thể kết thúc thành công nhưng vẫn không kiểm tra được phần mã mà nhóm mong đợi. Scanner có thể không tìm thấy thư mục nguồn, bỏ qua file do cấu hình loại trừ, đọc nhầm nhánh, không nhận báo cáo coverage hoặc không ánh xạ được dữ liệu kiểm thử vào mã nguồn. Trong các trường hợp đó, trạng thái CI màu xanh hoặc một Quality Gate có vẻ đạt chưa đủ để kết luận chất lượng mã tốt.

Trước khi đọc cảnh báo và chỉ số, nhóm cần xác nhận dữ liệu đầu vào đúng, phạm vi phân tích đầy đủ và kết quả gắn với đúng commit. Việc này đặc biệt quan trọng khi theo dõi mã mới trong pull request (PR), bởi một báo cáo không có dữ liệu có thể bị hiểu nhầm thành không có vấn đề. Bài học này trình bày cách kiểm tra chuỗi dữ liệu từ checkout đến kết quả phân tích, cách nhận diện trạng thái thiếu dữ liệu và cách đưa ra kết luận có căn cứ.

## Phân biệt chạy thành công với phân tích đầy đủ

Một pipeline thường có nhiều bước: lấy mã nguồn, cài đặt công cụ, build, chạy test, tạo báo cáo, chạy scanner, gửi kết quả và đánh giá Quality Gate. Mỗi bước có trạng thái riêng. Một lệnh scanner trả mã thoát thành công chỉ cho biết tiến trình kết thúc theo điều kiện của nó; điều đó không tự chứng minh scanner đã đọc đúng toàn bộ file, nhập được mọi báo cáo hay phân tích đúng phần mã mới.

Hãy phân biệt bốn trạng thái:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Phân tích hợp lệ và đủ phạm vi** | Đúng project, commit, nhánh và tập file dự kiến đã được xử lý; các báo cáo bắt buộc được nhập thành công. | Có thể diễn giải cảnh báo, chỉ số và Quality Gate theo cấu hình. |
| **Phân tích hợp lệ nhưng phạm vi có giới hạn** | Một số loại dữ liệu không áp dụng hoặc một phần mã được loại trừ có chủ đích và đã được ghi nhận. | Nêu rõ giới hạn; chỉ kết luận trong phạm vi đã xác minh. |
| **Thiếu hoặc không có dữ liệu** | Không tìm thấy file, báo cáo không được nhập, hoặc metric không có giá trị để tính. | Chưa thể kết luận về metric đó; sửa nguồn dữ liệu hoặc đánh dấu kết quả chưa đủ căn cứ. |
| **Dữ liệu sai hoặc không khớp** | Phân tích nhầm project, nhánh, commit, báo cáo cũ hoặc sai phạm vi mã. | Không dùng kết quả để quyết định; sửa cấu hình và chạy lại trên đúng phiên bản. |

Điểm cần nhớ là **không có dữ liệu khác với giá trị bằng không**. Coverage bằng 0% có thể có nghĩa là đã đo được mã nhưng không có dòng nào được chạy; cũng có thể là báo cáo coverage không được tìm thấy hoặc không nhập được. Duplication bằng 0 có thể nghĩa là không phát hiện đoạn trùng lặp trong phạm vi đã phân tích, nhưng nếu scanner không đọc file thì con số đó không có ý nghĩa. Trước khi diễn giải một con số, hãy xác nhận cách công cụ tạo ra con số đó.

## Theo dõi chuỗi dữ liệu từ commit đến kết quả

Kết quả phân tích chỉ đáng tin khi các mắt xích quan trọng đều khớp nhau:

```text
Checkout đúng repository, branch và commit
                  |
                  v
       Xác định thư mục và loại file nguồn
                  |
                  v
      Áp dụng cấu hình include / exclude
                  |
                  v
       Scanner phát hiện và phân tích file
                  |
       +----------+-----------+
       |                      |
       v                      v
  Phân tích mã          Nhập test / coverage
       |                      |
       +----------+-----------+
                  |
                  v
       Gửi kết quả lên hệ thống
                  |
                  v
    Xác minh project, branch, commit
                  |
                  v
     Kiểm tra dữ liệu và Quality Gate
                  |
                  v
       Diễn giải và phản hồi trên PR
```

Nếu một mắt xích sai, các chỉ số phía sau có thể thiếu hoặc không đại diện cho thay đổi đang xem xét. Vì vậy, cần kiểm tra theo chuỗi thay vì chỉ mở trang tổng quan cuối cùng.

## Xác nhận đúng repository, nhánh và commit

Trước tiên, xác minh scanner đang phân tích đúng mã nguồn:

- **Repository và project:** định danh project trong scanner phải trỏ đến đúng repository hoặc thành phần cần kiểm tra. Tránh dùng nhầm project key của môi trường khác hoặc module khác.
- **Commit:** ghi nhận mã commit được checkout và so sánh với commit mà CI đang đánh giá. Nếu scanner gửi kết quả cho commit trước, báo cáo có thể không phản ánh thay đổi mới nhất.
- **Nhánh và PR:** xác minh tên nhánh nguồn, nhánh đích và định danh PR được truyền đúng. Một cấu hình chỉ phân tích nhánh chính có thể không tạo kết quả PR như mong đợi.
- **Lịch sử SCM:** một số công cụ cần thông tin lịch sử Git để xác định tác giả, blame hoặc phần mã mới. Checkout nông (shallow clone) hay thiếu lịch sử có thể làm giảm độ chính xác của thông tin này.
- **Thư mục làm việc:** lệnh scanner phải chạy trong đúng workspace hoặc nhận đường dẫn gốc chính xác. Đường dẫn tương đối có thể được hiểu khác nếu pipeline đổi thư mục trước khi chạy.

Đặc biệt với PR, hãy xác nhận nhánh đích dùng để tính thay đổi mới. Nếu nhánh đích hoặc merge base sai, công cụ có thể xem nhầm file cũ là file mới, bỏ sót thay đổi hoặc tính sai chỉ số của new code. Khi có rebase hoặc cập nhật nhánh đích, kết quả phân tích cần được cập nhật tương ứng.

## Kiểm tra file nguồn thực sự được phát hiện

Scanner chỉ có thể phân tích những file nó tìm thấy và nhận diện được. Hãy so sánh phạm vi dự kiến với phạm vi thực tế trong log hoặc báo cáo:

1. Xác định các thư mục chứa mã nguồn và ngôn ngữ cần phân tích. Tách rõ mã sản phẩm, mã kiểm thử, mã sinh tự động, thư viện bên thứ ba và file cấu hình.
2. Kiểm tra cấu hình đường dẫn nguồn. Đường dẫn khai báo phải tồn tại trong workspace tại thời điểm scanner chạy.
3. Kiểm tra bộ lọc include và exclude. Một mẫu loại trừ rộng có thể vô tình bỏ qua toàn bộ thư mục, package hoặc file mới.
4. Xem log để biết scanner phát hiện bao nhiêu file theo từng ngôn ngữ và có cảnh báo về file không được hỗ trợ, file bị bỏ qua hoặc thư mục rỗng hay không.
5. Chọn một vài file quan trọng trong PR và xác minh chúng xuất hiện trong danh sách file được phân tích hoặc trong chi tiết kết quả.
6. Đối chiếu số lượng và loại file với thay đổi thực tế của PR. Chênh lệch lớn cần được giải thích trước khi kết luận.

Không có một số lượng file cố định đúng cho mọi repository. Một PR tài liệu có thể không thêm file nguồn; một dự án sinh mã có thể loại trừ thư mục generated theo chủ đích. Điều quan trọng là hiểu phạm vi mong đợi, biết lý do file bị bỏ qua và ghi nhận giới hạn. Nếu một file nguồn mới trong PR không xuất hiện mà không có lý do hợp lệ, phân tích chưa đáp ứng mục tiêu.

### Những nguyên nhân thường khiến file bị bỏ sót

| Nguyên nhân | Dấu hiệu có thể thấy | Hướng xác minh |
|---|---|---|
| Sai thư mục nguồn | Scanner báo không có file hoặc số file thấp bất thường. | Kiểm tra working directory và đường dẫn nguồn sau khi checkout. |
| Mẫu exclude quá rộng | Cả package hoặc thư mục mới biến mất khỏi kết quả. | Đọc lại quy tắc loại trừ, thử đối chiếu một file cụ thể. |
| Sai phần mở rộng hoặc ngôn ngữ | File có trong workspace nhưng không xuất hiện trong phân tích. | Kiểm tra khả năng hỗ trợ ngôn ngữ và cấu hình nhận diện file. |
| Checkout thiếu nội dung | File không tồn tại tại thời điểm scanner chạy. | Kiểm tra bước checkout, submodule, sparse checkout và artifact tải về. |
| Scanner chạy sai thư mục | Log cho thấy workspace hoặc base directory khác dự kiến. | Kiểm tra thư mục hiện hành và đường dẫn truyền vào scanner. |
| File được loại trừ có chủ đích | Log ghi rõ file thuộc generated code, vendor hoặc test. | Xác nhận chính sách loại trừ và bảo đảm file đó thực sự không thuộc phạm vi cần đo. |

Việc loại trừ mã sinh tự động hoặc thư viện bên thứ ba thường hợp lý để giảm nhiễu, nhưng cấu hình phải có chủ đích. Không nên loại trừ cả một thư mục chỉ vì trong đó có vài file gây cảnh báo khó xử lý. Khi phạm vi thay đổi, hãy xem xét tác động đến số liệu và khả năng so sánh với các lần phân tích trước.

## Xác minh báo cáo kiểm thử và coverage

Phân tích mã và nhập kết quả kiểm thử là hai luồng dữ liệu liên quan nhưng khác nhau. Scanner có thể đọc mã nguồn thành công trong khi không tìm thấy báo cáo test hoặc coverage. Khi đó, cảnh báo phân tích tĩnh vẫn có thể hợp lệ, nhưng không thể kết luận về độ bao phủ kiểm thử dựa trên dữ liệu thiếu.

Để xác nhận dữ liệu kiểm thử:

- Kiểm tra bước test có thực sự chạy và hoàn tất trên cùng commit hay không.
- Xác nhận công cụ test đã tạo báo cáo ở định dạng mà scanner hỗ trợ.
- Kiểm tra đường dẫn báo cáo trong cấu hình và vị trí file sau khi test kết thúc. Đường dẫn tương đối thường phụ thuộc thư mục làm việc của bước nhập báo cáo.
- Nếu pipeline dùng artifact giữa nhiều job, xác nhận job phân tích đã tải đúng artifact của lần chạy hiện tại.
- Đọc log nhập báo cáo để tìm thông báo không tìm thấy file, không đọc được định dạng, không ánh xạ được file nguồn hoặc bỏ qua dữ liệu.
- Kiểm tra một vài file có test để xác nhận dữ liệu coverage được gắn đúng với file nguồn.

Một báo cáo coverage được tạo từ commit khác hoặc từ một tập file khác có thể làm kết quả sai lệch. Vì vậy, cần kiểm tra dấu thời gian, định danh build và commit liên quan. Nếu công cụ báo không tìm thấy báo cáo, không nên diễn giải coverage trống thành 0% hay coi điều kiện coverage đã được đáp ứng.

Ngoài ra, phân biệt **test execution report** với **coverage report**. Báo cáo thực thi test cho biết test nào chạy, đạt hay thất bại; báo cáo coverage cho biết phần mã nào được chạy trong quá trình test. Một loại báo cáo có thể tồn tại trong khi loại còn lại thiếu. Nhóm cần xác minh riêng từng loại nếu Quality Gate hoặc quy trình yêu cầu cả hai.

## Xác minh dữ liệu mã mới và thông tin SCM

Khi gate tập trung vào mã mới, dữ liệu SCM và cách xác định phạm vi thay đổi ảnh hưởng trực tiếp đến kết quả. Hãy kiểm tra:

- Nhánh PR và nhánh đích có đúng với yêu cầu đánh giá không.
- Scanner có đủ lịch sử hoặc merge base để xác định thay đổi không.
- Commit được phân tích có phải commit mới nhất của PR không.
- Các file đã sửa, thêm hoặc đổi tên có được nhận diện đúng không.
- Cấu hình định nghĩa new code (chẳng hạn từ lần phát hành trước hoặc một khoảng thời gian đã chọn) có phù hợp với chính sách của nhóm không.
- Log có cảnh báo thiếu blame, không xác định được nhánh hoặc không tính được phạm vi mã mới không.

Nếu công cụ không thể xác định phần mã mới, các điều kiện gate dựa trên new code có thể không được đánh giá theo cách nhóm mong muốn. Đừng suy luận rằng “không có issue mới” chỉ từ một trang hiển thị số issue mới bằng không. Cần xác nhận công cụ đã nhận diện được tập file thay đổi và đã áp dụng đúng định nghĩa new code.

Baseline cũng cần được hiểu đúng. Baseline là mốc để so sánh nợ kỹ thuật hiện có với phần thay đổi mới; nó không thay thế dữ liệu đầu vào và không tự bảo đảm phạm vi phân tích đúng. Nếu baseline hoặc nhánh tham chiếu bị cấu hình sai, các số liệu new code có thể thiếu hoặc phóng đại.

## Đọc metric khi dữ liệu có thể thiếu

Mỗi metric cần có dữ liệu đầu vào tương ứng. Hãy xác minh trước khi diễn giải:

| Metric | Dữ liệu cần có | Câu hỏi xác minh |
|---|---|---|
| Số issue theo rule | File nguồn được phân tích và rule đang bật. | Có file nào được phân tích? Rule có áp dụng cho ngôn ngữ đó không? |
| Coverage | Báo cáo coverage hợp lệ, khớp commit và ánh xạ được vào file nguồn. | Báo cáo có được tìm thấy và nhập thành công? File nguồn có nhận dữ liệu không? |
| Duplication | Phần mã nguồn scanner nhận diện và xử lý theo quy tắc phát hiện trùng lặp. | Có đủ file thuộc phạm vi để so sánh? Các loại file có bị loại trừ không? |
| Complexity | Cấu trúc mã nguồn được phân tích cho ngôn ngữ tương ứng. | Các file và hàm dự kiến có xuất hiện trong kết quả? |
| New code | Thông tin nhánh, commit, SCM và định nghĩa phạm vi mã mới. | Công cụ có nhận diện đúng diff và nhánh đích không? |
| Test execution | Báo cáo kết quả chạy test. | Báo cáo có được nhập và phản ánh đúng lần chạy hiện tại không? |

Không nên gộp mọi metric thành một câu “chất lượng đạt”. Một lần phân tích có thể đủ dữ liệu để đánh giá issue và complexity nhưng thiếu coverage. Khi đó, hãy kết luận riêng: phân tích tĩnh đã chạy trên phạm vi file được xác nhận; coverage chưa đủ dữ liệu để đánh giá. Cách diễn đạt này giữ lại giá trị của phần kết quả hợp lệ và chỉ rõ phần còn thiếu.

## Ví dụ: Quality Gate đạt nhưng coverage không có dữ liệu

Giả sử một PR thêm 12 file nguồn và 8 file test. Build và test đều báo thành công. Scanner hoàn tất, trang phân tích hiển thị không có issue mới và Quality Gate ở trạng thái đạt. Tuy nhiên, báo cáo coverage không xuất hiện trong kết quả.

Nhóm kiểm tra log và phát hiện job test ghi báo cáo vào thư mục `artifacts/coverage`, còn job scanner chỉ tải thư mục `reports/coverage`. Hai job chạy độc lập nên file không có mặt trong workspace của scanner. Vì không nhập được báo cáo, hệ thống không có dữ liệu coverage để tính cho PR.

Kết luận đúng trong tình huống này là: build và test đã chạy thành công theo log của chúng; kết quả phân tích tĩnh chỉ có thể được sử dụng trong phạm vi file đã xác minh; coverage của PR chưa được xác nhận. Trạng thái Quality Gate đạt cần được đọc cùng các điều kiện thực sự được đánh giá và chính sách bắt buộc về coverage của nhóm. Nếu coverage là điều kiện bắt buộc, PR chưa đủ căn cứ để hợp nhất cho đến khi báo cáo được truyền và nhập đúng.

Sau khi sửa đường dẫn artifact, nhóm chạy lại pipeline và xác minh log nhập báo cáo, số file có dữ liệu coverage cùng metric cuối cùng. Việc sửa đường dẫn giải quyết nguyên nhân của dữ liệu thiếu; nó không tự bảo đảm coverage đạt ngưỡng. Nhóm vẫn phải đọc giá trị mới và xem xét các nhánh chưa được kiểm thử.

Một ví dụ khác là scanner báo phân tích thành công nhưng chỉ phát hiện 0 file nguồn. Nếu repository dự kiến có hàng trăm file, cần dừng việc diễn giải kết quả và kiểm tra thư mục nguồn, checkout, bộ lọc và project key. “0 issue” trong một lần phân tích không đọc được mã không phải là bằng chứng mã sạch.

## Đưa bước xác minh vào CI

Có thể tổ chức pipeline thành các bước có thể quan sát và kiểm tra độc lập. Ví dụ dưới đây là pseudocode, cần thay bằng lệnh và cơ chế artifact của nền tảng CI đang sử dụng:

```yaml
pull_request:
  steps:
    - run: checkout-source-and-required-history
    - run: build
    - run: run-tests-and-export-reports
    - run: verify-expected-source-files-exist
    - run: verify-test-and-coverage-artifacts-exist
    - run: run-code-quality-analysis
    - run: verify-analysis-project-branch-and-commit
    - run: verify-source-files-were-analysed
    - run: verify-required-reports-were-imported
    - run: evaluate-quality-gate
```

Các bước `verify-*` không nhất thiết phải là công cụ riêng. Chúng có thể là kiểm tra script, điều kiện pipeline, bước xác nhận artifact hoặc kiểm tra log do scanner cung cấp. Mục tiêu là làm cho việc thiếu dữ liệu trở thành trạng thái có thể nhận biết và xử lý.

Một số kiểm tra nên được tự động hóa:

- Dừng nếu thư mục nguồn bắt buộc không tồn tại hoặc không có file trong một project vốn phải có mã nguồn.
- So sánh số file được phân tích với phạm vi dự kiến hoặc với diff của PR; yêu cầu giải thích khi chênh lệch vượt ngưỡng hợp lý của nhóm.
- Dừng hoặc đánh dấu kết quả chưa hợp lệ nếu báo cáo bắt buộc không tồn tại, không đọc được hoặc không khớp commit.
- Kiểm tra project, branch, PR và commit trong metadata kết quả.
- Xác nhận Quality Gate đã đánh giá những điều kiện bắt buộc, thay vì chỉ đọc trạng thái tổng quát.

Không phải mọi dự án đều cần cùng một điều kiện. PR chỉ sửa tài liệu có thể không cần coverage mới; một repository chứa nhiều ngôn ngữ có thể cần xác minh riêng theo module. Điều kiện xác minh phải phản ánh phạm vi dự án và chính sách của nhóm, tránh biến số liệu kỳ vọng thành con số cứng không có căn cứ.

## Quy trình xử lý khi dữ liệu không hợp lệ

Khi phát hiện thiếu hoặc sai dữ liệu, hãy xử lý theo thứ tự:

1. **Khoanh vùng loại dữ liệu:** file nguồn, test report, coverage, SCM metadata hay định danh project/branch/commit.
2. **Tìm bước đầu tiên bị đứt:** checkout, build, test, xuất artifact, tải artifact, scanner discovery, import report hay xử lý kết quả phía máy chủ.
3. **Xác minh bằng bằng chứng:** xem đường dẫn thực tế, log, số lượng file, tên commit và thông báo nhập báo cáo. Tránh sửa nhiều cấu hình cùng lúc khiến khó xác định nguyên nhân.
4. **Sửa đúng nguồn:** điều chỉnh đường dẫn, thứ tự job, artifact, include/exclude hoặc thông tin SCM theo nguyên nhân đã xác nhận.
5. **Chạy lại trên cùng phiên bản cần đánh giá:** bảo đảm kết quả mới gắn với đúng commit và PR.
6. **Xác nhận lại dữ liệu:** kiểm tra file được phân tích, báo cáo được nhập, metric có giá trị và gate đã đánh giá các điều kiện bắt buộc.
7. **Ghi nhận giới hạn hoặc ngoại lệ:** nếu một loại dữ liệu không áp dụng, ghi rõ lý do, phạm vi và người chấp thuận theo quy trình của nhóm.

Nếu nguyên nhân nằm ở hạ tầng CI, hãy phân biệt với lỗi trong mã sản phẩm. Pipeline có thể cần retry khi dịch vụ phân tích tạm thời gián đoạn, nhưng retry không thay thế việc kiểm tra dữ liệu. Nếu lần chạy sau vẫn thiếu file hoặc báo cáo, trạng thái phải tiếp tục được xem là chưa đủ căn cứ.

## Checklist trước khi kết luận chất lượng

Trước khi chấp nhận kết quả phân tích của một PR, reviewer hoặc người phụ trách CI có thể xác nhận các câu hỏi sau:

- [ ] Đúng repository, project, nhánh nguồn, nhánh đích và commit cần đánh giá.
- [ ] Workspace có đủ mã nguồn và lịch sử SCM cần thiết.
- [ ] Thư mục nguồn, ngôn ngữ và bộ lọc include/exclude đúng với phạm vi dự kiến.
- [ ] File mới hoặc file quan trọng trong PR thực sự xuất hiện trong phạm vi phân tích.
- [ ] Mọi file bị loại trừ đều có lý do phù hợp và được ghi nhận.
- [ ] Test đã chạy trên đúng commit và trạng thái thực thi được xác nhận.
- [ ] Báo cáo coverage bắt buộc tồn tại, được nhập và ánh xạ vào file nguồn.
- [ ] Báo cáo test execution được nhập nếu quy trình yêu cầu.
- [ ] Công cụ nhận diện đúng phạm vi new code và nhánh tham chiếu.
- [ ] Log không có lỗi hoặc cảnh báo chưa xử lý về file bị bỏ qua hay báo cáo không đọc được.
- [ ] Quality Gate đã đánh giá các điều kiện bắt buộc với dữ liệu hợp lệ.

Checklist không thay thế việc xem log và báo cáo. Nó giúp reviewer đặt đúng câu hỏi và lưu lại bằng chứng cho quyết định. Với thay đổi nhỏ, một số mục có thể không áp dụng; cần ghi rõ điều đó thay vì bỏ qua mà không giải thích.

## Trách nhiệm và cải tiến theo bằng chứng

Người viết PR cần mô tả phạm vi thay đổi và cách kiểm thử. Người duy trì CI chịu trách nhiệm bảo đảm checkout, build, artifact và scanner hoạt động đúng. Người quản lý Quality Profile hoặc Quality Gate cần biết những loại dữ liệu nào là bắt buộc và điều kiện nào được đánh giá. Reviewer xác nhận kết quả có phản ánh đúng thay đổi trước khi chấp thuận.

Nhóm nên theo dõi các dấu hiệu về độ tin cậy của dữ liệu: số lần scanner không tìm thấy file, số lần báo cáo coverage bị thiếu, tỷ lệ pipeline phải chạy lại do lỗi artifact, cảnh báo về SCM metadata và chênh lệch bất thường giữa số file thay đổi với số file được phân tích. Các số liệu này cho biết quy trình đo chất lượng có đáng tin hay không. Nếu nhóm chỉ theo dõi số issue và coverage mà không theo dõi chất lượng dữ liệu đầu vào, những lỗi cấu hình có thể kéo dài mà không được phát hiện.

Khi kết quả không đủ dữ liệu, hãy nói rõ phần nào đã được xác minh, phần nào chưa thể kết luận và bước tiếp theo để bổ sung bằng chứng. Cách làm này giúp tránh hai sai lầm: xem thiếu dữ liệu như không có vấn đề, hoặc bác bỏ toàn bộ kết quả dù một phần phân tích vẫn hợp lệ. Chỉ khi đúng mã nguồn, đúng phạm vi, đúng báo cáo và đúng commit được xác nhận, nhóm mới có cơ sở sử dụng cảnh báo, coverage, duplication, complexity và Quality Gate để đưa ra quyết định về chất lượng mã.
