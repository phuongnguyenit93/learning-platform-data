# Theo dõi tác động dài hạn và ghi lại kết quả trong experiment repository

> **Trọng tâm bài học:** Thiết kế phép đo dài hạn và hồ sơ thử nghiệm để quyết định sản phẩm dựa trên giá trị bền vững, không chỉ tín hiệu kích hoạt sớm. **Nguyên tắc cốt lõi:** Giữ đúng câu hỏi, phân nhóm, mẫu số và cửa sổ theo dõi; lưu cả độ bất định, giới hạn và lý do hành động để người khác kiểm tra được kết luận.

## Mục tiêu học tập

- Phân biệt tín hiệu sớm, kết quả dài hạn và chỉ số bảo vệ trong cùng một thử nghiệm.
- Thiết kế lịch tuyển mẫu, theo dõi, khóa dữ liệu và trách nhiệm cập nhật cho một kết quả D90.
- Kiểm tra sai lệch do mẫu số, dữ liệu chưa trưởng thành, mất telemetry và thay đổi đối chứng.
- Tính chênh lệch tuyệt đối, tương đối và đối chiếu khoảng bất định với ngưỡng quyết định đã chốt.
- Hoàn thiện hồ sơ experiment repository có kết quả, quyết định, phiên bản bằng chứng và điều kiện xem lại.

Một thay đổi giúp nhiều người hoàn tất bước khởi tạo hơn chưa chắc làm sản phẩm có giá trị hơn sau ba tháng. Người dùng có thể tò mò trong vài ngày đầu rồi bỏ đi, doanh thu ban đầu có thể đi kèm hoàn tiền muộn, hoặc một luồng thao tác nhanh hơn có thể làm tăng chi phí hỗ trợ. Nếu chỉ lưu lại ảnh chụp bảng kết quả khi thử nghiệm kết thúc, nhóm sản phẩm dễ đưa một tín hiệu ngắn hạn thành một niềm tin dài hạn không có căn cứ.

Bài học này trình bày cách nối thử nghiệm A/B với việc xác định vấn đề người dùng, kiểm chứng giả thuyết, ưu tiên tính năng, lập lộ trình và điều chỉnh sau ra mắt. Hai công việc cần đi cùng nhau: thiết kế phép đo đủ dài để thấy kết quả có ý nghĩa, và lưu lại bằng chứng theo cách người khác có thể tìm, hiểu, kiểm tra và sử dụng lại.

## 1. Phân biệt kết quả tức thời với tác động bền vững

### Một thay đổi có nhiều thời gian phát huy tác dụng

Hãy hình dung một sản phẩm quản lý công việc thay luồng giới thiệu dài bằng mẫu dự án có sẵn. Có ít nhất bốn câu hỏi khác nhau:

- Trong tuần đầu, người dùng có tạo công việc thật nhanh hơn không?
- Sau khi trải nghiệm đã quen thuộc, họ có tiếp tục nhận được giá trị không?
- Qua nhiều chu kỳ sử dụng, thay đổi có làm tăng giữ chân, doanh thu hoặc chất lượng công việc không?
- Lợi ích có còn đáng kể sau khi tính chi phí hỗ trợ, vận hành và các tác động bất lợi không?

Chỉ số của câu hỏi đầu có thể là tín hiệu sớm cho các câu hỏi sau, nhưng không tự thay thế được chúng. Một chỉ số dẫn dắt cần được kiểm chứng trong bối cảnh sản phẩm. Tương quan giữa kích hoạt và giữ chân không chứng minh rằng mọi thay đổi làm tăng kích hoạt đều làm tăng giữ chân.

### Những lý do hiệu ứng thay đổi theo thời gian

| Cơ chế | Dấu hiệu có thể gặp | Điều cần kiểm tra |
|---|---|---|
| Hiệu ứng mới lạ | Tương tác tăng ngay sau khi ra mắt rồi giảm | Hiệu ứng theo thời gian kể từ lần đầu đủ điều kiện trải nghiệm |
| Chi phí học cách dùng | Hiệu suất ban đầu giảm, sau đó phục hồi | Độ khó ban đầu, thời gian học và kết quả khi đã quen |
| Thay đổi thói quen | Kết quả xuất hiện chậm sau nhiều lần sử dụng | Các mốc gắn với chu kỳ sử dụng thật |
| Dời hành vi về sớm | Mua hoặc hoàn thành sớm hơn nhưng tổng dài hạn không tăng | Kết quả tích lũy và phân bố thời điểm phát sinh |
| Tác dụng phụ chậm | Khiếu nại, hủy hoặc hoàn tiền xuất hiện sau lợi ích đầu tiên | Chỉ số bảo vệ có cửa sổ quan sát đủ dài |
| Thay đổi môi trường | Hiệu ứng khác ở mùa cao điểm hoặc chiến dịch mới | Bối cảnh lịch, nguồn người dùng và tương tác với thay đổi khác |

Đây là các giả thuyết giải thích, không phải kết luận có thể rút ra chỉ từ hình dạng một đường biểu đồ. Nhóm cần đối chiếu với thiết kế thử nghiệm, dữ liệu hành vi và nghiên cứu người dùng.

## 2. Chốt câu hỏi dài hạn trước khi chạy thử nghiệm

Một câu hỏi có thể đo được nên xác định rõ:

> Với nhóm người dùng nào, việc được phân vào trải nghiệm nào, so với trải nghiệm nào, làm thay đổi kết quả gì trong khoảng thời gian nào?

Ví dụ:

> Với workspace mới đủ điều kiện tham gia, phân vào luồng bắt đầu bằng mẫu dự án thay vì luồng thiết lập hiện tại có làm tăng tỷ lệ workspace còn hoạt động vào ngày 90, đồng thời không làm tăng quá mức tỷ lệ cần hỗ trợ trong 90 ngày đầu hay không?

Để câu hỏi này có thể thực thi, bản kế hoạch cần chốt thêm:

- **Đơn vị phân nhóm:** workspace, tài khoản hay người dùng. Chọn đơn vị phù hợp với việc các thành viên có thể ảnh hưởng lẫn nhau.
- **Mốc bắt đầu:** thời điểm được phân nhóm hoặc một thời điểm đủ điều kiện đã định nghĩa trước, không tùy chọn sau khi thấy kết quả.
- **Kết quả đích:** định nghĩa chính xác của “còn hoạt động”, “gia hạn” hay “giá trị tạo ra”.
- **Cửa sổ đo:** ngày cụ thể, khoảng ngày hoặc tổng tích lũy. “Hoạt động ở ngày 90” khác “đã từng hoạt động trong 90 ngày”.
- **Quần thể phân tích:** ai thuộc mẫu số, xử lý tài khoản xóa hoặc thiếu dữ liệu ra sao.
- **Mức thay đổi đáng để hành động:** lợi ích tối thiểu và rủi ro tối đa chấp nhận được.
- **Quy tắc quyết định:** mở rộng, sửa, thử lại, dừng hoặc giữ nguyên khi bằng chứng chưa đủ.

Kế hoạch trước thử nghiệm giúp phân biệt một phát hiện đã dự tính với một câu chuyện được xây sau khi xem hàng chục chỉ số.

## 3. Chọn thước đo và thời hạn theo cơ chế sản phẩm

### Một hệ chỉ số gọn nhưng đủ

Không cần biến mọi chỉ số kinh doanh thành mục tiêu của cùng một thử nghiệm. Có thể tổ chức thành bốn lớp:

| Lớp chỉ số | Vai trò | Ví dụ |
|---|---|---|
| Kết quả dài hạn chính | Trả lời quyết định sản phẩm | Tỷ lệ workspace còn hoạt động ở D90 |
| Tín hiệu sớm | Giúp hiểu đường đi tới kết quả | Tỷ lệ tạo ba công việc thật trong bảy ngày |
| Chỉ số bảo vệ | Giới hạn tác hại hoặc chi phí | Tỷ lệ workspace cần hỗ trợ; lỗi nghiêm trọng; hoàn tiền |
| Chỉ số chẩn đoán | Giải thích cơ chế và chất lượng triển khai | Tỷ lệ xem mẫu, hoàn thành thiết lập, số phiên sử dụng |

