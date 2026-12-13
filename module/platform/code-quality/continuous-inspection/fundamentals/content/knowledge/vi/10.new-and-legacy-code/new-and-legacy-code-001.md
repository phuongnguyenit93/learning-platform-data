# Vì sao nên kiểm soát chất lượng phần thay đổi

Trong một repository lâu năm, mã nguồn thường chứa cả chức năng mới, phần đang được phát triển và những khu vực đã tồn tại nhiều năm. Một số khu vực có thể còn bug, code smell, mã trùng lặp hoặc test chưa đầy đủ. Nếu yêu cầu mọi dòng mã cũ phải đạt toàn bộ tiêu chuẩn mới ngay lập tức, phần lớn pull request (PR) có thể bị chặn bởi nợ kỹ thuật không liên quan đến thay đổi hiện tại. Nhóm sẽ khó cải thiện từng bước và có nguy cơ trì hoãn việc đưa kiểm tra chất lượng vào quy trình.

Một cách tiếp cận thực tế là kiểm soát nghiêm phần mã mới hoặc phần thay đổi trong mỗi PR, đồng thời quản lý rủi ro của mã cũ bằng kế hoạch riêng. Mỗi thay đổi cần giữ chất lượng ở mức đã thống nhất, không tạo thêm bug hay nợ kỹ thuật mới và cải thiện phần mã liên quan khi có thể. Những vấn đề cũ vẫn cần được ghi nhận, ưu tiên theo rủi ro và xử lý theo lộ trình.

## Phân biệt mã mới, mã thay đổi và mã cũ

Ba khái niệm này có liên quan nhưng không hoàn toàn giống nhau:

- **Mã mới (new code):** phần mã được thêm vào trong một khoảng hoặc phạm vi so sánh được xác định, chẳng hạn kể từ lần phát hành trước hoặc kể từ điểm chung với nhánh đích của PR.
- **Mã thay đổi (changed code):** phần mã có nội dung được sửa trong một PR hoặc commit. Nó có thể gồm dòng mới, dòng được chỉnh sửa và các phần cấu trúc bị thay đổi.
- **Mã cũ (legacy code):** phần mã đã tồn tại trước baseline đang dùng. Mã cũ có thể ổn định và được kiểm thử tốt, nhưng cũng có thể chứa nợ kỹ thuật hoặc rủi ro chưa được xử lý.

Một file cũ được sửa không đồng nghĩa toàn bộ file trở thành mã mới. Tùy công cụ, phạm vi new code có thể chỉ tính dòng được thêm hoặc sửa, toàn bộ hàm chứa dòng thay đổi, hoặc các file được đánh dấu là mới trong một khoảng thời gian. Vì vậy, cần đọc cách scanner xác định phạm vi trước khi diễn giải metric hay Quality Gate.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Mã mới | Phần nào xuất hiện kể từ baseline? | Một hàm mới được thêm vào module đơn hàng. |
| Mã thay đổi | Phần nào bị tác động trong PR này? | Một điều kiện trong hàm cũ được sửa để xử lý dữ liệu rỗng. |
| Mã cũ | Phần nào đã tồn tại trước baseline? | Một module báo cáo có từ nhiều năm trước và còn các cảnh báo chưa xử lý. |

Phân biệt rõ giúp nhóm tránh hai cách hiểu sai: coi mọi finding trong file cũ là lỗi do PR hiện tại tạo ra, hoặc bỏ qua rủi ro cũ chỉ vì gate của PR chỉ đánh giá mã mới.

## Vì sao tập trung kiểm soát phần thay đổi?

### Ngăn nợ kỹ thuật tăng thêm

Nếu mỗi PR giữ phần mã mới đạt chuẩn, chất lượng không tiếp tục suy giảm theo từng thay đổi. Nhóm có thể đặt yêu cầu như không thêm bug hoặc vulnerability nghiêm trọng, bổ sung test cho logic mới, kiểm soát duplication mới và giữ complexity trong giới hạn có thể review.

Điều này tạo ra một quy tắc làm việc dễ áp dụng: người thay đổi mã chịu trách nhiệm không đưa thêm vấn đề mới vào repository. Nhóm có thể nâng chuẩn dần khi đã có dữ liệu và kinh nghiệm xử lý.

