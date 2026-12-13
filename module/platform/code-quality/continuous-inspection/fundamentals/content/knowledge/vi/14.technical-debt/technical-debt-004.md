# Phân biệt nợ có chủ đích và sai sót chưa được nhận diện

Nợ kỹ thuật (technical debt) là chi phí phát sinh trong tương lai khi nhóm chọn hoặc để lại một cách triển khai khiến việc hiểu, sửa đổi, kiểm thử hay vận hành phần mềm tốn công hơn mức cần thiết. Có khoản nợ được nhóm nhận biết và chấp nhận có chủ đích để đáp ứng một mục tiêu trước mắt. Cũng có khoản nợ tích lũy ngoài dự kiến do thiếu hiểu biết, thiếu phản hồi hoặc hệ thống thay đổi theo thời gian. Hai loại này cần cách quản lý khác nhau.

Một điểm cần phân biệt là nợ kỹ thuật không đồng nghĩa với mọi lỗi phần mềm. Một lỗi làm hệ thống trả kết quả sai là khiếm khuyết chức năng cần được đánh giá theo mức độ ảnh hưởng và xử lý như lỗi. Nợ kỹ thuật thường nói đến chi phí bảo trì hoặc rủi ro tương lai do cấu trúc, thiết kế, kiểm thử hay quy trình. Một sai sót chưa được nhận diện có thể là nợ kỹ thuật chưa được biết đến, cũng có thể là lỗi tiềm ẩn; cần kiểm tra hành vi thực tế trước khi phân loại.

Trong quy trình đánh giá chất lượng mã liên tục, rule, quality profile, quality gate và các chỉ số coverage, duplication, complexity cung cấp bằng chứng để phát hiện vấn đề. Chúng không tự cho biết nhóm đã cố ý chấp nhận khoản nợ hay chưa. Việc phân loại cần kết hợp lịch sử quyết định, ngữ cảnh nghiệp vụ, tác động và trao đổi trong pull request (PR).

## 1. Hiểu nợ kỹ thuật và chi phí phải trả

Ẩn dụ “nợ” giúp diễn đạt một lựa chọn kỹ thuật có chi phí trả sau. Nhóm có thể chọn giải pháp đơn giản, nhanh hoặc tạm thời để đạt mục tiêu hiện tại. Nếu giải pháp đó làm các thay đổi sau này khó hơn, nhóm sẽ phải trả thêm công sức để hiểu, sửa, kiểm thử hoặc thay thế nó.

Có thể phân biệt hai thành phần:

- **Phần gốc (principal):** công việc cần làm để cải thiện hoặc thay thế thiết kế hiện tại, chẳng hạn loại bỏ logic trùng lặp, tách một module phụ thuộc chặt hoặc bổ sung khả năng kiểm thử.
- **Lãi (interest):** chi phí phát sinh mỗi lần nhóm tiếp tục làm việc trên khu vực có nợ, chẳng hạn phải sửa nhiều nơi, mất thêm thời gian review, kiểm thử lâu hơn hoặc dễ gây hồi quy.

Ví dụ, hai API cùng sao chép quy tắc tính phí giao hàng. Phần gốc có thể là đưa quy tắc chung vào một policy có ranh giới rõ. Lãi xuất hiện mỗi lần chính sách thay đổi: nhóm phải tìm cả hai API, cập nhật và kiểm thử từng nơi; nếu bỏ sót một nơi, kết quả có thể không nhất quán.

Không phải mọi giải pháp chưa hoàn hảo đều là nợ cần trả ngay. Một quyết định đơn giản có thể hoàn toàn phù hợp với quy mô và yêu cầu hiện tại. Nợ chỉ đáng quản lý khi có chi phí hoặc rủi ro đáng kể so với lợi ích của việc giữ nguyên.

## 2. Nợ kỹ thuật có chủ đích

Nợ có chủ đích (intentional technical debt) xuất hiện khi nhóm nhận ra một giải pháp có hạn chế, hiểu hệ quả chính và vẫn chọn nó vì lợi ích ngắn hạn hoặc vì một ràng buộc cụ thể. Ví dụ, nhóm triển khai một luồng mới bằng một adapter tạm thời để kịp tích hợp với đối tác, trong khi hợp đồng API cuối cùng chưa ổn định.