Tín hiệu sớm hữu ích cho phát hiện sự cố và học hỏi, nhưng không được tự nâng thành kết quả chính chỉ vì đẹp hơn kết quả dài hạn.

### “Dài hạn” không phải một số ngày dùng cho mọi sản phẩm

Thời hạn nên bao phủ đủ cơ hội để hành vi hoặc hậu quả quan trọng xảy ra. Với tính năng dùng hằng ngày, vài tuần có thể cho thấy quá trình làm quen. Với sản phẩm gia hạn theo tháng, cần quan sát các chu kỳ gia hạn liên quan. Với sản phẩm dùng theo mùa, việc kéo dài vài tuần trong cùng một mùa có thể vẫn chưa trả lời được câu hỏi cho mùa khác.

Khi lập kế hoạch, cân nhắc:

1. Người dùng cần bao lâu để nhận giá trị đầu tiên?
2. Hành vi lặp lại sau bao lâu?
3. Tác hại có thể xuất hiện trễ đến mức nào?
4. Có đủ người dùng và thời gian để ước lượng hiệu ứng với độ chính xác cần thiết không?
5. Việc giữ nhóm đối chứng có còn an toàn, hợp lý và phù hợp cam kết với người dùng không?

Một thử nghiệm dài nhưng quá ít đơn vị độc lập vẫn có thể cho khoảng bất định rộng. Thời gian không tự thay thế cỡ mẫu, và tăng số lần ghi sự kiện của cùng một người không đồng nghĩa tăng tương ứng số quan sát độc lập.

### Tách thời gian tuyển mẫu và thời gian theo dõi

Giả sử tuyển các workspace mới trong bốn tuần, rồi theo dõi mỗi workspace đủ 90 ngày. Báo cáo cuối cho toàn bộ cohort chỉ sẵn sàng khi workspace được tuyển cuối cùng hoàn thành cửa sổ đo, cộng độ trễ dữ liệu.

```mermaid
flowchart TD
    A["Chốt câu hỏi, chỉ số và quy tắc quyết định"] --> B["Tuyển mẫu trong bốn tuần và phân nhóm workspace"]
    B --> C["Giữ trải nghiệm A hoặc B, theo dõi từng workspace đến D90"]
    C --> D{"Có rủi ro nghiêm trọng cần dừng?"}
    D -->|Có| E["Dừng theo quy tắc an toàn, ghi sai lệch và giới hạn"]
    D -->|Không| F{"Cohort cuối đủ D90 và dữ liệu đã về đủ?"}
    F -->|Chưa| G["Giữ trạng thái chờ dữ liệu, hẹn mốc kiểm tra tiếp"]
    G --> C
    F -->|Đủ| H["Khóa dữ liệu, kiểm tra chất lượng và phân tích theo kế hoạch"]
    H --> I["Đối chiếu lợi ích và chỉ số bảo vệ, chốt hành động"]
    I --> J["Lưu hồ sơ có phiên bản, người phụ trách và điều kiện xem lại"]
    E --> J
```

Không lấy người tham gia sớm đã đủ 90 ngày so với người tham gia muộn mới có 20 ngày như thể mọi người có cùng cơ hội tạo kết quả. Báo cáo trung gian cần ghi rõ cohort nào đã trưởng thành và bao nhiêu đơn vị còn đang chờ đủ thời hạn.

## 4. Giữ khả năng suy luận nhân quả trong theo dõi dài hạn

### Giữ phân nhóm ổn định và dùng đối chứng đồng thời

Nếu mục tiêu là đo tác động của việc được cung cấp trải nghiệm, hãy duy trì phân nhóm ổn định trong thời hạn đã định. Nhóm đối chứng được quan sát cùng giai đoạn lịch giúp kiểm soát các biến động chung tốt hơn so sánh đơn thuần trước và sau ra mắt.

Trong sản phẩm cộng tác, hai người cùng workspace có thể chia sẻ nội dung và cách làm việc. Phân một người vào A, người kia vào B có thể làm trải nghiệm hai nhóm bị trộn lẫn. Khi phân nhóm theo workspace, việc phân tích cũng cần tôn trọng cấu trúc này. Không xem mọi sự kiện của mọi thành viên như những quan sát độc lập.

### Phân tích theo nhóm được phân ban đầu

Phân tích theo nhóm phân ngẫu nhiên ban đầu thường được gọi là **intention-to-treat**, viết tắt ITT. Cách này trả lời tác động của chính sách cung cấp trải nghiệm, gồm cả thực tế có người không sử dụng tính năng.

Các phân tích chỉ gồm người đã bấm vào tính năng hoặc còn quay lại thường không còn giữ nguyên lợi thế của phân nhóm ngẫu nhiên. Tính năng có thể tự ảnh hưởng đến việc ai bấm và ai quay lại. Chọn những người đó sau phân nhóm có thể tạo ra khác biệt do chọn mẫu, không chỉ do trải nghiệm.

Có thể báo cáo phân tích bổ sung về mức sử dụng để hiểu cơ chế, nhưng phải ghi rõ nó không thay thế kết quả ITT. Nếu cần ước lượng một câu hỏi nhân quả khác, phải có phương pháp và giả định phù hợp, không chỉ đổi bộ lọc.

### Holdout dài hạn dùng để trả lời câu hỏi nào?

**Holdout** là một nhóm được giữ ngoài thay đổi trong thời gian xác định để còn đối chứng. Có thể dùng cho một tính năng riêng hoặc một gói thay đổi, nhưng hai mục tiêu này khác nhau:

- Nếu chỉ khác đúng một tính năng, có thể nghiên cứu tác động của tính năng đó trong bối cảnh các thành phần khác.
- Nếu holdout không nhận nhiều thay đổi liên tiếp, chênh lệch phản ánh cả gói thay đổi và tương tác của chúng, không tự tách được công lao của từng tính năng.

Nếu muốn mở rộng sản phẩm trước khi hết thời hạn theo dõi, phải thiết kế trước việc giữ đối chứng và quần thể phân tích còn lại. Nếu chọn ngẫu nhiên một mẫu con để tiếp tục giữ đối chứng, cần biết chính xác ai còn giữ phân nhóm, cỡ mẫu cuối và câu hỏi mà giai đoạn tiếp theo trả lời. Không gọi phần dữ liệu sau khi hai nhóm đã nhận cùng trải nghiệm là bằng chứng của một đối chứng vẫn còn nguyên.

Tỷ lệ holdout phải tính từ nhu cầu độ chính xác, rủi ro, quy mô người dùng và chi phí cơ hội. Không có một tỷ lệ nhỏ cố định luôn đủ cho mọi sản phẩm.

### Không giữ đối chứng bằng mọi giá

Không duy trì trải nghiệm đã biết gây hại nghiêm trọng, lỗ hổng bảo mật hoặc vi phạm nghĩa vụ với người dùng chỉ để thu thập thêm dữ liệu. Cần định trước ngưỡng dừng khẩn cấp, người có quyền dừng và cách ghi nhận việc dừng. Khi dừng sớm, báo cáo giới hạn của kết quả thay vì diễn giải như một thử nghiệm hoàn tất theo kế hoạch.

Nếu không còn đối chứng ngẫu nhiên, vẫn có thể theo dõi kết quả vận hành, khảo sát, phỏng vấn hoặc dùng thiết kế đánh giá khác. Tuy nhiên, phải mô tả rõ giả định và yếu tố gây nhiễu. Đường doanh thu đi lên sau ra mắt không tự chứng minh tính năng gây ra mức tăng đó.

## 5. Vận hành phép đo mà không tạo sai lệch

### Định nghĩa mẫu số trước khi xem kết quả

Ví dụ, tỷ lệ hoạt động D90 có thể được định nghĩa:

```text
Số workspace được phân nhóm có ít nhất ba công việc thật
được cập nhật trong khoảng D84–D90
-------------------------------------------------------
Tổng số workspace hợp lệ được phân nhóm trong cohort
```

