# Nhận diện quy tắc nghiệp vụ, ràng buộc và giả định trong yêu cầu

Một yêu cầu có thể chứa điều phải tuân theo, giới hạn lựa chọn và những điều nhóm đang tạm cho là đúng. Nếu không tách rõ, một giả định như “mọi đầu vào đã được kiểm tra” có thể khiến giải pháp bỏ bước cần thiết; một sở thích triển khai có thể bị coi là bắt buộc; một quy tắc nghiệp vụ lại bị hiểu như chi tiết tùy chọn.

BA cần nhận diện **quy tắc**, **ràng buộc** và **giả định**, đồng thời giữ nguồn, phạm vi và trạng thái xác nhận. Trong module BUSINESS_ANALYSIS, cách làm này hỗ trợ BPMN, DMN, đặc tả, nghiệm thu, Fit-Gap, đối soát SQL và đánh giá giá trị sau thay đổi.

Sau bài học, bạn có thể:

- Phân biệt vai trò của ba loại phát biểu trong một yêu cầu.
- Tách câu có nhiều lớp thành các nội dung có thể truy vết và kiểm chứng.
- Xác định nguồn, thẩm quyền và hiệu lực của điều bắt buộc.
- Quản lý giả định theo tác động nếu sai, cách xác minh và mốc quyết định.
- Chuyển quy tắc và ràng buộc thành hành vi cùng tiêu chí nghiệm thu phù hợp.

## 1. Ba khái niệm và mối quan hệ

| Nội dung | Cách hiểu trong bài | Câu hỏi kiểm tra |
|---|---|---|
| **Quy tắc nghiệp vụ** | Phát biểu định hướng hoặc ràng buộc quyết định, hành vi hay cấu trúc thông tin nghiệp vụ | Trong điều kiện nào, tổ chức yêu cầu kết quả hoặc giới hạn gì? |
| **Ràng buộc** | Giới hạn đã được xác lập đối với lựa chọn, phạm vi, điều kiện hoặc cách đáp ứng | Phần nào không được tự thay đổi, và căn cứ của giới hạn là gì? |
| **Giả định** | Điều đang được tạm coi là đúng để phân tích hoặc lập kế hoạch nhưng chưa được kiểm chứng đầy đủ | Nếu điều này sai, yêu cầu hoặc quyết định nào sẽ thay đổi? |

Ba khái niệm không luôn loại trừ nhau. Một quy tắc phân cấp cũng tạo ràng buộc đối với giải pháp. Điểm quan trọng là biết **nội dung làm nhiệm vụ gì, đến từ đâu và đã được xác nhận đến mức nào**.

Không cố ép mỗi câu vào một nhãn duy nhất nếu làm mất nghĩa. Có thể gắn nhiều quan hệ, nhưng phải tách phần chưa kiểm chứng khỏi phần bắt buộc.

### Ví dụ ngắn

- “Phiếu hợp lệ, đủ chứng từ từ 20 triệu đồng thuộc giám đốc” là quy tắc phân cấp.
- “Đợt này sử dụng nguồn danh mục vai trò hiện có theo quyết định đã xác nhận” là ràng buộc của đợt, cần biết phạm vi và nguồn quyết định.
- “Nguồn danh mục luôn đúng và có đủ người giữ vai trò” là giả định nếu chưa kiểm tra.

Việc phải dùng một nguồn không tự chứng minh dữ liệu nguồn đầy đủ. Khi phát hiện khoảng thiếu, BA cần nêu tác động và lựa chọn trong giới hạn, hoặc đề nghị xem lại ràng buộc theo đúng thẩm quyền.

## 2. Vì sao cần tách chúng khỏi câu yêu cầu?

Xem phát biểu:

> Vì mọi phiếu đều đã được kiểm tra ở màn hình nhập, hệ thống chỉ cần so ngưỡng tiền và giao người duyệt từ danh mục hiện có.

Câu này chứa:

- Giả định đầu vào luôn được kiểm tra.
- Một đề xuất bỏ kiểm tra tại bước đang đặc tả.
- Quy tắc ngưỡng chưa được diễn đạt đủ điều kiện.
- Lựa chọn dùng danh mục hiện có, nhưng chưa biết có phải ràng buộc đã xác nhận không.
- Giả định nguồn vai trò đủ và đúng.