Một khoản nợ có chủ đích cần có bằng chứng cho thấy quyết định đã được nhận diện và chấp thuận. Tối thiểu nên ghi lại:

- **Vấn đề và lựa chọn:** phần nào đang được làm tạm, giải pháp hiện tại là gì và phương án bền vững hơn là gì.
- **Lý do chấp nhận:** thời hạn phát hành, giới hạn nguồn lực, phụ thuộc bên ngoài hoặc nhu cầu kiểm chứng giả thuyết.
- **Phạm vi ảnh hưởng:** module, API, dữ liệu, nhóm người dùng và luồng nghiệp vụ có thể bị tác động.
- **Rủi ro và lãi dự kiến:** chi phí có thể tăng ở những thay đổi tiếp theo, khả năng hồi quy hoặc hạn chế vận hành.
- **Chủ sở hữu:** người hoặc nhóm chịu trách nhiệm theo dõi khoản nợ.
- **Điều kiện xem xét lại:** ngày rà soát, sự kiện kích hoạt hoặc điều kiện cần đạt để trả nợ.
- **Cách xác minh:** test, metric, log, tiêu chí chấp nhận hoặc bước triển khai cần có khi hoàn tất.

Một ghi chú như “sẽ refactor sau” không đủ để quản lý nợ. Nếu không có phạm vi, chủ sở hữu và thời điểm xem xét, khoản nợ dễ trở thành công việc bị quên. Có thể ghi nhận quyết định trong ADR, ticket kỹ thuật hoặc phần mô tả PR theo quy ước của dự án.

### Ví dụ: adapter tạm thời cho đối tác

Một đối tác chưa hoàn tất API chuẩn, nhưng dự án cần thử nghiệm luồng tích hợp. Nhóm chọn adapter tạm thời để ánh xạ định dạng hiện tại sang mô hình nội bộ. Quyết định này có thể chấp nhận nếu:

- PR ghi rõ adapter chỉ phục vụ giai đoạn thử nghiệm.
- Phạm vi sử dụng được giới hạn ở một tích hợp và không lan vào logic nghiệp vụ cốt lõi.
- Có test cho ánh xạ dữ liệu và các trường hợp lỗi.
- Nhóm đối tác hoặc nhóm tích hợp là chủ sở hữu việc thay adapter.
- Có điều kiện chuyển đổi, chẳng hạn khi API chính thức được công bố và môi trường kiểm thử sẵn sàng.

Đây là khoản nợ được nhận biết và quản lý. Khi điều kiện chuyển đổi xảy ra, nhóm phải đánh giá lại và lên kế hoạch trả nợ; không nên mặc định rằng adapter tạm thời sẽ tự biến mất.

## 3. Nợ ngoài dự kiến và sai sót chưa được nhận diện

Nợ ngoài dự kiến (unintentional technical debt) hình thành khi nhóm không nhận ra chi phí dài hạn của một lựa chọn, hoặc khoản nợ xuất hiện dần khi bối cảnh thay đổi. Ví dụ:

- Một phương thức ban đầu đơn giản được bổ sung nhiều nhánh qua các lần phát triển, đến mức khó hiểu và khó kiểm thử.
- Quy tắc nghiệp vụ bị sao chép vì các nhóm không biết đã có thành phần dùng chung.
- Một module phụ thuộc vào chi tiết nội bộ của nhiều module khác do thiết kế ban đầu chưa xác định ranh giới rõ.
- Test thiếu các trường hợp biên vì nhóm chưa hiểu đầy đủ hành vi cần bảo vệ.
- Một thư viện hoặc framework cũ không còn phù hợp sau khi yêu cầu bảo mật hay nền tảng thay đổi.

Những khoản này thường được phát hiện khi có sự cố, một thay đổi mất nhiều thời gian bất thường, cảnh báo chất lượng tăng hoặc người phát triển mới gặp khó khăn khi tiếp nhận mã.

### Phân biệt nợ chưa được nhận diện với lỗi chưa được nhận diện

Hai tình huống có thể cùng tồn tại nhưng cần phân loại riêng:

| Tình huống | Bản chất | Ví dụ | Cách xử lý ban đầu |
|---|---|---|---|
| Nợ kỹ thuật chưa được nhận diện | Hành vi hiện tại có thể đúng, nhưng cấu trúc làm thay đổi tương lai tốn kém hoặc rủi ro hơn | Quy tắc hợp lệ bị sao chép ở nhiều API | Đánh giá chi phí, phạm vi và kế hoạch cải thiện |
| Lỗi tiềm ẩn chưa được nhận diện | Hệ thống có thể xử lý sai trong một điều kiện chưa được kiểm tra hoặc chưa xảy ra | Phép tính phí sai khi đơn hàng nằm đúng ngưỡng | Xác minh hành vi, mức ảnh hưởng và ưu tiên sửa lỗi |
| Nợ có chủ đích | Nhóm đã nhận biết hạn chế và chấp nhận trong phạm vi có kiểm soát | Adapter tạm thời có chủ sở hữu và điều kiện thay thế | Theo dõi quyết định và thực hiện kế hoạch trả nợ |
| Thiết kế phù hợp, không phải nợ | Lựa chọn đơn giản đáp ứng yêu cầu mà không tạo chi phí đáng kể | Một hàm nhỏ được giữ riêng để bảo toàn ranh giới miền nghiệp vụ | Giữ nguyên và tiếp tục theo dõi khi bối cảnh đổi |

Một cảnh báo complexity cao không tự chứng minh có lỗi chức năng. Tương tự, coverage thấp không tự chứng minh hệ thống đang trả kết quả sai. Hãy bổ sung test hoặc kiểm tra dữ liệu để xác định có khiếm khuyết hành vi hay chỉ có rủi ro bảo trì.

## 4. So sánh nợ có chủ đích và nợ ngoài dự kiến

| Tiêu chí | Nợ có chủ đích | Nợ ngoài dự kiến hoặc chưa được nhận diện |
|---|---|---|
| Nhận thức tại thời điểm tạo ra | Nhóm biết giải pháp có hạn chế | Nhóm chưa nhận ra hoặc đánh giá thấp hệ quả |
| Quyết định | Có lý do chấp nhận được ghi nhận | Không có quyết định chấp nhận rõ ràng |
| Phạm vi và rủi ro | Có thể mô tả trước một phần | Thường chỉ rõ sau khi điều tra |
| Chủ sở hữu | Nên được chỉ định ngay khi chấp nhận | Cần chỉ định sau khi phát hiện và phân loại |
| Thời điểm xử lý | Có mốc hoặc điều kiện xem xét lại | Cần ưu tiên dựa trên bằng chứng mới |
| Cách phòng ngừa | Ghi quyết định, giới hạn phạm vi, đặt điều kiện kết thúc | Tăng phản hồi chất lượng, chia sẻ kiến thức và theo dõi xu hướng |

Sự khác biệt quan trọng nằm ở nhận thức và quyết định tại thời điểm lựa chọn. Một khoản nợ ban đầu có chủ đích có thể trở thành nợ bị bỏ quên nếu mốc rà soát trôi qua mà không có ai chịu trách nhiệm. Ngược lại, một khoản nợ ngoài dự kiến sau khi được phát hiện có thể được nhóm chấp nhận có chủ đích trong một phạm vi mới, miễn là quyết định và rủi ro được ghi nhận rõ.

## 5. Nhận diện nợ bằng bằng chứng

Không có một chỉ số duy nhất đo được toàn bộ nợ kỹ thuật. Nhóm nên kết hợp số liệu phân tích mã với bằng chứng từ thay đổi, kiểm thử, vận hành và review.

### Chỉ số phân tích mã

- **Duplication:** nhiều bản sao của cùng một quy tắc có thể làm tăng chi phí cập nhật và nguy cơ không đồng bộ.
- **Complexity:** nhiều nhánh hoặc lồng nhau có thể làm tăng công sức hiểu và kiểm thử.
- **Coverage:** thiếu kiểm thử phù hợp làm giảm khả năng phát hiện hồi quy khi sửa mã.
- **Rule violations:** cảnh báo về lỗi tiềm ẩn, độ tin cậy hoặc khả năng bảo trì cho biết khu vực cần xem xét.
- **Phụ thuộc và kích thước thay đổi:** thay đổi lan qua nhiều module hoặc thường xuyên chạm cùng khu vực có thể cho thấy ranh giới thiết kế chưa tốt.