Trong định nghĩa này, workspace không quay lại vẫn nằm ở mẫu số. Chỉ tính trên workspace còn truy cập sẽ trả lời một câu hỏi khác và dễ che mất việc người dùng rời bỏ sản phẩm.

Cần phân biệt:

- **Không phát sinh kết quả:** hệ thống ghi nhận đầy đủ, workspace không có hoạt động đạt định nghĩa.
- **Chưa đủ thời gian theo dõi:** workspace chưa tới D90.
- **Không quan sát được:** mất telemetry, lỗi nối định danh hoặc không còn dữ liệu hợp lệ để đo.

Không tự coi cả ba trường hợp là số 0. Với dữ liệu thiếu, báo cáo tỷ lệ thiếu theo nhóm, nguyên nhân, quy tắc xử lý và phân tích độ nhạy phù hợp. Với dữ liệu chưa trưởng thành, dùng cohort đủ cửa sổ hoặc một phương pháp thời gian-tới-sự-kiện phù hợp; không loại tùy ý theo kết quả quan sát được.

### Theo dõi sức khỏe thử nghiệm

Trong suốt thử nghiệm, kiểm tra các vấn đề có thể làm mất giá trị kết quả:

- Tỷ lệ phân nhóm có lệch bất thường so với kế hoạch không?
- Có đơn vị bị chuyển nhóm, nhận cả hai trải nghiệm hoặc không tải được biến thể không?
- Event, múi giờ, bộ lọc nội bộ và quy tắc nối định danh có thay đổi không?
- Tỷ lệ mất dữ liệu hoặc độ trễ có khác giữa hai nhóm không?
- Tính năng khác, chiến dịch hoặc chính sách giá có tác động không cân bằng không?
- Định nghĩa chỉ số có được áp dụng giống nhau trên toàn bộ cửa sổ đo không?

Lệch tỷ lệ mẫu bất thường là tín hiệu cần điều tra, không phải một kết quả sản phẩm. Nếu phát hiện lỗi, ghi lại thời điểm, phạm vi ảnh hưởng, cách xử lý và hậu quả với việc diễn giải. Không âm thầm xóa những ngày bất lợi.

### Tách quan sát an toàn khỏi quyết định hiệu quả

Có thể theo dõi lỗi nghiêm trọng thường xuyên để bảo vệ người dùng. Việc đó khác với kiểm định hiệu quả mỗi ngày rồi dừng ở lần đầu có kết quả thuận lợi.

Nếu dùng kiểm định tại một thời điểm cố định, tuân thủ mốc phân tích đã định. Nếu cần ra quyết định liên tục, dùng thiết kế tuần tự phù hợp ngay từ đầu. Nhiều lần nhìn kết quả, nhiều mốc thời gian và nhiều phân nhóm làm tăng cơ hội tìm thấy một chênh lệch ngẫu nhiên; không thể xử lý bằng cách chỉ lưu lần báo cáo đẹp nhất.

## 6. Đọc diễn biến dài hạn đúng cách

### Dùng cả thời gian lịch và tuổi trải nghiệm

Hai biểu đồ bổ trợ nhau:

- **Theo thời gian lịch:** giúp phát hiện chiến dịch, ngày lễ, sự cố hoặc thay đổi hệ thống.
- **Theo số ngày kể từ phân nhóm:** giúp xem hiệu ứng mới lạ, học cách dùng và hình thành thói quen.

Khi so sánh hiệu ứng ở tuần đầu với tháng thứ ba, ưu tiên so cùng quần thể ban đầu đã đủ thời gian theo dõi. Nếu tháng thứ ba chỉ còn một nhóm người sống sót, thay đổi của đường biểu đồ có thể đến từ thay đổi thành phần mẫu.

### Báo cáo độ lớn và độ bất định

Một bảng kết quả có ích cần có:

- Số đơn vị hợp lệ của từng nhóm.
- Giá trị cơ sở và giá trị biến thể.
- Chênh lệch tuyệt đối, kèm đơn vị.
- Chênh lệch tương đối nếu giúp hiểu quy mô.
- Khoảng bất định, phương pháp tính và thời điểm phân tích.
- Ngưỡng đáng để hành động, ngưỡng rủi ro và tình trạng dữ liệu.

Ví dụ, từ 24% lên 24,5% là tăng **0,5 điểm phần trăm**, tương đương khoảng **2,08% tương đối**. Hai cách viết không thay thế cho nhau. Chỉ nêu “tăng 2,08%” dễ khiến người đọc hiểu sai quy mô tuyệt đối.

Khoảng tin cậy bao gồm 0 không chứng minh hai trải nghiệm tương đương. Nếu cần kết luận “không gây suy giảm đáng kể”, phải định nghĩa biên suy giảm chấp nhận được và dùng thiết kế, cỡ mẫu, phương pháp tương ứng.

### Đừng cộng hoặc nhân hiệu ứng một cách máy móc

- Chênh lệch tỷ lệ ở D7 và D90 không phải hai khoản có thể cộng thành “tổng tác động”.
- Không lấy tăng trưởng tuần đầu nhân với 52 để khẳng định tăng trưởng năm.
- Không quy tác động của nhiều tính năng thử riêng thành tổng tác động chắc chắn khi bật cùng lúc.
- Doanh thu tích lũy cần xét cả hoàn tiền, chi phí và dịch chuyển thời điểm mua khi phù hợp với quyết định.

Ngoại suy có thể hỗ trợ lập kế hoạch nếu nêu giả định và các kịch bản. Phần ngoại suy phải tách khỏi kết quả đã quan sát.

## 7. Sản phẩm mẫu: hồ sơ quyết định khi thắng ở kích hoạt nhưng chưa đủ điều kiện mở rộng

### Thiết kế và dữ kiện

Đây là dữ liệu giả định dùng để học, không phải chuẩn hiệu năng của ngành.

Một sản phẩm quản lý công việc thử luồng bắt đầu bằng mẫu dự án, nhằm giảm khó khăn của workspace mới khi tạo công việc đầu tiên.

- Phân ngẫu nhiên 20.000 workspace mới đủ điều kiện, 10.000 vào A và 10.000 vào B.
- A là luồng hiện tại; B là luồng dùng mẫu dự án.
- Phân nhóm theo workspace; mọi thành viên trong workspace nhận cùng trải nghiệm.
- Tất cả workspace trong báo cáo đã được theo dõi đủ 90 ngày, dữ liệu đã khóa, không có lỗi đo lường được phát hiện trong các kiểm tra đã thực hiện.
- Chỉ số chính là có ít nhất ba công việc thật được cập nhật trong D84–D90.
- Kích hoạt D7 là tạo ít nhất ba công việc thật trong bảy ngày đầu, chỉ đóng vai trò tín hiệu sớm.
- Chỉ số bảo vệ là workspace có ít nhất một yêu cầu hỗ trợ trong 90 ngày.

Nhóm đã chốt trước: chỉ xem xét mở rộng khi ước lượng cải thiện giữ chân đạt ít nhất 1 điểm phần trăm, có bằng chứng chiều tác động dương theo kế hoạch phân tích, và có đủ bằng chứng để loại trừ mức tăng yêu cầu hỗ trợ vượt 0,3 điểm phần trăm. Đây là quy tắc minh họa của nhóm, không phải ngưỡng áp dụng chung.

### Kết quả sau khi đủ cửa sổ

| Chỉ số | A: hiện tại | B: mẫu dự án | B trừ A | Khoảng tin cậy 95% xấp xỉ cho chênh lệch |
|---|---:|---:|---:|---:|
| Kích hoạt D7 | 4.000/10.000 = 40% | 4.400/10.000 = 44% | +4,00 điểm % | [+2,63; +5,37] điểm % |
| Hoạt động D90 | 2.400/10.000 = 24% | 2.450/10.000 = 24,5% | +0,50 điểm % | [−0,69; +1,69] điểm % |
| Có yêu cầu hỗ trợ trong 90 ngày | 200/10.000 = 2% | 270/10.000 = 2,7% | +0,70 điểm % | [+0,28; +1,12] điểm % |