Nếu giữ nguyên, người thực hiện có thể hiểu tất cả đều đã được quyết định. BA cần tách, kiểm tra nguồn và viết lại yêu cầu chỉ với mức chắc chắn phù hợp.

### Các từ cần chú ý

Những từ “luôn”, “chỉ”, “không bao giờ”, “mặc định”, “đã có sẵn”, “chắc chắn”, “các trường hợp còn lại” có thể chỉ ra một quy tắc hoặc một giả định bị giấu. Không tự kết luận chỉ từ từ khóa; phải hỏi điều kiện và căn cứ.

“Phải” cũng không tự tạo thẩm quyền. “Phải dùng sản phẩm X” có thể là quyết định có hiệu lực, sở thích hoặc ý tưởng. Phân loại cần đi cùng trạng thái.

## 3. Phân tích một quy tắc để có thể áp dụng nhất quán

Với quy tắc quan trọng, làm rõ:

| Thành phần | Câu hỏi |
|---|---|
| Đối tượng | Áp dụng cho phiếu, yêu cầu, giao dịch hay sự kiện nào? |
| Điều kiện | Điều gì phải đúng trước khi quy tắc được áp dụng? |
| Kết quả/ràng buộc | Quyết định, giá trị hoặc hành vi nào đúng? |
| Thứ tự/phụ thuộc | Có điều kiện phải kiểm tra trước không? |
| Đơn vị và kiểu dữ liệu | Đồng hay triệu đồng; số nguyên, số thập phân hay mã? |
| Biên và phạm vi | Dưới, đến, từ hoặc trên một ngưỡng có bao gồm bằng không? |
| Ngoại lệ | Có căn cứ cho phép làm khác không, ai quyết định? |
| Nguồn và hiệu lực | Ai xác nhận, phạm vi nào, thời điểm nào? |
| Ví dụ | Trường hợp đạt, không đạt, thiếu dữ kiện và đúng ngưỡng |

Một bảng quyết định hoặc DMN có thể giúp phát hiện thiếu/chồng lấn điều kiện. BPMN có thể giữ thứ tự và trách nhiệm. Không dùng một bảng ngưỡng để thay toàn bộ luồng kiểm tra đầu vào.

### Quy tắc khác hành vi giải pháp

Quy tắc “từ 20 triệu thuộc giám đốc” tồn tại ở mức nghiệp vụ. Yêu cầu giải pháp có thể là “khi phiếu đủ điều kiện, xác định cấp theo quy tắc và ghi lại kết quả”. Các tiêu chí nghiệm thu kiểm tra giải pháp thực thi đúng quy tắc.

Cần truy vết thay vì chép quy tắc ở nhiều nơi rồi đổi nghĩa. Nếu nguồn quy tắc thay đổi trong thực tế, xem lại luồng, bảng quyết định, yêu cầu, ca biên và cách đối chiếu dữ liệu theo thời điểm.

## 4. Kiểm tra một ràng buộc có thực sự được xác lập không

### 4.1. Các dạng cần nhận diện

Ràng buộc có thể liên quan đến phạm vi đợt, công nghệ đã chọn, giao tiếp phải giữ, nguồn dữ liệu, thời gian hoặc điều kiện vận hành được xác nhận. Nó có thể xuất phát từ bối cảnh hiện tại hoặc một quyết định trong nhiệm vụ.

Cần làm rõ:

- Giới hạn cụ thể là gì, áp dụng cho phần nào?
- Ai có quyền xác nhận hoặc thay đổi?
- Nguồn và lý do là gì?
- Hiệu lực hoặc điều kiện xem xét lại ra sao?
- Nó giới hạn kết quả cần đạt hay chỉ giới hạn một cách làm?
- Nếu có bằng chứng không thể đáp ứng trong giới hạn, ai quyết định bước tiếp?

Không tự mở rộng một ràng buộc. “Dùng nguồn vai trò hiện có trong đợt đầu” chưa có nghĩa mọi kiến trúc và quy trình vĩnh viễn không được thay đổi.