Các chỉ số là tín hiệu. Duplication cao có thể là mẫu khai báo cần thiết; complexity cao có thể xuất phát từ một parser hoặc bộ chuyển đổi có nhiều trường hợp hợp lệ; coverage thấp có thể tập trung ở mã không thuộc luồng quan trọng. Cần đọc mã và xác minh ngữ cảnh trước khi gọi một vấn đề là nợ.

### Bằng chứng từ lịch sử phát triển và vận hành

- Một thay đổi nhỏ thường xuyên cần sửa nhiều file hoặc nhiều module.
- PR ở một khu vực có thời gian review và sửa lỗi tăng bất thường.
- Lỗi hồi quy lặp lại sau khi thay đổi cùng một quy tắc.
- Một module có nhiều phụ thuộc chéo hoặc nhiều nhóm phải phối hợp mới sửa được.
- Thời gian dựng, chạy test hoặc triển khai tăng do cấu trúc và quy trình cũ.
- Người phát triển thường phải dựa vào kiến thức cá nhân không được ghi lại để thay đổi mã an toàn.

Nên ghi nhận ví dụ cụ thể như PR, sự cố, ticket hoặc thời gian xử lý để hỗ trợ quyết định. Một nhận xét chung như “module này khó bảo trì” sẽ khó chuyển thành công việc có thể đánh giá.

### Kết hợp nhiều tín hiệu

| Dấu hiệu kết hợp | Giả thuyết cần kiểm tra | Bằng chứng bổ sung |
|---|---|---|
| Duplication tăng và lỗi chính sách không đồng nhất | Cùng quy tắc đang được sao chép và cập nhật thiếu | So sánh hành vi các bản sao, test theo trường hợp nghiệp vụ |
| Complexity cao và nhiều lỗi hồi quy | Luồng điều khiển khó hiểu hoặc test chưa đủ | Lịch sử lỗi, branch coverage và cấu trúc phương thức |
| Coverage thấp và thay đổi thường xuyên | Khu vực có thể khó sửa an toàn | Tầm quan trọng nghiệp vụ, test hiện có và thay đổi gần đây |
| Nhiều phụ thuộc chéo và PR thường chạm nhiều module | Ranh giới module có thể chưa rõ | Đồ thị phụ thuộc, lý do thay đổi và quyền sở hữu |
| Chỉ số xấu nhưng khu vực ít thay đổi, ít ảnh hưởng | Chi phí trả nợ có thể chưa cấp thiết | Tần suất thay đổi, tác động nếu lỗi và chi phí sửa |

Không nên cộng các chỉ số thành một “điểm nợ” nếu chưa có định nghĩa và dữ liệu hiệu chỉnh đáng tin cậy. Một bảng xếp hạng đơn giản có thể tạo cảm giác chính xác nhưng bỏ qua tác động nghiệp vụ, tần suất thay đổi và chi phí sửa thực tế.

## 6. Ghi nhận và quản lý khoản nợ

Khi phát hiện nợ kỹ thuật, hãy chuyển nhận xét thành một bản ghi có thể hành động. Một mục trong debt register hoặc ticket nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Định danh | ID ticket hoặc liên kết PR/ADR liên quan |
| Mô tả | Vấn đề cụ thể, vị trí và hành vi hiện tại |
| Phân loại | Có chủ đích, ngoài dự kiến, nợ đã biết nhưng chưa xử lý, hoặc lỗi chức năng cần tách riêng |
| Nguyên nhân | Quyết định ban đầu, thiếu kiến thức, thay đổi bối cảnh hoặc giới hạn nền tảng |
| Tác động | Chi phí bảo trì, nguy cơ lỗi, bảo mật, vận hành hoặc trải nghiệm người dùng |
| Bằng chứng | Cảnh báo, metric, PR, test, log, sự cố hoặc ví dụ thay đổi |
| Chủ sở hữu | Nhóm hoặc người chịu trách nhiệm điều phối |
| Mức ưu tiên | Dựa trên tác động, khả năng xảy ra, tần suất thay đổi và chi phí sửa |
| Kế hoạch | Phạm vi trả nợ, bước triển khai và tiêu chí hoàn tất |
| Thời điểm rà soát | Ngày cụ thể hoặc sự kiện kích hoạt |