### Phản hồi nhanh và gắn với người tạo thay đổi

Finding xuất hiện ngay trên PR thường dễ điều tra hơn finding được phát hiện nhiều tháng sau. Người viết còn nhớ mục tiêu, dữ liệu đầu vào và quyết định thiết kế. Reviewer cũng có thể xem cảnh báo trong cùng diff, xác định tác động và yêu cầu test bổ sung trước khi hợp nhất.

Khi finding được gắn với commit và PR, nhóm có thể xác định chính xác thay đổi tạo ra vấn đề, theo dõi thời gian xử lý và cải thiện rule nếu cảnh báo không hữu ích.

### Tránh biến việc cải thiện thành một đợt đại tu bắt buộc

Một repository lớn có thể có hàng nghìn finding lịch sử. Nếu áp Quality Gate mới lên toàn bộ mã ngay lập tức, nhóm có thể phải sửa nhiều khu vực không liên quan đến mục tiêu PR. Thay đổi nhỏ trở nên khó hợp nhất, phạm vi review mở rộng và rủi ro regression tăng.

Kiểm soát mã mới giúp triển khai chính sách theo từng bước. Nợ kỹ thuật cũ được đo và ưu tiên riêng, thay vì biến mọi PR thành một dự án refactor toàn hệ thống.

### Tạo dữ liệu để cải thiện có bằng chứng

Khi theo dõi chất lượng mã mới qua nhiều PR, nhóm có thể biết rule nào phát hiện vấn đề hữu ích, metric nào biến động, module nào thường phát sinh lỗi và thời gian xử lý có phù hợp không. Dữ liệu đó giúp hiệu chỉnh Quality Profile, Quality Gate và kế hoạch cải thiện mã cũ.

## Baseline quyết định phần nào được xem là mới

Baseline là mốc tham chiếu để xác định phần mã mới và so sánh chất lượng. Có một số cách xác định thường gặp:

- **So với nhánh đích của PR:** dùng merge base hoặc thông tin nhánh đích để xác định thay đổi của nhánh nguồn. Cách này phù hợp với kiểm tra trên PR nếu metadata SCM chính xác.
- **So với lần phát hành trước:** xem mã xuất hiện kể từ một phiên bản đã phát hành. Cách này hữu ích khi theo dõi chất lượng giữa các release.
- **Theo khoảng thời gian:** xem mã được thêm hoặc sửa sau một ngày mốc. Cách này có thể phù hợp với nhóm không phát hành theo lịch cố định, nhưng cần quản lý thay đổi thời gian và nhánh.
- **Theo baseline được chốt:** lưu một commit hoặc snapshot làm mốc để theo dõi nợ kỹ thuật và tiến độ cải thiện.

Không có cách nào tự động phù hợp cho mọi dự án. Hãy chọn định nghĩa khớp với nhịp phát triển và cách nhóm quản lý nhánh. Cần ghi lại baseline, source SHA, target SHA hoặc release tương ứng để người khác hiểu vì sao một dòng được tính là mới.

### Baseline phải ổn định và có thể truy vết

Nếu nhánh đích thay đổi, merge base thay đổi hoặc PR được rebase, phạm vi new code có thể thay đổi. Nếu scanner dùng nhầm commit hoặc thiếu lịch sử Git, một số dòng có thể bị phân loại sai. Kết quả phân tích vì vậy cần gắn với đúng commit và định nghĩa baseline.

Khi thay đổi baseline, hãy ghi nhận ngày hiệu lực, commit hoặc release tham chiếu, lý do và tác động đến số liệu. Không nên thay baseline chỉ để làm số finding mới giảm xuống hoặc khiến gate chuyển sang đạt.

## Quality Gate cho mã mới

Quality Gate của mã mới tập trung vào điều kiện mà PR có thể kiểm soát trực tiếp. Một cấu hình minh họa có thể gồm:

| Điều kiện | Mục tiêu kiểm soát | Cách xem xét |
|---|---|---|
| Bug mới nghiêm trọng | Không đưa lỗi có tác động lớn vào nhánh chính. | Xác minh finding, luồng thực thi và test liên quan. |
| Vulnerability mới | Không tạo thêm điểm yếu bảo mật. | Kiểm tra nguồn dữ liệu, điểm sử dụng, quyền truy cập và biện pháp bảo vệ. |
| Coverage mã mới | Có test cho phần logic được thêm hoặc thay đổi. | Xem line/branch coverage cùng assertion và trường hợp biên. |
| Duplication mới | Tránh sao chép logic không cần thiết. | Kiểm tra khối trùng lặp và ranh giới nghiệp vụ trước khi refactor. |
| Complexity mới | Giữ logic đủ dễ hiểu và kiểm thử. | Xem hàm vượt ngưỡng, nhánh lồng nhau và trách nhiệm của hàm. |
| Dữ liệu phân tích | Đảm bảo gate dựa trên báo cáo hợp lệ. | Xác nhận scanner đọc đúng file, report và commit. |

Ngưỡng cụ thể phải dựa trên rủi ro và dữ liệu của dự án. Một module xử lý xác thực hoặc giao dịch có thể cần test nhánh và review chuyên môn nghiêm ngặt hơn một module chuyển đổi định dạng. Coverage cao không chứng minh test đúng; complexity thấp không chứng minh thiết kế tốt. Reviewer vẫn cần đọc thay đổi và kiểm tra hành vi.

### Chất lượng của phần mã được sửa

Khi PR sửa một hàm cũ, công cụ có thể đánh giá các dòng thay đổi, toàn bộ hàm hoặc cả file tùy cách tính. Nếu một hàm có sẵn complexity cao và PR chỉ sửa một điều kiện nhỏ, gate có thể vẫn hiển thị chỉ số của toàn hàm. Nhóm cần hiểu quy tắc đo để tránh quy kết toàn bộ độ phức tạp lịch sử cho thay đổi hiện tại.

Một nguyên tắc hữu ích là không làm phần mã liên quan xấu đi và cải thiện khi chi phí, rủi ro refactor hợp lý. Ví dụ, nếu đang sửa hàm xử lý đơn hàng có nhiều nhánh, có thể bổ sung test cho nhánh mới và tách một phần logic nếu việc đó giúp kiểm soát thay đổi. Không nhất thiết phải tái cấu trúc toàn module trong cùng PR.

## Mã cũ vẫn cần được quản lý

Chỉ kiểm soát mã mới không có nghĩa bỏ qua mã cũ. Những finding lịch sử có thể gây sự cố, lộ dữ liệu hoặc làm chậm thay đổi trong tương lai. Nhóm cần một luồng quản lý riêng cho nợ kỹ thuật và rủi ro tồn đọng.

### Lập danh mục và phân loại nợ kỹ thuật

Có thể phân nhóm mã cũ theo:

- **Rủi ro bảo mật:** vulnerability đã xác nhận, vùng mã nhạy cảm, thiếu kiểm soát quyền hoặc xử lý dữ liệu không tin cậy.
- **Rủi ro tính đúng đắn:** bug có thể gây sai dữ liệu, mất dữ liệu hoặc làm gián đoạn chức năng.
- **Khả năng bảo trì:** complexity cao, logic trùng lặp, module có trách nhiệm không rõ hoặc thiếu test.
- **Độ tin cậy của dữ liệu:** vùng mã chưa được phân tích đầy đủ, thiếu báo cáo coverage hoặc chưa xác định được chủ sở hữu.

Mỗi vấn đề nên có vị trí, loại finding, severity, phạm vi ảnh hưởng, owner và trạng thái xử lý. Không nên chỉ dùng tổng số code smell để xếp hạng module; một số vấn đề có tác động nhỏ, trong khi một lỗ hổng đơn lẻ có thể rất nghiêm trọng.

### Ưu tiên theo rủi ro và mức độ sử dụng

Khi lập kế hoạch xử lý mã cũ, hãy xem xét:

1. Mức độ nghiêm trọng và khả năng khai thác hoặc kích hoạt.
2. Số người dùng, luồng nghiệp vụ và dữ liệu bị ảnh hưởng.
3. Mức độ phơi bày của module và các thành phần gọi nó.
4. Tần suất thay đổi: module thường xuyên sửa có thể tạo nhiều cơ hội xử lý nợ kỹ thuật.
5. Chi phí và rủi ro của việc sửa, bao gồm khả năng regression và mức test hiện có.
6. Cam kết tuân thủ, phát hành hoặc thời hạn khắc phục đã được tổ chức thống nhất.