### 4.2. Phân biệt hạn chế hiện tại với ràng buộc tương lai

“Hệ thống hiện không lưu lịch sử giao” là dữ kiện hiện trạng nếu đã kiểm tra. Nó chưa tự có nghĩa giải pháp mới bị cấm lưu lịch sử. Cần biết tổ chức muốn giữ gì và có quyết định nào giới hạn khả năng bổ sung không.

Ngược lại, một yêu cầu rõ về công cụ hoặc giao tiếp phải được tôn trọng trong phạm vi đã giao. BA không tự thay chỉ vì thích một hướng khác. Có thể ghi tác động và đề nghị lựa chọn cụ thể khi bằng chứng cho thấy cần xem lại.

## 5. Quản lý giả định để không biến thành sự thật im lặng

### 5.1. Viết giả định đủ cụ thể

Thay “dữ liệu tốt” bằng:

> Nguồn danh mục có đúng một người nhận phù hợp cho mỗi vai trò/bộ phận tại thời điểm giao trong phạm vi đợt đầu.

Phát biểu cụ thể giúp kiểm tra được. Nếu thực tế cho phép nhiều người hoặc có ủy quyền, cần làm rõ quy tắc; không tự áp đặt tính duy nhất chỉ để dễ triển khai.

### 5.2. Sổ giả định tối thiểu

| Trường | Nội dung |
|---|---|
| Mã và phát biểu | Điều đang tạm coi là đúng |
| Lý do sử dụng | Vì sao cần giả định để phân tích/lập kế hoạch lúc này? |
| Nguồn hiện có | Thông tin nào đang hỗ trợ, còn thiếu gì? |
| Phạm vi | Nhóm dữ liệu, quy trình, hệ thống hoặc đợt nào? |
| Tác động nếu sai | Yêu cầu, lịch, lựa chọn hay kết quả nào bị ảnh hưởng? |
| Cách xác minh | Người, tài liệu, mẫu hoặc phép đối soát cần dùng |
| Vai trò theo dõi | Ai chịu trách nhiệm đưa ra kết quả kiểm tra? |
| Mốc cần biết | Trước quyết định hoặc công việc nào? |
| Trạng thái | Chưa kiểm chứng, được hỗ trợ trong phạm vi, bị bác bỏ hoặc được thay bằng quyết định |

Không phải giả định nào cũng cần cùng mức công sức. Ưu tiên giả định có tác động lớn và có thể làm thay đổi lựa chọn, đặc biệt nếu cần biết trước khi đặc tả hoặc triển khai phần phụ thuộc.

### 5.3. Sau khi kiểm tra

- Nếu bằng chứng xác nhận dữ kiện trong phạm vi, cập nhật nguồn và giới hạn.
- Nếu bị bác bỏ, sửa yêu cầu, phương án, lịch hoặc phụ thuộc chịu ảnh hưởng.
- Nếu chưa thể xác minh, ghi giới hạn và quyết định có điều kiện phù hợp.
- Nếu tổ chức chọn một cách vận hành, ghi đó là quyết định có thẩm quyền, không gọi là dữ kiện quan sát.

Một giả định được nhiều người đồng ý chưa tự thành quy tắc. Một ý kiến chuyên gia có thể hỗ trợ nhưng vẫn cần nguồn hoặc ví dụ nếu kết luận phụ thuộc vào dữ liệu thực tế.

## 6. Tình huống phiếu đề nghị chi

### 6.1. Quy tắc bắt buộc của bài

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đây là dữ kiện đã cho. Không được thêm ngoại lệ “phiếu gấp bỏ qua chứng từ” hoặc làm tròn ngầm số tiền có phần thập phân. Đúng 20 triệu đồng thuộc giám đốc khi đủ điều kiện.

Danh mục chứng từ, người chịu trách nhiệm đánh giá đủ hồ sơ, nguồn người giữ vai trò và cơ chế gửi lại chưa được cung cấp. Nếu đi vào đặc tả chi tiết, phải xác nhận chúng theo phạm vi thực tế.

### 6.2. Những giả định thường dễ giấu trong yêu cầu