Đối với nợ có chủ đích, cần liên kết bản ghi với quyết định chấp nhận ban đầu. Đối với nợ ngoài dự kiến, cần ghi lại bằng chứng phát hiện và người xác nhận cách phân loại. Với lỗi chức năng, hãy tạo hoặc liên kết bug ticket riêng để không làm mờ mức độ khẩn cấp của việc khôi phục hành vi đúng.

### Ví dụ bản ghi nợ có chủ đích

```yaml
id: TECH-DEBT-042
title: Adapter tạm thời cho API đối tác
classification: intentional
reason: API chính thức của đối tác chưa sẵn sàng cho đợt thử nghiệm
scope:
  - partner-integration/legacy-adapter
owner: integration-team
accepted_risks:
  - Phải duy trì ánh xạ dữ liệu riêng trong giai đoạn thử nghiệm
  - Có thể cần sửa adapter khi hợp đồng API chính thức được công bố
review_trigger: Khi sandbox API chính thức sẵn sàng
completion_criteria:
  - Contract test chạy với API chính thức
  - Adapter cũ được gỡ bỏ
  - Luồng tích hợp và xử lý lỗi được xác minh
```

Đây là ví dụ minh họa về nội dung, không phải định dạng bắt buộc. Nhóm cần dùng hệ thống quản lý công việc và quy ước metadata của dự án. Tránh lưu thông tin xác thực hoặc dữ liệu nhạy cảm trong bản ghi.

## 7. Quyết định trả nợ, chấp nhận hay theo dõi

Không phải khoản nợ nào cũng cần trả ngay. Quyết định nên dựa trên chi phí lãi, tác động nếu xảy ra sự cố, khả năng thay đổi khu vực và chi phí thực hiện.

Có thể xem xét bốn hướng:

1. **Trả nợ sớm:** khi khoản nợ đang gây lỗi lặp lại, cản trở thay đổi quan trọng, tạo rủi ro bảo mật hoặc làm tăng chi phí vận hành đáng kể.
2. **Lập kế hoạch trả nợ:** khi vấn đề có thật nhưng có thể xử lý trong một mốc phát hành hoặc cùng một thay đổi nghiệp vụ sắp tới.
3. **Chấp nhận có thời hạn:** khi lợi ích ngắn hạn vẫn lớn hơn chi phí dự kiến, phạm vi được giới hạn và có người chịu trách nhiệm rà soát.
4. **Theo dõi thêm:** khi bằng chứng chưa đủ hoặc chi phí sửa có thể lớn hơn tác động hiện tại; cần xác định điều kiện nào sẽ khiến nhóm đánh giá lại.

Một cách ưu tiên định tính là xem xét:

- Mức độ nghiêm trọng nếu khu vực xảy ra lỗi.
- Khả năng xảy ra lỗi hoặc mức khó khăn khi thực hiện thay đổi.
- Tần suất khu vực được thay đổi.
- Số nhóm hoặc module chịu ảnh hưởng.
- Chi phí trả nợ và nguy cơ do chính việc refactor tạo ra.
- Mức độ chắc chắn của bằng chứng.

Nếu khoản nợ liên quan đến bảo mật, dữ liệu quan trọng hoặc hành vi sai đang ảnh hưởng người dùng, cần đánh giá theo quy trình xử lý rủi ro và sự cố tương ứng. Việc ghi nhận là “nợ có chủ đích” không tự động làm cho rủi ro trở nên chấp nhận được.

### Sơ đồ quyết định phân loại

```mermaid
flowchart TD
    A[Phát hiện vấn đề trong mã hoặc quy trình] --> B{Hành vi hiện tại có sai?}
    B -->|Có hoặc nghi ngờ có| C[Xác minh và xử lý như lỗi tiềm ẩn]
    B -->|Chưa thấy sai hành vi| D{Có chi phí bảo trì hoặc rủi ro tương lai?}
    D -->|Không| E[Không phân loại là nợ; tiếp tục theo dõi]
    D -->|Có| F{Nhóm đã nhận biết và chấp nhận khi tạo ra?}
    F -->|Có| G[Nợ có chủ đích]
    F -->|Không| H[Nợ ngoài dự kiến]
    G --> I[Đánh giá chủ sở hữu, thời hạn và điều kiện trả nợ]
    H --> J[Đánh giá tác động, nguyên nhân và ưu tiên]
    I --> K[Trả nợ, chấp nhận có thời hạn hoặc theo dõi]
    J --> K
```