Các khoảng trên minh họa xấp xỉ thông thường cho hai tỷ lệ với workspace độc lập, tại một lần phân tích cuối. Chúng là các khoảng riêng từng chỉ số, chưa phải một thủ tục kiểm soát mọi phép so sánh nếu nhóm mở rộng thêm nhiều chỉ số hoặc phân nhóm. Trong thực tế cần dùng phương pháp đúng với thiết kế và kế hoạch phân tích đã chọn.

### Diễn giải để ra quyết định

1. **Kích hoạt tăng rõ, nhưng chưa trả lời câu hỏi dài hạn.** Người dùng có thể dễ bắt đầu hơn mà chưa hình thành được quy trình làm việc bền vững.
2. **Dữ liệu giữ chân còn bất định.** Khoảng ước lượng vẫn bao gồm cả suy giảm nhỏ và cải thiện có ý nghĩa. Không thể nói B không có tác dụng, cũng chưa đủ bằng chứng để gọi B là thắng dài hạn.
3. **Chỉ số bảo vệ không đạt điều kiện an toàn đã đặt.** Mức tăng hỗ trợ ước lượng là 0,70 điểm phần trăm và cận trên 1,12 cao hơn nhiều so với giới hạn 0,30. Dữ liệu chưa loại trừ rủi ro vượt giới hạn. Không nên nói đã chứng minh mức tăng thực chắc chắn lớn hơn 0,30, vì khoảng vẫn chứa các giá trị thấp hơn ngưỡng đó.
4. **Không mở rộng theo quy tắc đã chốt.** Có cơ sở để điều tra vì sao mẫu dự án tạo thêm nhu cầu hỗ trợ, sửa trải nghiệm và lập thử nghiệm mới. Phỏng vấn hoặc phân loại nội dung yêu cầu hỗ trợ giúp hình thành giả thuyết, không tự biến giả thuyết đó thành nguyên nhân đã được xác nhận.

Kết luận nên lưu là:

> Biến thể B cải thiện kích hoạt D7 trong thử nghiệm này. Sau 90 ngày, chưa có bằng chứng đủ mạnh về cải thiện giữ chân theo ngưỡng quyết định; yêu cầu hỗ trợ không đạt tiêu chí bảo vệ. Quyết định không mở rộng phiên bản này, điều tra điểm gây khó hiểu và kiểm chứng bản sửa trong thử nghiệm mới.

Không ghi “mẫu dự án làm tăng giữ chân” chỉ vì 24,5% lớn hơn 24%. Cũng không ghi “mẫu dự án không có giá trị” vì kết quả chưa cho phép kết luận rộng như vậy.

### Hồ sơ đầu ra hoàn chỉnh

Bảng sau là bản tóm tắt có thể đưa vào repository cho chính tình huống giả định này. Các vai trò là người chịu trách nhiệm trong ca học, không phải thông tin về một tổ chức có thật. Để quy tắc ra quyết định thực thi được, giả định kế hoạch đã chốt từ trước sử dụng cận dưới khoảng 95% lớn hơn 0 cho chiều tác động dương, và cận trên khoảng 95% không quá +0,30 điểm phần trăm cho chỉ số hỗ trợ.

| Trường hồ sơ | Giá trị đã hoàn thiện cho EXP-ONBOARD-014 |
|---|---|
| Vấn đề và cơ chế giả thuyết | Workspace mới khó tạo công việc đầu tiên; mẫu dự án được kỳ vọng giúp bắt đầu nhanh rồi hình thành thói quen |
| Phạm vi quyết định | Có mở rộng luồng mẫu dự án cho workspace mới đủ điều kiện hay không; không suy rộng cho khách hàng cũ |
| Thiết kế | Ngẫu nhiên 1:1 theo workspace; 10.000 A dùng luồng hiện tại, 10.000 B dùng mẫu dự án; giữ cùng trải nghiệm đến hết D90 |
| Trưởng thành và chất lượng | Toàn bộ 20.000 workspace đã đủ D90; dữ liệu đã khóa; chưa phát hiện lỗi trong các kiểm tra đã thực hiện |
| Kết quả chính | Hoạt động D84–D90: A 24%, B 24,5%; chênh lệch +0,50 điểm phần trăm; khoảng 95% [−0,69; +1,69] |
| Tín hiệu sớm | Kích hoạt D7: A 40%, B 44%; +4 điểm phần trăm, tương đương +10% tương đối; không thay kết quả chính |
| Chỉ số bảo vệ | Có yêu cầu hỗ trợ trong 90 ngày: A 2%, B 2,7%; +0,70 điểm phần trăm; khoảng 95% [+0,28; +1,12] |
| Đối chiếu điều kiện | Giữ chân chưa đạt ước lượng +1 điểm phần trăm, cận dưới chưa dương; hỗ trợ có cận trên +1,12 vượt +0,30 nên chưa loại trừ rủi ro quá giới hạn |
| Quyết định hiện hành | Không mở rộng B; kết luận dài hạn chưa đủ bằng chứng, không ghi là tương đương hay không có tác dụng |
| Hành động và người chịu trách nhiệm | PM cùng hỗ trợ phân loại yêu cầu hỗ trợ; kỹ sư kiểm tra luồng gây nhầm lẫn; người phân tích đề xuất kế hoạch thử bản sửa |
| Điều kiện và mốc xem lại | Trong bảy ngày sau cuộc họp quyết định, PM rà soát giả thuyết nguyên nhân và bản kế hoạch tiếp theo; chỉ đánh giá mở rộng bản sửa bằng thử nghiệm mới đủ cửa sổ và đạt tiêu chí đã chốt |
| Bằng chứng và phiên bản | Bản kết quả D90 v1 gồm bảng ba chỉ số ở trên và thiết kế trong mục này; lưu riêng với báo cáo D7, chỉ phân phối số liệu tổng hợp |
| Giới hạn áp dụng | Dữ liệu giả định minh họa; khoảng từng chỉ số không thay thế kế hoạch kiểm soát nhiều phép so sánh; chưa chứng minh cơ chế gây yêu cầu hỗ trợ |

**Ba lựa chọn thiết kế và lý do:**

1. **Phân nhóm workspace thay vì từng thành viên:** tránh việc thành viên chia sẻ mẫu và làm nhiễm trải nghiệm của người khác trong cùng nhóm làm việc; phép phân tích phải dùng đúng đơn vị độc lập đó.
2. **Tách D7, D90 và hỗ trợ:** một chỉ số tối ưu tốc độ bắt đầu không được thay mặt cho giá trị lặp lại hoặc che chi phí hỗ trợ; ngưỡng chốt trước ngăn việc đổi luật sau khi thấy số đẹp.
3. **Lưu kết quả D90 theo phiên bản cùng hành động có chủ sở hữu:** người đọc biết chính xác bằng chứng nào dẫn đến quyết định, trong khi câu hỏi còn mở được chuyển thành việc kiểm chứng thay vì kết luận chắc chắn.

**Nhánh ngoại lệ:** Nếu trước khi khóa dữ liệu phát hiện A đã được chuyển sang B ở D30, không ghi hồ sơ như thiết kế A/B liên tục đến D90 còn nguyên. Chuyển trạng thái sang “cần thẩm định do thay đổi trải nghiệm”, giữ nguyên bảng kết quả đã quan sát nhưng đánh dấu giới hạn áp dụng, ghi mốc chuyển và phiên bản cấu hình. Phân nhóm ban đầu khi đó có thể hỗ trợ câu hỏi về **hai lịch sử tiếp cận khác nhau**, không còn trả lời tác động của B liên tục so với A liên tục trong 90 ngày. Nếu việc chuyển là để xử lý nguy cơ nghiêm trọng, ưu tiên an toàn rồi ghi nhận sai lệch; không duy trì đối chứng gây hại để cứu phép đo.

## 8. Experiment repository cần lưu điều gì?