| Giả định có thể xuất hiện | Vì sao cần kiểm tra? | Bằng chứng phù hợp |
|---|---|---|
| Có ít nhất một tệp đính kèm nghĩa là đủ chứng từ | Sự hiện diện của tệp chưa xác định đủ nội dung theo danh mục | Danh mục, người xác nhận và hồ sơ ví dụ |
| Mọi kênh đều kiểm tra số nguyên dương | Có thể có nguồn ngoài màn hình đang được xem | Danh sách kênh, đặc tả giao tiếp và ca kiểm tra |
| Danh mục vai trò luôn đúng tại thời điểm giao | Thiếu, nhiều kết quả hoặc hiệu lực khác có thể ảnh hưởng người nhận | Dữ liệu mẫu, quy tắc hiệu lực và chủ nguồn |
| Người duyệt luôn bắt đầu xử lý ngay | Không có cơ sở nếu chưa có dấu thời gian và điều kiện vận hành | Nhật ký giao/bắt đầu và quan sát phù hợp |
| Trạng thái hiện tại đủ chứng minh trạng thái lúc giao | Phiếu có thể đã được bổ sung sau đó | Lịch sử hoặc sự kiện đúng thời điểm |

Đây là các điều cần kiểm tra, không phải kết luận rằng hệ thống hoặc người dùng đang làm sai.

### 6.3. Chuyển thành yêu cầu không che khoảng thiếu

Có thể viết:

> Với phiếu có số tiền hợp lệ, giải pháp đánh giá tình trạng chứng từ theo danh mục và trách nhiệm được xác nhận. Nếu thiếu, trả lại và chưa chọn cấp; nếu đủ, xác định cấp theo ngưỡng đã cho. Danh mục, nguồn và cách xác nhận đủ hồ sơ còn là nội dung phải làm rõ trước khi hoàn thiện đặc tả kiểm tra chi tiết.

Cách viết giữ được quy tắc đã biết và trạng thái phần chưa biết. Nó chưa đủ để triển khai mọi chi tiết, nhưng tốt hơn câu “có tệp thì giao duyệt” chưa có căn cứ.

## 7. Giữ đúng giả định của phép đo

Dùng định nghĩa làm việc cho bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Một phiếu chỉ tính một lần cho chỉ số giao đầu tiên.

Để tính đúng cần kiểm tra những giả định như nguồn có lịch sử giao đầu, mốc bắt đầu phản ánh đúng sự kiện, mã phiếu ổn định và bản ghi trùng được nhận diện. Không có các điều kiện đó thì một truy vấn SQL chạy được vẫn có thể cho sai đại lượng.

Không tự đặt mức thời gian hoặc tỷ lệ mục tiêu khi chưa có quyết định. “Phải nhanh” là mong muốn cần làm rõ, không phải bằng chứng cho một ngưỡng cụ thể. Thời gian từ nộp đến hoàn tất cũng không tự thay cho chờ từ giao đến bắt đầu.

## 8. Thực hành: đọc yêu cầu và tìm lớp bị giấu

### Đề bài

Dùng quy tắc ở phần 6. Để luyện nhận diện ràng buộc, bài cung cấp thêm **hai quyết định giả lập đã được xác nhận cho đợt A**: dùng nguồn danh mục vai trò hiện có; chưa xây mới tích hợp thanh toán ngân hàng trong đợt này. Bài chưa xác nhận chất lượng dữ liệu của nguồn vai trò.

Các phát biểu:

| Mã | Phát biểu |
|---|---|
| S01 | Phiếu phải có số tiền là số nguyên dương trước khi kiểm tra chứng từ và chọn cấp |
| S02 | Với phiếu hợp lệ, đủ hồ sơ, dưới 20 triệu thuộc trưởng bộ phận, từ 20 triệu thuộc giám đốc |
| S03 | Thiếu chứng từ thì trả lại trước chọn cấp |
| S04 | Cứ có một tệp đính kèm là đủ hồ sơ; chưa có danh mục chứng từ được cung cấp |
| S05 | Mọi kênh đã kiểm tra tiền nên phần giao duyệt không cần quan tâm dữ liệu sai; chưa kiểm tra các kênh |
| S06 | Người duyệt luôn sẵn sàng nên thời gian chờ bằng 0; chưa có dữ liệu |
| S07 | Đợt A dùng nguồn vai trò hiện có, vì vậy mặc định nguồn có đủ người nhận đúng |
| S08 | Đợt A chưa xây mới tích hợp thanh toán ngân hàng theo quyết định phạm vi đã cho |
| S09 | Phiếu gấp 25 triệu thiếu hồ sơ được gửi giám đốc trước để kịp việc |
| S10 | Báo cáo phải nhanh và dễ dùng |