Nếu chưa đủ bằng chứng để xác định hành vi có sai hay không, hãy giữ trạng thái điều tra và bổ sung test hoặc kiểm tra nghiệp vụ. Không nên vội gắn nhãn technical debt để trì hoãn một bug có tác động hiện tại.

## 8. Tích hợp quản lý nợ vào commit, PR và CI

Đánh giá liên tục giúp phát hiện nợ mới và làm rõ quyết định chấp nhận nợ trong chính thay đổi tạo ra nó.

### Tại commit

Người phát triển chạy các kiểm tra nhanh như formatter, linter, unit test hoặc phân tích tĩnh tại máy. Khi tạo thêm duplication, complexity hoặc bỏ qua một cảnh báo, cần hiểu nguyên nhân và ghi chú nếu đó là quyết định tạm thời có chủ đích.

### Trong pull request

PR là nơi phù hợp để thảo luận bằng chứng và quyết định:

- Vấn đề nào là lỗi chức năng cần sửa trước khi hợp nhất?
- Cảnh báo nào thể hiện nợ kỹ thuật mới hoặc nợ cũ được phát hiện?
- Nếu chấp nhận nợ, lý do và phạm vi có được ghi rõ không?
- Ai sở hữu việc theo dõi, điều kiện hoặc thời điểm rà soát là gì?
- Test và phương án khôi phục nào cần thiết để giới hạn rủi ro?

Một PR tạo ra nợ có chủ đích nên liên kết tới ticket hoặc ADR và nêu điều kiện kết thúc. Reviewer cần xác nhận người có thẩm quyền đã chấp nhận rủi ro theo quy trình của nhóm.

### Trong CI và quality gate

CI có thể kiểm tra rule, coverage, duplication, complexity và trạng thái quality gate trên mã mới. Các điều kiện này giúp ngăn chất lượng suy giảm và tạo bằng chứng nhất quán. Tuy nhiên, CI không thể tự xác định ý định của nhóm nếu quyết định không được ghi lại.

Nhóm có thể thiết lập quy tắc vận hành như:

- Không chấp nhận lỗi nghiêm trọng mới theo ngưỡng đã thống nhất.
- Giữ coverage của mã mới ở mức phù hợp với rủi ro và loại mã.
- Giới hạn duplication và complexity mới phát sinh.
- Yêu cầu liên kết ticket/ADR khi có ngoại lệ hoặc cảnh báo được chấp nhận.
- Lưu commit SHA, cấu hình phân tích và CI run để truy xuất bằng chứng.

Không nên tạo một cơ chế bỏ qua gate chung chung cho mọi cảnh báo. Ngoại lệ cần có phạm vi hẹp, lý do, người chấp thuận, chủ sở hữu và thời hạn xem xét. Nếu ngoại lệ hết hạn mà chưa xử lý, quy trình phải làm rõ cách đưa vấn đề trở lại danh sách cần đánh giá.

## 9. Ví dụ: phân loại một quy tắc bị sao chép

Giả sử hai API tính phí giao hàng có điều kiện miễn phí gần giống nhau. Một PR trước đây đã chọn sao chép logic để kịp ra mắt. PR đó có ghi nhận quyết định, nêu rằng chỉ áp dụng trong một giai đoạn thử nghiệm và tạo ticket hợp nhất policy sau khi đối tác hoàn tất hợp đồng.

Ở lần review hiện tại, nhóm phát hiện hai API vẫn dùng ngưỡng khác nhau. Cần tách hai câu hỏi:

1. **Khoản nợ có chủ đích có được quản lý đúng không?** Kiểm tra ticket, chủ sở hữu, điều kiện kết thúc và thời điểm rà soát. Nếu mốc đã qua mà ticket chưa được xử lý, đây là khoản nợ đã biết nhưng bị bỏ quên.
2. **Có lỗi chức năng hiện tại không?** So sánh kết quả tính phí với quy tắc nghiệp vụ hiện hành và kiểm thử các trường hợp dưới ngưỡng, đúng ngưỡng, trên ngưỡng. Nếu một API trả phí sai, tạo hoặc liên kết bug để sửa theo mức độ ảnh hưởng.