**Experiment repository** là kho lưu hồ sơ thử nghiệm và bằng chứng liên quan. Giá trị của nó nằm ở khả năng tái dựng câu hỏi, cách đo, kết quả và quyết định, không nằm ở số lượng slide được cất giữ.

Một hồ sơ có ích cần trả lời được năm nhóm câu hỏi.

### Câu hỏi và quyết định

- Người dùng gặp vấn đề gì, bằng chứng ban đầu đến từ đâu?
- Giả thuyết cơ chế là gì?
- Thử nghiệm nhằm quyết định điều gì trên lộ trình hoặc kế hoạch ra mắt?
- Lợi ích tối thiểu và giới hạn rủi ro đã chốt là gì?

### Thiết kế và phạm vi áp dụng

- Ai đủ điều kiện, ai bị loại và vì sao?
- Đơn vị phân nhóm, đơn vị phân tích, tỷ lệ phân bổ là gì?
- A và B khác nhau chính xác ở đâu? Có ảnh, mô tả luồng và phiên bản sản phẩm không?
- Thời gian tuyển mẫu, theo dõi, khóa dữ liệu và các mốc đánh giá là khi nào?
- Có holdout không, giữ đến khi nào, và câu hỏi nào sẽ không trả lời được?

### Định nghĩa và nguồn dữ liệu

- Chỉ số chính, chỉ số bảo vệ, tín hiệu sớm được tính thế nào?
- Mẫu số, cửa sổ thời gian, múi giờ và quy tắc xử lý dữ liệu thiếu là gì?
- Truy vấn, bảng dữ liệu, phiên bản mã phân tích và bộ lọc nào tạo ra kết quả?
- Kiểm tra chất lượng nào đã thực hiện; còn cảnh báo nào chưa xử lý?

### Kết quả và độ chắc chắn

- Kết quả theo kế hoạch là gì, kèm số mẫu và độ bất định?
- Những phân tích nào phát sinh sau khi xem dữ liệu?
- Có đổi phạm vi, dừng sớm hoặc thay thiết kế không?
- Kết luận nào được dữ liệu hỗ trợ, kết luận nào còn là giả thuyết?

### Quyết định và việc còn phải làm

- Mở rộng, giữ nguyên, thu hồi hay thử lại? Vì sao?
- Ai chịu trách nhiệm hành động, khi nào xem lại, điều kiện nào làm đổi quyết định?
- Thử nghiệm này liên quan, lặp lại hay mâu thuẫn với thử nghiệm nào trước đó?
- Sau triển khai, còn câu hỏi dài hạn nào chưa có câu trả lời?

Một kết quả không rõ, kết quả âm hoặc thử nghiệm hỏng vẫn cần được lưu. Chúng có thể ngăn nhóm lặp lại một phép đo sai hoặc đầu tư tiếp vào giả định thiếu bằng chứng.

## 9. Mẫu hồ sơ thực dụng và ví dụ ghi kết luận

Có thể dùng trang tài liệu, bảng dữ liệu có cấu trúc hoặc hệ thống chuyên dụng. Chọn công cụ mà nhóm có thể tìm kiếm và duy trì; đừng để việc chọn công cụ làm chậm việc ghi lại bằng chứng.

```text
MÃ THỬ NGHIỆM: EXP-ONBOARD-014
TIÊU ĐỀ: Mẫu dự án cho workspace mới
TRẠNG THÁI: Hoàn tất phân tích D90; không mở rộng phiên bản B
CHỦ SỞ HỮU / NGƯỜI PHÂN TÍCH / NGƯỜI DUYỆT: [điền vai trò và tên]

VẤN ĐỀ VÀ QUYẾT ĐỊNH
- Vấn đề người dùng:
- Bằng chứng dẫn tới giả thuyết:
- Cơ chế dự kiến:
- Quyết định thử nghiệm cần hỗ trợ:

KẾ HOẠCH ĐÃ CHỐT TRƯỚC KHI CHẠY
- Đối tượng, đơn vị phân nhóm, tỷ lệ phân bổ:
- A / B và phiên bản trải nghiệm:
- Tuyển mẫu từ [ngày bắt đầu] đến [ngày kết thúc]; theo dõi [số ngày] ngày; khóa dữ liệu [thời điểm sau độ trễ]
- Chỉ số chính và định nghĩa:
- Chỉ số bảo vệ, ngưỡng chấp nhận:
- Tín hiệu sớm và chỉ số chẩn đoán:
- Cỡ mẫu, độ chính xác hoặc hiệu ứng tối thiểu dự kiến phát hiện:
- Phương pháp phân tích, lịch xem hiệu quả, quy tắc dừng:
- Người chịu trách nhiệm kiểm tra và lịch cập nhật dài hạn:

KẾT QUẢ
- Số đơn vị mỗi nhóm, tình trạng trưởng thành dữ liệu:
- Chất lượng dữ liệu và sai lệch so với kế hoạch:
- Giá trị A, B, chênh lệch tuyệt đối, khoảng bất định:
- Phân tích định trước:
- Phân tích khám phá sau khi xem kết quả:
- Giới hạn và câu hỏi còn mở:

QUYẾT ĐỊNH
- Hành động và lý do:
- Điều kiện xem lại:
- Người thực hiện / hạn xử lý:
- Trạng thái triển khai thực tế:

BẰNG CHỨNG VÀ LIÊN KẾT
- Bản kế hoạch đã chốt:
- Truy vấn / phiên bản phân tích / định nghĩa chỉ số:
- Ảnh hoặc mô tả biến thể:
- Báo cáo kết quả tại từng mốc:
- Thử nghiệm liên quan và thay đổi sản phẩm tiếp theo:
- Nhật ký cập nhật, người cập nhật, ngày cập nhật:
```

Các ô chưa có dữ liệu phải để là “chưa có” hoặc “chờ xác minh”, không điền một con số hợp lý cho đủ mẫu. Đường dẫn là tham chiếu tới bằng chứng, không thay thế phần tóm tắt mà người đọc cần để hiểu quyết định.

### Cách ghi một dòng tóm tắt có thể dùng lại

**Yếu:** “Onboarding mới thắng 10%, nên triển khai.”

**Tốt hơn:** “Trên workspace mới được phân ngẫu nhiên, luồng mẫu dự án tăng kích hoạt D7 từ 40% lên 44%, tương đương +4 điểm phần trăm hay +10% tương đối. Ở D90, giữ chân tăng ước lượng +0,5 điểm phần trăm với khoảng 95% [−0,69; +1,69]; chưa đạt tiêu chí mở rộng. Tỷ lệ cần hỗ trợ tăng và chưa đạt giới hạn bảo vệ. Không mở rộng phiên bản B.”

Dòng tóm tắt tốt giữ đúng quần thể, thời hạn và độ bất định. Người tìm lại sau sáu tháng không phải đoán “thắng” là thắng ở chỉ số nào.

## 10. Biến kho kết quả thành trí nhớ của nhóm sản phẩm

### Thiết kế khả năng tìm kiếm

Gắn nhãn theo các chiều nhóm thực sự dùng khi đặt câu hỏi:

- Vấn đề người dùng hoặc nhu cầu cần đáp ứng.
- Giai đoạn hành trình: bắt đầu, kích hoạt, sử dụng lặp lại, gia hạn.
- Khu vực sản phẩm, nền tảng, thị trường hoặc nhóm người dùng liên quan.
- Cơ chế thử nghiệm: giảm số bước, hướng dẫn, mặc định, định giá.
- Trạng thái: đang chạy, chờ đủ dữ liệu, hoàn tất, dừng do rủi ro, không hợp lệ.
- Quyết định và mức độ chắc chắn của bằng chứng.

Không chỉ gắn nhãn “thành công” và “thất bại”. Một thử nghiệm có thể tăng chuyển đổi nhưng làm xấu chỉ số bảo vệ, hoặc không kết luận được vì thiếu độ chính xác. Hai nhãn đó làm mất thông tin cần cho quyết định sau này.

### Tách kết quả bất biến và nhận định được cập nhật