Vulnerability nghiêm trọng cần được xử lý theo quy trình bảo mật ngay cả khi nằm ngoài phạm vi mã mới. Bug gây sai dữ liệu hoặc ảnh hưởng chức năng quan trọng cũng cần owner và thời hạn. Code smell ít rủi ro có thể được xử lý khi module được thay đổi hoặc đưa vào kế hoạch cải thiện theo quý.

### Đặt mục tiêu cải thiện riêng cho mã cũ

Nhóm có thể theo dõi các mục tiêu như giảm số vulnerability tồn đọng, tăng coverage của module quan trọng, giảm số hàm vượt ngưỡng complexity hoặc xử lý các khối duplication lớn. Mục tiêu nên có baseline, owner, thời hạn và cách xác nhận.

Không nên chỉ đặt mục tiêu giảm tổng số finding. Số finding có thể giảm do thay đổi profile hoặc loại trừ file mà không có vấn đề nào được sửa. Hãy theo dõi commit khắc phục, test, thay đổi metric và lý do đóng finding để chứng minh tiến độ thực.

## Cải thiện mã cũ khi đang thay đổi: nguyên tắc “để lại tốt hơn”

Khi chạm vào một khu vực mã cũ, nhóm có thể cải thiện vừa đủ để thay đổi mới an toàn và dễ hiểu hơn. Cách làm này đôi khi được gọi là nguyên tắc “boy scout”: cố gắng để khu vực vừa sửa tốt hơn một chút so với trước.

Ví dụ, khi thêm một nhánh xử lý trạng thái đơn hàng:

- Bổ sung test cho trạng thái mới và các trạng thái lân cận.
- Làm rõ tên biến hoặc điều kiện đang gây hiểu nhầm.
- Tránh sao chép logic kiểm tra quyền đã tồn tại.
- Tách một hàm nhỏ nếu điều đó làm luồng xử lý dễ kiểm thử hơn.
- Sửa finding cũ gần vị trí đang thay đổi nếu nguyên nhân liên quan và phạm vi vẫn an toàn.

Tuy nhiên, không nên mở rộng mọi PR thành một đợt refactor lớn. Mỗi thay đổi bổ sung làm tăng diff, phạm vi review và khả năng regression. Nếu phát hiện nợ kỹ thuật không liên quan, ghi ticket, gắn owner và liên kết với PR để xử lý sau. Với vấn đề nghiêm trọng có rủi ro tức thời, cần đánh giá lại phạm vi và ưu tiên xử lý ngay theo quy trình của nhóm.

## Quy trình kiểm tra mã mới trong pull request

Một quy trình có thể áp dụng cho từng PR:

1. **Xác định mục tiêu và phạm vi:** PR mô tả chức năng, file hoặc module bị ảnh hưởng, yêu cầu liên quan và cách kiểm thử.
2. **Xác nhận baseline:** CI checkout đúng source commit và nhánh đích, có đủ metadata SCM để xác định phần thay đổi.
3. **Chạy kiểm thử:** thực thi unit/integration test phù hợp và tạo báo cáo coverage trên cùng commit.
4. **Phân tích mã:** scanner dùng Quality Profile và cấu hình đã thống nhất, xác định findings và metric của mã mới.
5. **Đánh giá Quality Gate:** kiểm tra điều kiện bắt buộc, trạng thái dữ liệu và lý do đạt/trượt.
6. **Review phần thay đổi:** reviewer xem logic nghiệp vụ, kiến trúc, test và các findings liên quan; xác định nợ kỹ thuật cũ nào cần xử lý trong PR.
7. **Sửa và xác nhận lại:** người viết cập nhật mã, CI phân tích lại commit mới và reviewer xác nhận các nhận xét đã được giải quyết.
8. **Ghi nhận việc tồn đọng:** vấn đề mã cũ chưa xử lý được chuyển vào backlog với owner, ưu tiên và liên kết tới module hoặc PR.

```text
PR thay đổi mã
      |
      v
Xác định baseline và diff
      |
      v
Test + coverage + phân tích mã
      |
      v
Quality Gate cho phần mới
      |
      v
Review hành vi và findings
      |
  +---+---+
  |       |
Đạt     Cần sửa
  |       |
  |    Cập nhật mã/test
  |       |
  |    Chạy lại CI
  |       |
  +---<---+
      |
      v
Hợp nhất và ghi nhận nợ cũ
      |
      v
Kế hoạch cải thiện mã cũ
```