Nếu lịch sử không có quyết định chấp nhận và nhóm chỉ phát hiện duplication khi chính sách thay đổi, phần sao chép đó là nợ ngoài dự kiến. Nếu hai API cần áp dụng chính sách khác nhau một cách có chủ ý, sự giống nhau về token chưa đủ để kết luận phải hợp nhất.

Một hướng xử lý có thể là xác định chủ sở hữu của chính sách, viết test mô tả quy tắc hiện hành, sau đó trích xuất policy chung nếu hai API thực sự có cùng ý nghĩa. Sau refactor, chạy test hồi quy, kiểm tra coverage, duplication, complexity và lưu kết quả CI gắn với commit mới. Nếu còn ngoại lệ, ghi rõ chúng thuộc chính sách nào và vì sao.

## 10. Theo dõi việc trả nợ bằng kết quả

Một khoản nợ chỉ được xem là đã trả khi tiêu chí hoàn tất được xác minh. Việc đóng ticket vì đã dành thời gian refactor hoặc vì chỉ số giảm chưa đủ nếu hành vi, khả năng kiểm thử và ranh giới thiết kế chưa được kiểm tra.

Tùy loại nợ, bằng chứng hoàn tất có thể gồm:

- Các bản sao của cùng quy tắc đã được loại bỏ hoặc có lý do rõ ràng để giữ riêng.
- Phương thức có trách nhiệm rõ, luồng điều khiển dễ theo dõi và complexity giảm theo định nghĩa công cụ.
- Test xác minh hành vi cũ, trường hợp biên và lỗi quan trọng.
- Coverage của khu vực thay đổi đáp ứng tiêu chí đã đặt ra.
- Cảnh báo mới được xử lý; ngoại lệ còn lại có chủ sở hữu và thời hạn.
- Thời gian thực hiện thay đổi hoặc số lần lỗi hồi quy giảm trong các lần theo dõi tiếp theo.
- Cấu hình, tài liệu hoặc hợp đồng liên quan được cập nhật cùng mã.

Nên theo dõi xu hướng theo module và gắn mốc khi rule, quality profile, quality gate hoặc phạm vi mã mới thay đổi. Nếu cách đo thay đổi, cần ghi nhận để tránh hiểu nhầm rằng nợ đã giảm chỉ vì công cụ hoặc phạm vi phân tích khác đi.

## 11. Checklist phân biệt và quản lý nợ kỹ thuật

- [ ] Xác minh vấn đề có làm hành vi hiện tại sai hay chỉ làm tăng chi phí thay đổi trong tương lai.
- [ ] Kiểm tra lịch sử PR, ADR hoặc ticket để biết nhóm đã nhận biết và chấp nhận vấn đề chưa.
- [ ] Phân biệt nợ có chủ đích, nợ ngoài dự kiến và lỗi chức năng.
- [ ] Mô tả phạm vi, nguyên nhân, tác động và bằng chứng cụ thể.
- [ ] Đánh giá coverage, duplication, complexity và cảnh báo trong ngữ cảnh của mã mới.
- [ ] Ghi chủ sở hữu, mức ưu tiên, kế hoạch và điều kiện rà soát hoặc trả nợ.
- [ ] Nếu chấp nhận nợ, có lý do, người chấp thuận và thời hạn hoặc sự kiện kích hoạt rõ ràng.
- [ ] Ngoại lệ quality gate có phạm vi hẹp và liên kết tới quyết định liên quan.
- [ ] Test và phương án khôi phục phù hợp với mức độ ảnh hưởng.
- [ ] Xác minh tiêu chí hoàn tất bằng kết quả test, phân tích và bằng chứng vận hành khi cần.

Nợ có chủ đích là một quyết định kỹ thuật được nhận biết, giới hạn và theo dõi; sai sót hoặc nợ ngoài dự kiến cần được phát hiện, xác minh và phân loại trước khi chọn cách xử lý. Khi nhóm lưu lại lý do, bằng chứng, chủ sở hữu và điều kiện trả nợ, đánh giá chất lượng mã liên tục trở thành cơ sở để đưa ra quyết định rõ ràng và cải thiện khả năng bảo trì theo thời gian.