Lưu bản kế hoạch đã chốt và các mốc kết quả bằng phiên bản có ngày. Khi có dữ liệu D90, thêm kết quả và điều chỉnh kết luận hiện hành, nhưng giữ lại việc tại D7 nhóm đã biết gì và chưa biết gì.

Ví dụ:

```text
D7: Kích hoạt tăng; chưa kết luận giữ chân dài hạn.
D30: Cohort đầu đã đủ 30 ngày; chưa phải báo cáo D90.
D90 sau cohort cuối: Khóa dữ liệu, phân tích theo kế hoạch.
Sau quyết định: Ghi trạng thái không mở rộng và đầu việc kiểm chứng bản sửa.
```

Nếu truy vấn bị sửa lỗi, cần đánh dấu kết quả trước là không còn hiệu lực, ghi nguyên nhân và liên kết bản thay thế. Không chỉ sửa con số trong trang cũ rồi để người đọc tưởng kết luận chưa từng thay đổi.

### Tái sử dụng bằng chứng có điều kiện

Trước khi dùng một thử nghiệm để ưu tiên tính năng mới, kiểm tra xem đối tượng, vấn đề, phiên bản sản phẩm, kênh thu hút và bối cảnh thị trường còn tương đồng không. Bằng chứng cũ có thể là điểm xuất phát tốt nhưng không tự bảo đảm hiệu ứng hiện tại.

Khi nhiều thử nghiệm cùng hướng, có thể tổng hợp để hình thành hiểu biết rộng hơn. Vẫn phải xem chúng có đo cùng khái niệm, trên cùng đối tượng và với thiết kế so sánh được hay không. Năm thử nghiệm đo năm chỉ số khác nhau không tự trở thành năm lần xác nhận cùng một giả thuyết.

## 11. Phân công, lịch theo dõi và quyền truy cập

### Đặt trách nhiệm trước khi dữ liệu đến

Một thử nghiệm không nên “hoàn tất” về mặt tổ chức khi kết quả chính vẫn chưa đến hạn. Có thể tách trạng thái: kết thúc tuyển mẫu, chờ trưởng thành dữ liệu, hoàn tất phân tích, hoàn tất hành động.

| Vai trò | Trách nhiệm thực tế |
|---|---|
| Người quản lý sản phẩm | Gắn thử nghiệm với quyết định, ngưỡng giá trị, lộ trình và việc tiếp theo |
| Người phân tích dữ liệu | Chốt định nghĩa, thiết kế phân tích, chất lượng dữ liệu và độ bất định |
| Kỹ sư phụ trách | Giữ phân nhóm và ghi nhận đúng, lưu phiên bản, xử lý sự cố |
| Đại diện vận hành hoặc hỗ trợ | Theo dõi tác dụng phụ và giúp hiểu nhu cầu hỗ trợ |
| Người có quyền quyết định | Chấp nhận hoặc từ chối mở rộng dựa trên bằng chứng và mức rủi ro |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng không nên để trách nhiệm cập nhật “thuộc về mọi người” mà không có người cụ thể.

Tại mỗi mốc đã hẹn, cập nhật đủ bốn điều: dữ liệu nào đã trưởng thành, kết luận nào thay đổi, quyết định có cần đổi không, ai làm việc tiếp theo. Nếu không còn đối chứng, ghi rõ từ thời điểm nào chỉ còn theo dõi vận hành.

### Bảo vệ dữ liệu và khả năng kiểm tra

Kho kết quả nên lưu số liệu tổng hợp và liên kết tới nguồn được kiểm soát quyền. Không sao chép email, nội dung yêu cầu hỗ trợ hay dữ liệu cá nhân của người dùng vào trang phổ biến toàn công ty khi không cần thiết.

Quy định rõ ai được đọc tóm tắt, ai được truy cập dữ liệu chi tiết, thời hạn lưu và người quản lý quyền. Nếu có yêu cầu xóa hoặc hạn chế dữ liệu, xử lý theo chính sách áp dụng, đồng thời ghi nhận ảnh hưởng đến khả năng tái lập phân tích. Không giữ dữ liệu cá nhân vô hạn chỉ vì lý do “để sau này kiểm tra”.

Khả năng tái lập cũng có giới hạn thực tế: nguồn dữ liệu có thể thay đổi hoặc phải xóa. Lưu phiên bản truy vấn, định nghĩa và thời điểm trích xuất giúp người đọc biết kết quả được tạo như thế nào, thay vì hứa chắc rằng mọi phép tính sẽ luôn chạy lại y hệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy kích hoạt D7 tăng rồi ghi “tăng giữ chân dài hạn” | Đổi tín hiệu sớm thành kết quả đích mà chưa kiểm chứng quan hệ; dễ ưu tiên luồng hấp dẫn lúc đầu nhưng không tạo giá trị lặp lại | Giữ nguyên chỉ số chính D90 đã chốt; ghi D7 là tín hiệu sớm và trạng thái “chờ D90” khi chưa đủ cửa sổ |
| Cho workspace mới theo dõi 20 ngày vào mẫu D90 và tính không hoạt động là 0 | Nhầm chưa trưởng thành với không có kết quả; người vào muộn có ít cơ hội hơn | Tách cohort đủ cửa sổ với cohort đang chờ; công bố số lượng mỗi loại và thời điểm báo cáo cuối |
| Chỉ tính giữ chân trên workspace còn đăng nhập | Lọc theo một hành vi có thể bị biến thể tác động; loại người rời bỏ khiến tỷ lệ giữ chân đẹp giả | Giữ mẫu số theo phân nhóm ban đầu và quy tắc hợp lệ chốt trước; tách mất quan sát khỏi không quay lại |
| Mỗi ngày kiểm định rồi dừng ở ngày đầu có kết quả dương | Nhiều lần thử làm tăng cơ hội chọn trúng dao động ngẫu nhiên; khoảng cuối không còn ý nghĩa như một lần kiểm định cố định | Theo mốc phân tích đã chốt, hoặc dùng thiết kế tuần tự phù hợp từ đầu; theo dõi an toàn không đồng nghĩa tự do kiểm định hiệu quả |
| Chuyển A sang B ở D30 nhưng vẫn ghi “đối chứng 90 ngày” | Trải nghiệm thực tế không còn khớp câu hỏi; chênh lệch D90 phản ánh lịch sử tiếp cận khác nhau | Ghi mốc chuyển, trạng thái cấu hình, câu hỏi còn nhận diện được và giới hạn; không suy diễn thành A liên tục so với B liên tục |
| Khoảng giữ chân chứa 0 nên kết luận “hai luồng tương đương” | Không đủ bằng chứng về khác biệt bị nhầm thành bằng chứng không khác biệt; bỏ qua tác động có ý nghĩa vẫn nằm trong khoảng | Báo “chưa kết luận được”; nếu cần kết luận tương đương hoặc không suy giảm, đặt biên và thiết kế phân tích tương ứng trước |
| Chỉ lưu thử nghiệm thắng hoặc sửa đè số cũ sau khi phát hiện lỗi | Kho mất lịch sử giả thuyết và quyết định; người sau dùng nhầm kết quả đã bị thay thế | Lưu cả âm, chưa rõ và không hợp lệ; đánh dấu bản cũ, thêm phiên bản sửa và lý do, liên kết bằng chứng được kiểm soát quyền |

## Bài thực hành

Các dữ liệu dưới đây đều là tình huống giả định. Bốn bài độc lập, đi từ đọc kết quả đến xử lý chất lượng dữ liệu, thay đổi thiết kế và tổng hợp hồ sơ.

### Bài 1. Viết ghi chú quyết định từ một bảng kết quả

Sản phẩm quản lý công việc chỉ tuyển workspace mới đủ điều kiện; A là luồng hiện tại, B là luồng dùng mẫu dự án. Mỗi nhóm có 10.000 workspace được phân ngẫu nhiên và đã đủ D90. Kích hoạt D7 là tạo ít nhất ba công việc thật trong bảy ngày đầu; hoạt động D90 là có ít nhất ba công việc thật được cập nhật trong D84–D90. Số workspace kích hoạt D7: A 4.000, B 4.400; hoạt động D90: A 2.400, B 2.450; có yêu cầu hỗ trợ trong 90 ngày: A 200, B 270. Khoảng 95% cho chênh lệch B−A lần lượt là [+2,63; +5,37], [−0,69; +1,69], [+0,28; +1,12] điểm phần trăm. Chất lượng dữ liệu đã qua các kiểm tra đã định.