Hãy thực hiện:

1. Phân loại quy tắc, ràng buộc, giả định, đề xuất hoặc yêu cầu chưa rõ; tách câu có nhiều lớp.
2. Chọn ba giả định cần kiểm tra trước, nêu tác động nếu sai và bằng chứng.
3. Viết lại S07 để giữ ràng buộc mà không tự coi chất lượng nguồn đã được xác nhận.
4. Nêu cách xử lý S04 và S09 theo đúng dữ kiện, không tự thêm ngoại lệ.
5. Xác định kết quả cho các ca: 0 đồng; 19.999.999 đồng đủ chứng từ; 20.000.000 đồng đủ chứng từ; 25.000.000 đồng thiếu chứng từ; 20.000.000,5 đồng đủ chứng từ.
6. Viết một mục sổ giả định và một câu hỏi mở về phép đo.

Dấu phẩy trong ca cuối là dấu thập phân.

### Tự đối chiếu: phân loại

| Phát biểu | Cách hiểu |
|---|---|
| S01–S03 | Quy tắc nghiệp vụ đã cho; tạo điều kiện và ràng buộc hành vi giải pháp |
| S04 | Giả định/đề xuất cách đánh giá đủ hồ sơ chưa có căn cứ; chưa được dùng thay danh mục |
| S05 | Giả định đầu vào và đề xuất bỏ xử lý điều kiện; cần xác nhận ranh giới kiểm tra ở các kênh, không được bỏ quy tắc số tiền trước |
| S06 | Giả định về vận hành và kết luận thời gian chưa có bằng chứng |
| S07 | Phần dùng nguồn là ràng buộc đã cho; phần nguồn đủ/đúng là giả định chưa kiểm chứng |
| S08 | Ràng buộc phạm vi đợt A; không có nghĩa thanh toán không bao giờ liên quan |
| S09 | Đề xuất hành vi trái thứ tự bắt buộc; chưa là ngoại lệ hợp lệ |
| S10 | Mong muốn phẩm chất của giải pháp còn mơ hồ; cần điều kiện, cách đo và mức chấp nhận, chưa tự là một giả định |

### Tự đối chiếu: ưu tiên giả định và cách viết lại

Ba giả định có ảnh hưởng trực tiếp có thể là đủ chứng từ khi có tệp, mọi kênh đã kiểm tra số tiền và nguồn vai trò có người nhận phù hợp. Chúng có thể làm giải pháp chọn cấp hoặc người nhận sai, nên cần kiểm tra trước phần đặc tả phụ thuộc.

Bằng chứng tương ứng là danh mục/cách đánh giá hồ sơ với vai trò có quyền; danh sách kênh, giao tiếp và ca đầu vào; dữ liệu vai trò, hiệu lực và quy tắc xử lý không có hoặc nhiều kết quả. Không tự chọn cách xử lý ngoại lệ nếu chưa có quyết định.

S07 có thể viết lại:

> Đợt A sử dụng nguồn danh mục vai trò hiện có theo quyết định phạm vi. Cần xác nhận cấu trúc, hiệu lực, tính đầy đủ và cách xác định người nhận cho các trường hợp trong phạm vi. Nếu không tìm được kết quả phù hợp, hành vi xử lý phải được làm rõ trước khi hoàn thiện đặc tả; chưa mặc định nguồn luôn đủ và đúng.

Với S04, hỏi danh mục, điều kiện đủ và người có quyền xác nhận. Tệp đính kèm có thể là một dữ kiện đầu vào, chưa đủ kết luận hồ sơ hoàn chỉnh. Với S09, giữ quy tắc trả lại trước chọn cấp, đồng thời ghi nhu cầu xử lý kịp thời và hỏi tình huống/căn cứ nếu cần khảo sát. Không thêm nhánh “gấp” vào mô hình như một ngoại lệ đã được phép.