Trạng thái gate và review phải thuộc cùng phiên bản mã. Nếu PR có commit mới, kết quả của commit cũ không đủ để chứng minh phiên bản mới đạt chuẩn.

## Ví dụ: thêm chức năng vào module cũ có nhiều cảnh báo

Giả sử nhóm cần bổ sung chức năng lọc đơn hàng cho một module đã tồn tại nhiều năm. Báo cáo toàn module đang có nhiều code smell, coverage tổng thể thấp và một số hàm complexity cao. PR chỉ thêm bộ lọc theo trạng thái.

Nhóm có thể xử lý như sau:

| Vấn đề | Phạm vi | Cách xử lý |
|---|---|---|
| Test cho logic lọc mới chưa đủ | Mã mới | Bổ sung test cho trạng thái hợp lệ, không có kết quả và dữ liệu đầu vào không hợp lệ. |
| Một nhánh mới có thể truy cập dữ liệu null | Mã mới | Sửa logic và xác nhận bằng test cùng phân tích. |
| Hàm cũ có complexity cao | Mã cũ, có liên quan | Đánh giá xem thay đổi mới có làm hàm khó hiểu hơn không; tách logic nhỏ nếu an toàn và hữu ích. |
| Nhiều code smell ở các hàm không liên quan | Mã cũ | Ghi vào backlog, xếp ưu tiên theo mức sử dụng và rủi ro. |
| Vulnerability nghiêm trọng ở module khác | Mã cũ, rủi ro cao | Chuyển ngay cho owner bảo mật theo quy trình xử lý, không chờ PR này. |

Quality Gate đánh giá phần mã mới theo chính sách của nhóm. PR có thể được hợp nhất nếu các điều kiện bắt buộc đạt, review hoàn tất và không có rủi ro nghiêm trọng liên quan chưa được xử lý. Backlog vẫn theo dõi các finding cũ và có kế hoạch riêng. Cách này giúp PR không bị gánh toàn bộ nợ kỹ thuật lịch sử, đồng thời không để vấn đề bảo mật nghiêm trọng bị bỏ quên.

## Các metric cần đọc theo phạm vi

Khi xem dashboard, hãy tách chỉ số mã mới và toàn bộ mã:

| Metric | Trên mã mới | Trên toàn bộ mã |
|---|---|---|
| Bug/vulnerability | Theo dõi vấn đề phát sinh trong thay đổi hiện tại. | Theo dõi rủi ro tồn đọng và tình trạng khắc phục lịch sử. |
| Coverage | Xem test có bao phủ logic được thêm hoặc sửa không. | Đánh giá khoảng trống kiểm thử của hệ thống và module. |
| Duplication | Ngăn PR tạo thêm logic sao chép không cần thiết. | Xác định khu vực có nợ kỹ thuật do lặp lại lâu dài. |
| Complexity | Giữ hàm mới hoặc phần được sửa đủ dễ hiểu. | Tìm điểm nóng cần refactor theo mức độ sử dụng và rủi ro. |

Không nên so sánh phần trăm của hai phạm vi nếu định nghĩa hoặc mẫu số khác nhau. Với coverage, cần biết số dòng hoặc nhánh có thể đo; với duplication, cần biết cách công cụ đếm khối trùng lặp; với complexity, cần xem phân bố theo hàm thay vì chỉ nhìn trung bình. Khi file cũ được sửa, hãy xác minh công cụ tính phần thay đổi ở cấp dòng, hàm hay file.

Một PR nhỏ có thể có tỷ lệ coverage dao động mạnh vì mẫu số nhỏ. Trong trường hợp đó, xem thêm số dòng có thể thực thi, nhánh nghiệp vụ và test quan trọng. Nếu không có dòng thực thi hoặc dữ liệu coverage không được nhập, trạng thái cần được biểu diễn là không áp dụng hoặc thiếu dữ liệu, không tự động xem là 0% hay 100%.

## Quản lý ngoại lệ và tránh lạm dụng baseline

Có thể có lý do chính đáng để chưa đáp ứng một điều kiện của mã mới, ví dụ thay đổi khẩn cấp hoặc giới hạn kỹ thuật tạm thời. Ngoại lệ cần có:

- Điều kiện gate chưa đạt và bằng chứng liên quan.
- Lý do chấp nhận rủi ro và phạm vi bị ảnh hưởng.
- Người có thẩm quyền phê duyệt.
- Biện pháp giảm thiểu, owner và thời hạn xem xét lại.
- Ticket hoặc kế hoạch xử lý nếu vấn đề được hoãn.

Baseline không nên được dịch chuyển tùy tiện để làm findings biến mất. Không nên thay định nghĩa mã mới chỉ vì một PR có nhiều cảnh báo. Nếu baseline phải đổi do phát hành, tái cấu trúc nhánh hoặc thay đổi cách đo, hãy ghi lại commit tham chiếu và giải thích ảnh hưởng đến số liệu.

Tương tự, không nên loại trừ cả file hoặc module chỉ để gate đạt. Nếu một file thực sự không thuộc phạm vi phân tích, ghi rõ lý do và áp dụng quy tắc nhất quán. Nếu file có mã sản phẩm nhưng chứa nhiều finding, cần xử lý theo rủi ro hoặc điều chỉnh profile một cách có kiểm soát.

## Theo dõi hiệu quả của cách tiếp cận

Để biết việc tập trung vào phần thay đổi có đem lại kết quả, nhóm có thể theo dõi:

- Số bug và vulnerability mới được phát hiện trước khi hợp nhất.
- Tỷ lệ PR đạt gate ngay lần đầu và nguyên nhân thất bại phổ biến.
- Coverage và duplication của mã mới qua các snapshot.
- Số hàm mới vượt ngưỡng complexity.
- Thời gian từ lúc finding xuất hiện đến khi được xác nhận hoặc sửa.
- Số finding cũ nghiêm trọng còn mở, tuổi của finding và tiến độ xử lý.
- Số lỗi được phát hiện sau hợp nhất có liên quan đến thay đổi gần đây.

Không nên dùng tỷ lệ PR đạt gate làm thước đo duy nhất. Nếu tỷ lệ đạt tăng vì ngưỡng bị nới lỏng hoặc rule bị tắt, chất lượng có thể không cải thiện. Hãy đọc chỉ số cùng lịch sử cấu hình, kết quả sự cố, audit findings và bằng chứng sửa lỗi.

## Checklist kiểm soát mã mới và mã cũ

- [ ] Định nghĩa new code và baseline được thống nhất, ghi lại và truy vết được.
- [ ] CI phân tích đúng source commit, nhánh đích và phạm vi file của PR.
- [ ] Gate tập trung vào các điều kiện có thể kiểm soát trong thay đổi hiện tại.
- [ ] Bug và vulnerability mới được xác minh theo rủi ro và mức độ nghiêm trọng.
- [ ] Coverage có báo cáo hợp lệ và test xác nhận hành vi, không chỉ chạy qua dòng mã.
- [ ] Duplication và complexity được đọc theo đúng đơn vị và phạm vi đo.
- [ ] Khi sửa mã cũ, nhóm không làm chất lượng phần liên quan xấu đi và cải thiện khi phù hợp.
- [ ] Findings cũ có owner, mức ưu tiên và kế hoạch xử lý riêng.
- [ ] Rủi ro bảo mật hoặc lỗi nghiêm trọng cũ không bị trì hoãn chỉ vì nằm ngoài new code.
- [ ] Ngoại lệ và thay đổi baseline có lý do, người phê duyệt và dấu vết kiểm tra.
- [ ] Dashboard tách số liệu mã mới khỏi toàn bộ mã và thể hiện dữ liệu thiếu.

Kiểm soát chất lượng phần thay đổi giúp nhóm ngăn nợ kỹ thuật tăng thêm, nhận phản hồi khi bối cảnh còn rõ và áp dụng tiêu chuẩn mới mà không buộc mọi PR phải giải quyết toàn bộ lịch sử. Cùng lúc, mã cũ cần được phân loại, ưu tiên và cải thiện theo rủi ro. Khi baseline được quản lý rõ, gate tập trung vào mã mới và backlog legacy có owner cùng thời hạn, nhóm có thể cải thiện chất lượng liên tục qua từng commit mà vẫn kiểm soát được các vấn đề tồn đọng.