Quy tắc chốt trước: ước lượng giữ chân phải tăng ít nhất 1 điểm phần trăm và có cận dưới 95% dương; cận trên 95% của tăng hỗ trợ không được vượt +0,30 điểm phần trăm. Một đồng nghiệp viết: “Kích hoạt tăng 10%, hãy mở rộng B cho toàn bộ khách hàng.”

**Đầu ra:** Viết ghi chú quyết định nêu mức tăng kích hoạt tuyệt đối và tương đối, đánh giá hai điều kiện còn lại, phạm vi áp dụng đúng và hai việc cần làm tiếp. Không kết luận tương đương hay khẳng định mức tăng hỗ trợ thực chắc chắn vượt +0,30.

### Bài 2. Phân biệt chưa trưởng thành và mất quan sát

Một thử nghiệm khác phân ngẫu nhiên 600 workspace vào mỗi nhóm và đo tỷ lệ có hoạt động đạt định nghĩa trong D84–D90. Đến ngày báo cáo, mỗi nhóm có 400 workspace đủ D90 và 200 chưa đủ D90. Trong 400 workspace trưởng thành của A, quan sát được đầy đủ 360 workspace, có 90 đạt kết quả; 40 workspace còn lại mất telemetry nên không biết kết quả. Cả 400 workspace trưởng thành của B đều quan sát được, có 100 đạt kết quả. Ngoài 40 trường hợp nêu trên không có dữ liệu thiếu.

**Đầu ra:** Lập bảng số trưởng thành, đang chờ và mất quan sát theo nhóm; tính tỷ lệ thiếu trong cohort trưởng thành. Giả sử chỉ số là nhị phân, tính khoảng giá trị khả dĩ của tỷ lệ A nếu cả 40 trường hợp thiếu đều không đạt hoặc đều đạt. Giải thích vì sao chưa thể dùng tỷ lệ trên người quan sát được để kết luận hai nhóm tương đương; nêu hai hành động trước khi quyết định.

### Bài 3. Xử lý mất đối chứng vì yêu cầu an toàn

Thử nghiệm so sánh A liên tục với B liên tục trong 90 ngày, phân nhóm theo workspace và duy trì được phân nhóm đến hết D29. Ở D30 phát hiện lỗ hổng nghiêm trọng trong luồng A; người có thẩm quyền yêu cầu áp dụng bản B đã khắc phục cho cả hai nhóm ngay. Các thay đổi chỉ khác luồng này, định danh phân nhóm ban đầu vẫn được giữ, dữ liệu ghi nhận không bị mất.

**Đầu ra:** Viết bốn gạch đầu dòng cập nhật repository: hành động ngay; thay đổi thiết kế; câu hỏi nào không còn trả lời được và câu hỏi nào có thể xem xét dưới các giả định phù hợp; việc phải lưu để tránh báo cáo D90 sai. Không đề xuất giữ luồng có lỗ hổng để lấy đủ mẫu.

### Bài 4. Thiết kế hồ sơ và nhật ký sửa kết quả

EXP-SEARCH-021 phân nhóm theo tài khoản, so tìm kiếm hiện tại A với gợi ý truy vấn B trên tài khoản mới đủ điều kiện. Theo kế hoạch, chỉ số chính là còn sử dụng ở D60; D7 chỉ là tín hiệu sớm. Báo cáo v1 đã ghi tăng D7 +2 điểm phần trăm nhưng D60 còn đang chờ; chưa có khoảng bất định cho D7 được cung cấp trong đề. Hai ngày sau, người phân tích phát hiện truy vấn D7 đếm trùng kết quả ở B; kết quả sửa v2 chỉ tăng +0,5 điểm phần trăm. Cấu hình phân nhóm và dữ liệu gốc không đổi, chưa có quyết định mở rộng. D60 vẫn chưa đủ thời gian. PM cần hồ sơ để người đọc sau sáu tháng không dùng nhầm số cũ.

**Đầu ra:** Soạn hồ sơ tối thiểu tám trường có giá trị hoặc trạng thái rõ ràng, kèm nhật ký v1→v2. Ghi kết luận hiện tại, người phụ trách và điều kiện xem lại. Không bịa khoảng tin cậy, số mẫu hoặc hiệu quả D60; giải thích cách lưu bằng chứng mà không công bố dữ liệu cá nhân.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** Kích hoạt tăng từ 40% lên 44%, tức +4 điểm phần trăm hay +10% tương đối, không phải +10 điểm phần trăm. Giữ chân D90 tăng ước lượng +0,50 điểm phần trăm, dưới ngưỡng +1 và khoảng còn chứa 0, nên chưa đủ điều kiện dài hạn. Hỗ trợ tăng +0,70 điểm phần trăm, cận trên +1,12 vượt +0,30 nên chưa loại trừ rủi ro quá giới hạn; cận dưới +0,28 không cho phép nói mức tăng thực chắc chắn vượt +0,30. Không mở rộng B trong quần thể workspace mới này, càng không suy rộng cho khách hàng cũ. Hai việc tiếp theo: phân loại yêu cầu hỗ trợ để tạo giả thuyết nguyên nhân; thiết kế và kiểm chứng bản sửa với cỡ mẫu, thời hạn, ngưỡng bảo vệ chốt trước. Không kéo dài thử nghiệm tùy ý cho đến khi có kết quả đẹp.

2. **Bài 2:** Bảng đối chiếu đúng là:

   | Nhóm | Đủ D90 | Chưa đủ D90 | Quan sát đầy đủ trong số đủ D90 | Mất quan sát trong số đủ D90 | Tỷ lệ mất quan sát |
   |---|---:|---:|---:|---:|---:|
   | A | 400 | 200 | 360 | 40 | 40/400 = 10% |
   | B | 400 | 200 | 400 | 0 | 0% |

   Tỷ lệ A trong cohort trưởng thành nằm giữa 90/400 = 22,5% và 130/400 = 32,5% theo hai kịch bản cực trị; đây là khoảng kịch bản dữ liệu thiếu, **không phải khoảng tin cậy**. B là 100/400 = 25%. Việc 90/360 cũng bằng 25% không chứng minh tương đương vì mất quan sát không cân bằng và kết quả của nhóm thiếu chưa biết. Không coi 200 đang chờ là 0, cũng không tự coi 40 thiếu là không hoạt động. Cần điều tra/khôi phục telemetry và thực hiện xử lý dữ liệu thiếu, phân tích độ nhạy phù hợp; đồng thời ghi mốc chờ cohort cuối trưởng thành trước báo cáo D90 toàn bộ mẫu. Kết luận nhân quả còn cần đánh giá sai lệch do mất dữ liệu, không chỉ tính hai tỷ lệ.

3. **Bài 3:** (a) Ưu tiên triển khai bản khắc phục theo thẩm quyền an toàn, không tiếp tục A có lỗ hổng. (b) Ghi dừng đối chứng liên tục tại D30, nhóm ban đầu A chuyển sang B và nhóm ban đầu B tiếp tục B. (c) D90 không còn trả lời B liên tục so với A liên tục trong đủ 90 ngày; phân nhóm ban đầu có thể giúp so hai chính sách tiếp cận “A rồi B” và “B liên tục” nếu các giả định về dữ liệu và việc triển khai còn phù hợp. (d) Lưu mốc, lý do an toàn, người quyết định, cấu hình/phiên bản trước và sau, kế hoạch gốc và giới hạn câu hỏi mới. Không xóa phân nhóm cũ hoặc gắn nhãn kết quả là thử nghiệm hoàn thành đúng kế hoạch ban đầu.