### Tự đối chiếu: các ca và sổ giả định

| Ca | Kết quả |
|---|---|
| 0 đồng | Không hợp lệ; chưa chuyển duyệt |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung trước chọn cấp |
| 20.000.000,5 đồng, đủ chứng từ | Không phải số nguyên; chưa chuyển duyệt, không làm tròn ngầm |

Một mục sổ giả định mẫu:

| Trường | Nội dung |
|---|---|
| Mã | A-ROLE-01 |
| Phát biểu | Nguồn vai trò đủ dữ liệu để xác định người nhận phù hợp trong đợt A |
| Trạng thái | Chưa kiểm chứng |
| Tác động nếu sai | Biết cấp chuẩn nhưng chưa giao được đúng người; ảnh hưởng đặc tả và nghiệm thu |
| Cách kiểm tra | Đối chiếu cấu trúc, mẫu theo bộ phận/thời điểm và xác nhận với chủ nguồn |
| Vai trò theo dõi | Đầu mối BA phối hợp chủ nguồn; người cụ thể cần thống nhất |
| Mốc cần biết | Trước khi chốt hành vi giao người nhận và xử lý ngoại lệ |
| Giới hạn | Ràng buộc dùng nguồn vẫn áp dụng; kết quả kiểm tra có thể dẫn tới đề nghị điều chỉnh theo thẩm quyền |

Một câu hỏi phép đo phù hợp là: “Nguồn nào lưu thời điểm bắt đầu xử lý của lượt giao đầu và có phân biệt phiếu còn chờ với bản ghi thiếu mốc không?”. Nếu chưa có nguồn, chưa tính được chờ theo định nghĩa, cần ghi phần chưa khả thi và cách xử lý tiếp.

## 9. Duy trì quan hệ khi nội dung được xác nhận hoặc thay đổi

Liên kết quy tắc với yêu cầu, mô hình và ca nghiệm thu; liên kết ràng buộc với quyết định nguồn; liên kết giả định với phần việc phụ thuộc. Khi một mục thay đổi, xem lại các phần liên quan thay vì sửa riêng một câu.

Ví dụ, nếu giả định nguồn luôn có người nhận bị bác bỏ, có thể cần làm rõ hành vi không tìm được vai trò, trách nhiệm sửa nguồn và thông tin phản hồi. Điều đó không tự cho phép thay nguồn hoặc gửi mọi phiếu tới giám đốc.

Nếu quy tắc thay đổi trong tổ chức thực, phải biết hiệu lực và cách đánh giá dữ liệu lịch sử. Bài này vẫn dùng ngưỡng 20 triệu đồng; không có quyết định thay ngưỡng hoặc thêm ngoại lệ.

## 10. Kiểm tra trước khi coi yêu cầu sẵn sàng sử dụng

- Quy tắc có điều kiện, kết quả, đơn vị, biên và nguồn rõ không?
- Ràng buộc có căn cứ, phạm vi và người có quyền xem xét lại không?
- Hạn chế hiện tại hoặc sở thích có bị viết như bắt buộc lâu dài không?
- Có giả định nào ẩn sau “luôn”, “đã kiểm tra”, “mặc định” hoặc “còn lại” không?
- Các giả định ảnh hưởng quyết định đã có cách xác minh và mốc cần biết chưa?
- Kết quả xác minh đã được cập nhật vào yêu cầu và phần phụ thuộc chưa?
- Thứ tự trong BPMN, điều kiện trong DMN và ca nghiệm thu có cùng nghĩa không?
- Phép đo có đang dựa vào nguồn/đơn vị/mốc chưa được xác nhận không?

Tách rõ quy tắc, ràng buộc và giả định giúp BA giữ được điều phải tuân theo, phần có thể lựa chọn và những gì còn cần kiểm chứng. Nhóm có thể tiếp tục công việc với hiểu biết trung thực, đồng thời tránh biến một điều tạm coi là đúng thành hành vi sai khó phát hiện về sau.