4. **Bài 4:** Một hồ sơ hợp lệ có: mã EXP-SEARCH-021; đối tượng tài khoản mới đủ điều kiện; đơn vị phân nhóm tài khoản; A hiện tại/B gợi ý truy vấn; chỉ số chính còn sử dụng D60 đang chờ; D7 tín hiệu sớm v2 tăng +0,5 điểm phần trăm; số mẫu và khoảng bất định “chưa được cung cấp”; trạng thái chưa mở rộng/chờ D60 và kiểm tra bản sửa; PM chịu trách nhiệm quyết định, người phân tích chịu trách nhiệm truy vấn và thẩm định; điều kiện xem lại là dữ liệu D60 đủ cửa sổ cùng kiểm tra chất lượng và kế hoạch phân tích được xác minh. Nhật ký ghi v1: D7 +2 điểm phần trăm, **không còn hiệu lực do đếm trùng B**; hai ngày sau thêm v2: D7 +0,5 điểm phần trăm, phiên bản sửa truy vấn và người sửa. Giữ v1 để truy vết nhưng đánh dấu rõ và trỏ tới v2, không sửa đè âm thầm. Lưu định nghĩa chỉ số, thời gian, truy vấn có phiên bản, kết quả và giới hạn; tóm tắt dùng số liệu tổng hợp, nguồn chi tiết giữ dưới quyền truy cập phù hợp. Không có dữ liệu D60 thì chưa thể kết luận tác động dài hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thử nghiệm kéo dài hơn vẫn có thể thiếu độ chính xác dù ghi nhận rất nhiều sự kiện?
2. Phân tích theo phân nhóm ban đầu khác gì với chỉ phân tích người đã bấm tính năng?
3. Vì sao nên xem diễn biến theo cả thời gian lịch và số ngày kể từ phân nhóm?
4. Holdout đo cả gói thay đổi có cho biết đóng góp riêng của từng tính năng không? Vì sao?
5. Khoảng tin cậy của chênh lệch chứa 0 có đủ để khẳng định “không gây suy giảm đáng kể” không?
6. Vì sao repository cần phân biệt “quyết định mở rộng” với “đã mở rộng thực tế”?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Nhiều sự kiện không đồng nghĩa có nhiều đơn vị độc lập.** Lặp lại hành vi của cùng workspace không tự tăng cỡ mẫu độc lập tương ứng. Thời hạn phải phù hợp cơ chế, còn độ chính xác phụ thuộc cả số đơn vị, biến thiên, thiết kế và dữ liệu quan sát được.
2. **Phân nhóm ban đầu giữ đối sánh do ngẫu nhiên tạo ra** và đo tác động của việc được cung cấp trải nghiệm, kể cả người không dùng. Chỉ chọn người đã bấm có thể chọn mẫu theo hành vi bị chính biến thể tác động; kết quả đó không tự mang cùng ý nghĩa nhân quả.
3. **Thời gian lịch giúp thấy biến động bên ngoài, tuổi trải nghiệm giúp thấy quá trình làm quen.** Chiến dịch có thể ảnh hưởng nhiều cohort cùng lúc, còn hiệu ứng mới lạ gắn với thời điểm mỗi workspace bắt đầu. Cần kiểm tra thành phần mẫu trước khi gán cơ chế cho hình dạng đường biểu đồ.
4. **Không tự tách được.** Khác biệt của holdout phản ánh gói tính năng cùng tương tác giữa chúng. Muốn quy tác động cho từng tính năng phải có thiết kế thích hợp, không chia đều hay cộng hiệu ứng thử riêng một cách máy móc.
5. **Không đủ.** Khoảng chứa 0 có thể đồng thời chứa suy giảm lớn hoặc cải thiện có ý nghĩa. Kết luận không suy giảm cần biên chấp nhận và thiết kế/phương pháp kiểm định tương ứng; không thể suy từ việc chưa phát hiện khác biệt.
6. **Quyết định chưa phải hành động đã xảy ra.** Lộ trình có thể đổi hoặc triển khai bị hoãn; người đọc cần biết ai đã nhận biến thể, từ lúc nào để hiểu kết quả sau đó và tránh quy sai tác động cho một thay đổi chưa được bật.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nêu đủ quần thể, A/B, kết quả đích và thời hạn; không dùng D7 thay cho D90.
- [ ] Đơn vị phân nhóm, đơn vị phân tích và ảnh hưởng giữa các thành viên được mô tả nhất quán.
- [ ] Lịch tuyển mẫu, theo dõi cohort cuối, độ trễ và khóa dữ liệu có mốc kiểm tra được.
- [ ] Mẫu số được chốt trước; không chỉ tính người còn quay lại hoặc đã dùng tính năng.
- [ ] Phân biệt rõ không có kết quả, chưa trưởng thành và mất quan sát; báo cáo số lượng theo nhóm.
- [ ] Kiểm tra phân bổ, telemetry, định danh và thay đổi trải nghiệm đã được ghi kết quả hoặc cảnh báo còn mở.
- [ ] Kết quả có số mẫu, giá trị A/B, chênh lệch có đơn vị và độ bất định theo phương pháp đã nêu.
- [ ] Quyết định đối chiếu cả lợi ích tối thiểu và chỉ số bảo vệ, không đổi ngưỡng sau khi xem dữ liệu.
- [ ] Nếu dừng sớm hoặc mất đối chứng, hồ sơ ghi nguyên nhân, mốc và giới hạn câu hỏi nhân quả còn trả lời được.
- [ ] Kho lưu cả kết quả âm, chưa rõ và không hợp lệ; phiên bản bị thay thế được đánh dấu, không sửa đè lịch sử.
- [ ] Mỗi hành động và mốc xem lại có người phụ trách; phân biệt trạng thái quyết định với triển khai thực tế.
- [ ] Tóm tắt dùng số liệu tổng hợp, nguồn chi tiết kiểm soát quyền và thời hạn lưu phù hợp.

## Kết luận

Theo dõi dài hạn bắt đầu từ thiết kế thử nghiệm, không bắt đầu khi thấy một kết quả ngắn hạn hấp dẫn. Chọn kết quả phù hợp với chu kỳ giá trị của người dùng, giữ đối chứng và mẫu số đúng, chờ dữ liệu đủ trưởng thành, đồng thời bảo vệ người dùng bằng các giới hạn rủi ro rõ ràng.

Một experiment repository hữu ích lưu cả bằng chứng và giới hạn của bằng chứng, cả kết quả thuận lợi và bất lợi, cả quyết định lẫn việc cần xem lại. Nhờ vậy, mỗi thử nghiệm đóng góp vào hiểu biết tích lũy để nhóm ưu tiên và phát triển sản phẩm tốt hơn, thay vì chỉ tạo thêm một nhãn “thắng” trên báo cáo.

## Tài liệu tham khảo

1. [Microsoft Research — Pitfalls of Long-Term Online Controlled Experiments](https://www.microsoft.com/en-us/research/publication/pitfalls-of-long-term-online-controlled-experiments/). Tra cứu nghiên cứu về sai lệch chọn mẫu, người dùng còn tồn tại trong mẫu và khó khăn khi suy từ chỉ số ngắn hạn sang tác động dài hạn.
2. [Microsoft Research — Patterns of Trustworthy Experimentation: Post-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-post-experiment-stage/). Tra cứu kiểm tra kết quả trước quyết định triển khai và cách lưu giả thuyết, metadata, biến động chỉ số để tích lũy bằng chứng.
3. [Statsig Docs — Holdouts](https://docs.statsig.com/experiments/holdouts-introduction). Tra cứu cơ chế giữ nhóm ngoài một tập tính năng để đo tác động tích lũy; các gợi ý tỷ lệ và thời hạn của công cụ không thay thế tính toán cho sản phẩm cụ thể.
4. [Statsig Docs — Manage an Experiment](https://docs.statsig.com/experiments/manage). Tra cứu lịch sử thay đổi, xuất báo cáo và lưu trữ thử nghiệm để bảo toàn lịch sử/kết quả; đây là ví dụ triển khai repository bằng công cụ, không phải yêu cầu phải dùng Statsig.
