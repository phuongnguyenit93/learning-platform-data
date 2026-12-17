# Mô hình hóa start event, intermediate event và end event

Trong BPMN, sự kiện mô tả điều xảy ra và có ảnh hưởng đến tiến trình xử lý: một yêu cầu đến, một phản hồi được nhận, một thời điểm tới hạn hoặc một đường đi kết thúc. Chọn đúng sự kiện giúp người đọc biết quy trình được khởi tạo khi nào, đang chờ điều gì và kết quả nào đã thực sự đạt được.

Một lỗi thường gặp là dùng mọi hình tròn như các mốc trang trí giữa những ô công việc. Lỗi khác là đặt “Đã duyệt” ở cuối một quy trình mới chỉ phân công người duyệt. Cả hai đều khiến mô hình nói nhiều hơn điều dữ liệu và phạm vi cho phép.

Bài học tập trung vào cách BA lựa chọn và kiểm tra start event, intermediate event và end event. Ví dụ xuyên suốt là quy trình kiểm tra, phân luồng phiếu theo số tiền và chứng từ. Các dữ liệu thực hành là giả lập; những giả định về cách gửi, chờ hoặc nhắc bổ sung được nêu riêng, không phải chính sách thực tế của một tổ chức.

## 1. Phân biệt sự kiện, công việc và quyết định

Ba câu hỏi sau giúp chọn đúng phần tử:

| Câu hỏi | Phần tử thường phù hợp | Ví dụ |
|---|---|---|
| Điều gì xảy ra để bắt đầu, tiếp tục hoặc kết thúc một đường đi? | Event | Nhận được lượt gửi phiếu; nhận được hồ sơ bổ sung |
| Ai hoặc hệ thống phải làm gì? | Task hoặc subprocess | Kiểm tra số tiền; kiểm tra chứng từ; phân công người duyệt |
| Đường đi nào được chọn theo điều kiện? | Gateway | Số tiền hợp lệ? Đủ chứng từ? Số tiền dưới 20 triệu đồng? |

“Đến hạn chờ” là một sự kiện. “Gửi thông báo nhắc bổ sung” là công việc. “Số tiền dưới 20 triệu đồng?” là điều kiện lựa chọn đường đi. Không dùng timer event thay cho tác vụ gửi nhắc, cũng không đặt một gateway rồi mặc nhiên coi nó đã thực hiện thao tác kiểm tra dữ liệu.

Có những cách biểu diễn khác nhau cho cùng một trao đổi tùy mức chi tiết. Chẳng hạn gửi một thông điệp có thể được mô tả bằng send task hoặc một throwing message event phù hợp. Khi chọn, phải giữ rõ ý nghĩa: đang mô tả một công việc gửi hay nhấn mạnh thời điểm thông điệp được phát ra. Không thêm cả hai cho cùng một hành vi gửi nếu việc đó khiến mô hình biểu diễn gửi hai lần.

### Ba nhóm theo vị trí

| Nhóm | Hình thức cơ bản | Ý nghĩa chính | Sequence flow |
|---|---|---|---|
| Start event | Vòng tròn viền mảnh | Khởi tạo một instance của process trong phạm vi đang xét | Không có sequence flow đi vào; có luồng đi ra để tiếp tục |
| Intermediate event | Vòng tròn viền đôi | Một điều xảy ra trong khi instance đang hoạt động | Nếu nằm trên luồng chính, có luồng vào và luồng ra |
| End event | Vòng tròn viền đậm | Kết thúc đường đi đang tới sự kiện đó | Có luồng đi vào; không có sequence flow đi ra |

Intermediate event còn có thể gắn ở biên một hoạt động. Boundary event có quy tắc riêng và không nhận sequence flow đi vào; phần 5 giải thích trường hợp này. Vì vậy không áp dụng máy móc quy tắc “intermediate luôn có một luồng vào” cho mọi vị trí sử dụng.

Biểu tượng bên trong hình tròn cho biết loại trigger hoặc kết quả, chẳng hạn phong bì với message, đồng hồ với timer. Không chỉ dựa vào tên nhãn: đặt tên “Nhận phản hồi” nhưng dùng một throwing event vẫn làm sai ngữ nghĩa chờ nhận.

## 2. Start event: điều gì thực sự khởi tạo quy trình?

Một start event nên trả lời được: “Khi điều này xảy ra, có một trường hợp xử lý mới trong phạm vi mô hình hay không?” Phải xác định phạm vi trước, vì cùng một thông điệp có thể khởi tạo quy trình mới trong mô hình này nhưng chỉ tiếp tục một quy trình đang chờ trong mô hình khác.

### 2.1. None start event

None start event không quy định một loại trigger cụ thể bằng ký hiệu bên trong. Nó phù hợp khi mô hình chưa cần hoặc chưa có căn cứ thể hiện một cơ chế khởi phát cụ thể.

Ví dụ một sơ đồ nghiệp vụ mức đầu có thể bắt đầu bằng “Bắt đầu xử lý lượt gửi phiếu” với none start, sau đó là tác vụ “Ghi nhận phiếu”. BA cần ghi rõ trong mô tả rằng cơ chế tiếp nhận chưa được xác nhận, thay vì tự thêm message start rồi suy ra đã có một tích hợp nhận tin.

None start không có nghĩa là công việc phát sinh vô cớ, cũng không tự chứng minh người dùng đã bấm một nút. Nó chỉ không khai báo trigger cụ thể qua loại sự kiện.

### 2.2. Message start event

Message start event thể hiện một thông điệp từ participant khác khởi tạo process instance. Ví dụ giả lập: người gửi ở một pool bên ngoài gửi một lượt phiếu; process của bên xử lý bắt đầu khi nhận thông điệp đó.

Cần làm rõ ít nhất:

- Ai là participant gửi và ai nhận?
- Thông điệp nào được nhận?
- Một thông điệp tương ứng một lượt xử lý theo quy ước nào?
- Mã nào giúp nhận diện phiếu và phân biệt các lượt gửi?

Một message start không tự giải quyết việc gửi trùng. Nếu hệ thống tiếp nhận có yêu cầu chống tạo hai lượt cho cùng một yêu cầu, đó là yêu cầu cần đặc tả về định danh, kiểm tra trùng và hành vi xử lý. Không kết luận rằng chỉ cần vẽ phong bì là hệ thống sẽ xử lý đúng việc gửi lặp.

Trong collaboration, message flow thể hiện trao đổi giữa các participant ở các pool khác nhau. Không dùng sequence flow nối từ tác vụ của pool người gửi vào start event của pool bên xử lý.

### 2.3. Timer start event

Timer start event khởi tạo công việc theo một thời điểm, khoảng thời gian hoặc lịch phù hợp với cấu hình và phạm vi sử dụng. Ví dụ một quy trình tổng hợp báo cáo theo lịch có thể bắt đầu bằng timer start, nếu lịch đó là yêu cầu đã được xác nhận.

Timer start không phù hợp để mô tả mỗi phiếu mới đến nếu việc tiếp nhận phiếu mới là trigger thực tế. Nó cũng không có nghĩa là một phiếu đã chờ lâu: đó là câu hỏi về một instance đang hoạt động, thường cần xem xét timer trong luồng hoặc gắn với hoạt động đang chờ.

Không tự thêm lịch chạy hằng ngày hay thời hạn xử lý vào mô hình khi đề bài chỉ yêu cầu “đo thời gian chờ”. Đo một khoảng thời gian và tạo hành vi theo hạn là hai yêu cầu khác nhau.

### 2.4. Không dùng nhiều start chỉ để làm hình cân đối

Khi mô hình cần nhiều cách khởi phát, phải giải thích từng trigger và cách nó tạo instance. Không thêm một start ở mỗi lane vì mỗi vai trò có một bước đầu tiên. Lane là cách phân chia hoạt động trong process, không phải mặc định một process riêng cần start riêng.

Đối với bài tập này, một start cho việc nhận một lượt gửi là đủ. Những tình huống event subprocess hoặc cơ chế khởi phát nâng cao cần được phân tích riêng khi thật sự thuộc phạm vi yêu cầu.

## 3. Intermediate event: đang chờ điều gì hoặc phát điều gì?

Intermediate event xảy ra sau khi instance đã bắt đầu và trước khi đường đi hoàn tất. Có hai hướng ngữ nghĩa cần phân biệt:

- **Catching:** chờ hoặc tiếp nhận điều kiện/sự kiện phù hợp trước khi tiếp tục.
- **Throwing:** phát ra sự kiện hoặc thông điệp theo loại sự kiện được chọn rồi tiếp tục luồng theo ngữ nghĩa đó.

Không phải mọi loại event đều có cả hai biến thể ở mọi vị trí. Cần chọn phần tử mà công cụ hỗ trợ đúng theo ngữ nghĩa BPMN, thay vì đổi biểu tượng tùy ý.

### 3.1. Intermediate message catch: tiếp tục một trường hợp đang tồn tại

Ví dụ quy trình đã trả phiếu để bổ sung và quyết định tiếp tục giữ instance chờ. Sau khi gửi yêu cầu bổ sung, luồng đến intermediate catching message event “Nhận lượt bổ sung”. Instance chờ tại đây, rồi đi tiếp khi nhận được thông điệp đúng điều kiện tương quan.

Câu hỏi quan trọng không chỉ là “nhận được tin chưa?” mà còn là “tin này thuộc trường hợp nào?”. Cần có mã phiếu, mã lượt hoặc thông tin tương quan phù hợp để không gắn hồ sơ bổ sung của phiếu A vào instance của phiếu B.

Nếu đã kết thúc instance khi trả bổ sung, không thể đặt intermediate catch ở sau end event để nối lại. Khi đó cần mô hình hóa một lượt gửi mới bắt đầu process theo phạm vi đã chọn, hoặc thiết kế lại phạm vi để instance cũ còn hoạt động.

### 3.2. Intermediate message throw: gửi rồi tiếp tục

Một intermediate throwing message event có thể biểu diễn việc phát một thông điệp rồi tiếp tục xử lý. Hình phong bì của throwing event được thể hiện khác catching event trong ký pháp BPMN; nhãn và chiều message flow cũng cần nhất quán.

Ví dụ giả lập: sau khi phân công, hệ thống phát thông điệp “Đã phân công” tới participant nhận thông báo, rồi tiếp tục một hoạt động khác trong phạm vi. Việc phát thông điệp không đồng nghĩa người nhận đã đọc hoặc xác nhận. Nếu cần chờ phản hồi, phải mô hình hóa riêng điều kiện nhận phản hồi.

Chỉ đưa trao đổi đó vào khi nó là hành vi được xác nhận hoặc là giả định thiết kế ghi rõ. Quy tắc chọn cấp duyệt của bài tập không tự yêu cầu gửi thông báo qua một kênh cụ thể.

### 3.3. Intermediate timer catch: chờ một điều kiện thời gian

Một timer catch nằm trên sequence flow khiến luồng đang tới đó chờ đến khi điều kiện thời gian thỏa mãn, rồi tiếp tục.

Ví dụ độc lập, nếu một kịch bản mô phỏng quy định “đợi 10 phút trước khi thực hiện tác vụ tiếp theo”, timer trên luồng có thể diễn đạt khoảng chờ đó. Đây là khoảng chờ có chủ ý trong hành vi quy trình.

Không dùng timer 10 phút chỉ vì dữ liệu quan sát cho thấy trung bình đã từng chờ 10 phút. Trung bình lịch sử không phải một điều kiện điều khiển. Nếu vẽ như vậy, mô hình có thể bị hiểu là hệ thống phải giữ mọi phiếu đủ 10 phút mới được đi tiếp.

### 3.4. Không thêm event sau mỗi tác vụ

“Kiểm tra số tiền xong”, “Kiểm tra chứng từ xong”, “Phân công xong” có thể là dấu thời gian trong nhật ký hoàn tất tác vụ. Không nhất thiết phải thêm intermediate event giữa mọi cặp tác vụ để có thể đo lường.

Chỉ thêm sự kiện khi nó thể hiện một ý nghĩa cần đọc được trên mô hình: chờ thông điệp, phát một thông điệp, chờ điều kiện thời gian hoặc hành vi khác phù hợp. Việc thu thập dữ liệu có thể được đặc tả bằng ánh xạ sự kiện nhật ký với các hoạt động và điểm nghiệp vụ.

## 4. End event: đường đi đã đạt kết quả gì trong phạm vi?

Một end event phải được đặt tên theo kết quả thực sự của đoạn quy trình. Nếu mô hình kết thúc ở bước phân công, tên đúng có thể là “Đã phân công trưởng bộ phận” hoặc “Đã phân công giám đốc”. Tên “Đã duyệt” sẽ vượt quá những gì đã mô hình hóa.

### 4.1. None end event

None end không khai báo thêm một kết quả đặc biệt như phát message hoặc terminate. Khi một token tới end này, đường đi đó kết thúc. Nếu instance vẫn còn công việc hoặc token đang hoạt động ở những nhánh khác, không được kết luận toàn bộ process đã kết thúc chỉ vì một nhánh đã tới none end.

Trong một quy trình tuần tự chỉ có một đường đang hoạt động, kết thúc đường đó thường đồng thời kết thúc phần xử lý của instance. Tuy nhiên, khi đã có song song, cần kiểm tra toàn bộ các nhánh và phạm vi.

Các kết quả phù hợp trong ví dụ phân luồng gồm:

- Lượt đã phân công đến trưởng bộ phận.
- Lượt đã phân công đến giám đốc.
- Lượt đã trả để bổ sung, nếu phạm vi kết thúc ngay khi trả.
- Lượt dừng vì số tiền không hợp lệ, theo giả định xử lý được ghi riêng.

Các nhãn khác nhau giúp người đọc và người kiểm thử phân biệt kết quả. Không bắt buộc gom mọi đường về một end chung mang tên “Kết thúc” nếu việc gom làm mất thông tin có ích.

### 4.2. Message end event

Message end event phát một thông điệp khi kết thúc đường đi. Nó có thể phù hợp khi kết quả cuối của bên xử lý là gửi một thông điệp cụ thể cho participant khác.

Ví dụ giả lập: một phương án mô hình dùng message end “Gửi thông báo trả bổ sung” thay cho tác vụ gửi rồi none end. Phương án này cần thể hiện participant nhận và nội dung trao đổi đủ rõ. Không thêm một send task gửi cùng thông báo ngay trước message end, trừ khi thật sự có hai thông điệp khác nhau cần gửi.

Việc tới message end không có nghĩa participant nhận đã xử lý xong thông báo. Nếu phạm vi cần xác nhận đã nhận hoặc đã hoàn thành, phải có tương tác tương ứng, không suy ra từ hành vi gửi.

### 4.3. Terminate end event

Terminate end chấm dứt các hoạt động còn lại trong phạm vi process hoặc subprocess chứa nó theo ngữ nghĩa của phần tử. Nó không tương đương một none end vẽ đậm hơn cho dễ thấy và không tự hủy mọi process liên quan ở pool khác.

Ví dụ khi có nhánh song song, đưa một nhánh tới none end không tự dừng nhánh đang chờ phản hồi. Dùng terminate có thể làm các nhánh còn lại trong cùng phạm vi bị chấm dứt. Vì tác động khác nhau, chỉ dùng terminate khi yêu cầu thật sự cần kết thúc cả phạm vi đó.

Bài tập phân luồng không cung cấp yêu cầu hủy mọi hoạt động song song. Do đó không có cơ sở tự chọn terminate cho nhánh thiếu chứng từ hoặc số tiền không hợp lệ.

### 4.4. Error không đồng nghĩa dữ liệu nghiệp vụ chưa đạt

BPMN có các sự kiện phục vụ mô hình hóa error, nhưng không phải mọi điều kiện không đạt đều phải được biểu diễn bằng error event. Trong bài tập, số tiền bằng 0 hoặc thiếu chứng từ là các nhánh nghiệp vụ đã dự kiến. Có thể mô hình hóa chúng bằng tác vụ kiểm tra, gateway và kết quả tương ứng.

Chỉ chọn cơ chế error khi có ý nghĩa lỗi và cách bắt lỗi phù hợp với phạm vi thiết kế. Không biến việc “trả bổ sung” thành một lỗi kỹ thuật chỉ vì đó không phải đường đi thành công.

## 5. Boundary event: điều xảy ra khi một hoạt động đang chạy

Boundary event được gắn lên biên task hoặc subprocess. Nó quan sát điều có thể xảy ra trong khi hoạt động đó còn hoạt động. Hai biến thể quan trọng là:

| Biến thể | Cách nhận biết cơ bản | Khi sự kiện được bắt |
|---|---|---|
| Interrupting boundary event | Đường viền liền | Hoạt động gắn sự kiện bị ngắt; luồng xử lý theo nhánh boundary |
| Non-interrupting boundary event | Đường viền nét đứt | Tạo nhánh xử lý bổ sung trong khi hoạt động gốc vẫn tiếp tục |

Ví dụ riêng để học ký pháp: giả định một mô phỏng cho phép chờ hồ sơ bổ sung và sau 30 phút gửi một lời nhắc, nhưng vẫn tiếp tục chờ. Có thể biểu diễn bằng receive task “Nhận lượt bổ sung”, gắn non-interrupting timer boundary 30 phút và nối nhánh timer tới công việc “Gửi nhắc”. Hoạt động nhận vẫn còn chờ sau khi nhánh nhắc kết thúc.

Mốc 30 phút và hành vi nhắc chỉ là giả định minh họa, không phải SLA hoặc chính sách của tình huống gốc. Timer một lần cũng không mặc nhiên có nghĩa cứ mỗi 30 phút nhắc lại; nếu cần lặp phải có yêu cầu và cấu hình tương ứng.

Nếu dùng interrupting timer ở cùng vị trí, tới hạn sẽ ngắt hoạt động nhận. Khi đó phiếu có thể không còn được chờ theo cách cũ. Đó là hành vi khác và phải có quy tắc xử lý sau ngắt được xác nhận.

Cần phân biệt:

- Timer nằm trên luồng chính: luồng đến timer rồi chờ theo điều kiện thời gian.
- Timer gắn trên biên receive task: thời gian có thể tác động trong lúc tác vụ đang chờ nhận.
- Timer dùng làm start: khởi tạo một instance theo lịch hoặc thời điểm.

Không gắn boundary event lên một intermediate event để “thêm hạn chờ” cho sự kiện đó. Nếu cần quan sát thời gian trong một hoạt động nhận, có thể xem xét receive task hoặc subprocess phù hợp; việc chọn cần thống nhất với mục đích mô hình.

## 6. Ví dụ đầy đủ: sự kiện trong quy trình kiểm tra và phân luồng

### 6.1. Quy tắc đã có và phần chưa có

Dữ liệu nghiệp vụ giả lập được cung cấp:

1. Kiểm tra số tiền trước. Số tiền phải là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, thời hạn, cơ chế nhắc, người kiểm tra, kênh thông báo hoặc cách xử lý cụ thể cho số tiền không hợp lệ. Chưa có quy tắc quyết định duyệt cuối cùng.

Để minh họa sự kiện, chọn các giả định sau cho **phương án A**:

- Người gửi là participant bên ngoài gửi thông điệp chứa một lượt phiếu cho bên xử lý.
- Mỗi lượt gửi được mô hình hóa thành một instance phân luồng. Một mã phiếu có thể có nhiều lượt, nên mã lượt phải được phân biệt khi cần đo.
- Khi thiếu chứng từ, bên xử lý gửi yêu cầu bổ sung rồi kết thúc lượt hiện tại. Lần gửi lại là một lượt mới có liên kết với cùng phiếu.
- Khi số tiền không hợp lệ, bên xử lý ghi nhận lỗi để người gửi sửa và kết thúc lượt, không chọn cấp. Cách xử lý này là giả định cần xác nhận.

### 6.2. Danh sách phần tử và đường đi

Bảng sau là bản mô tả logic để đưa vào công cụ BPMN; bảng không tự thay thế cho sơ đồ BPMN đã được kiểm tra.

| Mã | Loại phần tử | Nhãn | Chuyển tiếp |
|---|---|---|---|
| S1 | Message start | Nhận lượt gửi phiếu | T1 |
| T1 | Task | Kiểm tra số tiền | G1 |
| G1 | Exclusive gateway | Số tiền là số nguyên dương? | Có: T2; không: T3 |
| T3 | Task, theo giả định | Ghi nhận số tiền không hợp lệ | E1 |
| E1 | None end | Lượt dừng: số tiền không hợp lệ | Không có luồng ra |
| T2 | Task | Kiểm tra chứng từ | G2 |
| G2 | Exclusive gateway | Đủ chứng từ? | Có: G3; không: T4 |
| T4 | Send task, theo giả định về kênh trao đổi | Gửi yêu cầu bổ sung | E2 |
| E2 | None end | Lượt đã trả để bổ sung | Không có luồng ra |
| G3 | Exclusive gateway | Số tiền dưới 20.000.000 đồng? | Có: T5; không: T6 |
| T5 | Task | Phân công trưởng bộ phận | E3 |
| E3 | None end | Đã phân công trưởng bộ phận | Không có luồng ra |
| T6 | Task | Phân công giám đốc | E4 |
| E4 | None end | Đã phân công giám đốc | Không có luồng ra |

S1 bắt đầu process của bên xử lý. Message flow từ pool người gửi đến S1 thể hiện trao đổi liên participant; sequence flow từ S1 tới T1 nằm trong process của bên xử lý.

G3 chỉ được đi tới khi tiền hợp lệ và chứng từ đầy đủ. Nhánh “không dưới 20.000.000” tại G3 vì vậy tương ứng với từ 20.000.000 đồng trong miền dữ liệu đã hợp lệ. Không để số tiền 0, âm hoặc không nguyên rơi vào nhánh này.

Không có intermediate event bắt buộc trong phương án A: các công việc trong phạm vi không có một điểm chờ nhận tiếp theo đã được xác nhận. Một mô hình không cần cố có đủ cả ba nhóm event để được xem là đầy đủ.

### 6.3. Kiểm tra bằng các trường hợp biên

| Dữ liệu phiếu | Đường đi mong đợi trong phương án A | Điều không được suy diễn |
|---|---|---|
| 19.000.000 đồng, đủ chứng từ | S1 → T1 → G1 → T2 → G2 → G3 → T5 → E3 | Đã phân công không đồng nghĩa đã được duyệt |
| 20.000.000 đồng, đủ chứng từ | S1 → T1 → G1 → T2 → G2 → G3 → T6 → E4 | Không đưa mốc 20 triệu vào nhánh trưởng bộ phận |
| 25.000.000 đồng, thiếu chứng từ | S1 → T1 → G1 → T2 → G2 → T4 → E2 | Không chọn sẵn giám đốc trước khi trả bổ sung |
| 0 đồng | S1 → T1 → G1 → T3 → E1 | Không kiểm tra chứng từ hay chọn cấp như thể tiền đã hợp lệ |
| 19.000.000,5 đồng | Nhánh số tiền không hợp lệ | Số dương chưa đủ; số tiền còn phải là số nguyên |

Tên E1 chỉ mô tả kết quả của lượt theo giả định. Nó không có nghĩa phiếu đã bị từ chối vĩnh viễn, tài khoản bị khóa hay người gửi mất quyền nộp lại.

## 7. Phương án B: giữ instance để chờ bổ sung

Giả sử cuộc khảo sát xác nhận một yêu cầu khác: khi trả bổ sung, quy trình vẫn giữ instance đang chờ và nhận bản gửi lại trong chính instance đó. Đây là thay đổi phạm vi so với phương án A, không phải chi tiết có thể tự thêm vào cuối hình.

Đoạn nhánh thiếu chứng từ có thể được mô tả như sau:

```text
Kiểm tra chứng từ
  → Đủ chứng từ? = Không
  → Gửi yêu cầu bổ sung
  → Intermediate message catch: Nhận lượt bổ sung
  → Kiểm tra số tiền
  → tiếp tục kiểm tra và phân luồng theo quy tắc
```

Đây là mô tả tuyến logic bằng văn bản. Khi vẽ BPMN, cần dùng đúng phần tử và message flow nếu thể hiện participant gửi bổ sung.

Trong phương án này:

- Không đặt end ngay trước điểm chờ bổ sung, vì instance cần tiếp tục hoạt động.
- Thông điệp bổ sung phải được tương quan với đúng instance đang chờ.
- Bản gửi lại được kiểm tra số tiền trước rồi mới kiểm tra chứng từ, tránh bỏ qua dữ liệu đã được sửa.
- Nếu bản gửi lại vẫn thiếu chứng từ, có thể tiếp tục nhánh bổ sung theo quy tắc đã được xác nhận.
- Không tự thêm thời hạn hoặc giới hạn số lần bổ sung khi chưa có quy định.

Nếu cần nhắc trong lúc chờ, mô hình có thể dùng receive task thay cho intermediate message catch và gắn boundary event phù hợp như phần 5. Không thêm đồng thời cả receive task và message catch để bắt cùng một thông điệp, vì có thể khiến mô hình yêu cầu nhận hai lần.

A và B đều có thể diễn đạt yêu cầu trong những phạm vi khác nhau. BA phải chọn dựa trên cách quản lý trường hợp, dữ liệu và trách nhiệm đã xác nhận, đồng thời ghi rõ đơn vị đo. Không trộn A ở phần đầu và B ở phần cuối bằng cách vẽ luồng đi ra từ một end.

## 8. Liên kết sự kiện mô hình với dữ liệu đo

Một event trên BPMN và một bản ghi sự kiện trong nhật ký là hai đối tượng có liên quan nhưng không mặc định tương đương một-một. Nhật ký có thể ghi lúc bắt đầu và hoàn tất tác vụ, nhận thông điệp hoặc cập nhật trạng thái, kể cả khi trên hình không đặt một event riêng tại mọi mốc.

Để đo chờ và sai cấp, cần một ánh xạ rõ ràng:

| Mốc nghiệp vụ | Dữ liệu cần ghi nhận | Lưu ý về mô hình |
|---|---|---|
| Nhận lượt gửi | Mã phiếu, mã lượt, thời điểm nhận | Có thể tương ứng message start theo phương án A |
| Xác nhận tiền hợp lệ | Kết quả, giá trị tiền, thời điểm kiểm tra | Có thể ghi ở hoàn tất tác vụ T1; không cần timer |
| Xác nhận đủ hoặc thiếu chứng từ | Kết quả và thời điểm, nguồn kiểm tra | Phân biệt trạng thái trước và sau bổ sung |
| Phân công cấp duyệt | Cấp/người thực tế, lần phân công, thời điểm | Cần dữ liệu thực tế, không lấy nhãn To-Be làm bằng chứng |
| Người được phân công bắt đầu xử lý | Định danh lần phân công và thời điểm bắt đầu | Nằm sau phạm vi phân luồng ở phương án A; cần liên kết dữ liệu ngoài phạm vi |
| Chốt kỳ quan sát | Thời điểm chốt và các trường hợp còn chờ | Là mốc báo cáo, không phải thời điểm bắt đầu xử lý |

### 8.1. Thời gian chờ sau phân công

Với một lần phân công đã bắt đầu xử lý:

> Thời gian chờ = thời điểm bắt đầu xử lý của người được phân công − thời điểm phân công.

Định nghĩa này không bao gồm thời gian người gửi chuẩn bị bổ sung trước khi được phân công. Nếu cần đo toàn bộ thời gian xuyên suốt, phải định nghĩa một chỉ số khác và lựa chọn mã liên kết phù hợp qua các lượt.

Nếu chưa bắt đầu tại lúc chốt dữ liệu, báo tuổi chờ đang mở từ lúc phân công đến lúc chốt. Không đặt bằng 0 và không đưa tuổi chờ mở vào nhóm thời gian chờ đã hoàn tất như thể người đó đã bắt đầu.

Vẽ một timer ở bước phân công để “đo chờ” sẽ làm thêm hành vi thời gian vào quy trình. Muốn đo, trước tiên cần dấu thời gian và định nghĩa; timer chỉ cần khi có yêu cầu thực sự như nhắc hoặc hết hạn.

### 8.2. Tỷ lệ sai cấp

Một định nghĩa dùng trong bài thực hành là:

> Tỷ lệ sai cấp của lần phân công đầu tiên = số lượt hợp lệ, đủ chứng từ được phân công lần đầu sai cấp / tổng số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

Phiếu thiếu chứng từ được trả trước khi chọn cấp không thuộc mẫu số này. Phiếu chưa biết cấp thực tế cũng không được tự coi là phân đúng. Nếu sau đó sửa cấp, vẫn giữ sự kiện phân công đầu tiên sai để đo theo định nghĩa đã chọn.

Nếu mục tiêu là đo thời gian tới khi đúng cấp bắt đầu, cần thêm dấu thời gian của lần phân công đúng và lúc đúng cấp bắt đầu. Không dùng thời điểm người sai cấp bắt đầu để thay thế.

## 9. Bài thực hành

### Đề bài

Sử dụng quy tắc tại phần 6 và giả định phạm vi phương án A. Xem dữ liệu quan sát giả lập dưới đây. Các lượt khác nhau; số tiền có đơn vị đồng. Tất cả thời điểm trong cùng ngày, cùng múi giờ. Nhật ký được giả định đầy đủ đối với lần phân công đầu tiên của các lượt được liệt kê. Dấu “—” không phải số 0.

| Lượt | Số tiền | Chứng từ | Diễn biến quan sát | Phân công đầu tiên | Bắt đầu tại người nhận lần đầu |
|---|---:|---|---|---|---|
| EV01 | 19.000.000 | Đủ | Đến trưởng bộ phận | 09:00 | 09:10 |
| EV02 | 20.000.000 | Đủ | Đến giám đốc | 09:05 | 09:20 |
| EV03 | 0 | Chưa kiểm tra | Dừng do tiền không hợp lệ | — | — |
| EV04 | 25.000.000 | Thiếu | Trả bổ sung trước chọn cấp | — | — |
| EV05 | 25.000.000 | Đủ | Thực tế đến trưởng bộ phận; được chuyển đúng cấp sau đó nhưng thiếu mốc bắt đầu ở cấp đúng | 09:15 | 09:40 |
| EV06 | 18.000.000 | Đủ | Đến trưởng bộ phận; còn chưa bắt đầu tại lúc chốt 10:00 | 09:30 | — |

Thực hiện các yêu cầu:

1. Chọn loại start event theo giả định phương án A. Nêu thông điệp và participant liên quan.
2. Đặt tên các end event theo đúng phạm vi. Vì sao không đặt tất cả tên là “Đã duyệt”?
3. Với EV04, phương án A có cần intermediate message catch chờ bổ sung không? Nếu đổi sang phương án B, cần thay đoạn kết thúc thế nào?
4. Một thành viên muốn thêm timer 30 phút vì “cần đo thời gian chờ”. Có đủ căn cứ không? Cần hỏi thêm điều gì nếu họ muốn nhắc sau 30 phút mà vẫn chờ?
5. Tính tỷ lệ sai cấp lần đầu, thời gian chờ của các lượt đã bắt đầu và tuổi chờ mở của EV06.
6. Nếu mô hình hóa As-Is từ dữ liệu quan sát, phải xử lý EV05 thế nào? Có tính được thời gian chờ tới khi đúng cấp bắt đầu không?
7. Tìm lỗi trong đề xuất: “Gửi yêu cầu bổ sung → end → intermediate catch nhận bổ sung → chọn cấp”.

### Gợi ý tự đối chiếu

**Start event.** Message start phù hợp với giả định người gửi là participant khác gửi một lượt phiếu cho bên xử lý. Message flow biểu diễn trao đổi giữa hai pool; sequence flow tiếp tục trong process bên xử lý. Nếu giả định tiếp nhận chưa được xác nhận trong dự án thật, cần làm rõ hoặc dùng bản thảo chưa gắn cơ chế cụ thể.

**End event.** E3/E4 biểu diễn đã phân công theo kết quả tương ứng, không phải đã duyệt. E2 chỉ kết thúc lượt đã trả bổ sung trong phương án A. E1 kết thúc lượt lỗi tiền theo giả định đã ghi. Không có căn cứ dùng terminate để hủy các hoạt động khác.

**Chờ bổ sung.** Phương án A không chờ trong cùng instance; EV04 kết thúc lượt ở E2 và lượt gửi sau được liên kết như một lượt mới. Phương án B bỏ end ở đoạn đó, đưa tới message catch hoặc receive task phù hợp, rồi quay lại kiểm tra số tiền khi nhận bản gửi lại. Cần quy tắc tương quan thông điệp.

**Timer.** Yêu cầu đo chờ không đủ để thêm timer điều khiển. Nếu muốn nhắc sau 30 phút mà vẫn giữ chờ, phải xác nhận mốc bắt đầu tính, đối tượng được nhắc, điều kiện hủy nhắc khi đã nhận bổ sung, có lặp hay không và hoạt động đang chờ. Non-interrupting boundary timer trên hoạt động nhận có thể phù hợp với hành vi đã xác nhận; mốc 30 phút chưa phải quy tắc gốc.

**Tỷ lệ sai cấp.** EV01, EV02, EV05 và EV06 hợp lệ, đủ chứng từ và có phân công đầu tiên. Chỉ EV05 sai cấp, nên tỷ lệ là 1/4 = 25%. EV03 và EV04 không thuộc mẫu số này. Không cộng các sự kiện chuyển lại của EV05 thành các lượt gửi mới khi chưa có quy ước như vậy.

**Thời gian chờ.** EV01 là 10 phút; EV02 là 15 phút; EV05 là 25 phút ở người nhận lần đầu. Trung bình ba lần đã bắt đầu là (10 + 15 + 25)/3 = 50/3, xấp xỉ 16,67 phút. EV06 còn chờ tại 10:00 và có tuổi chờ mở 30 phút. Không đưa EV06 vào trung bình đã hoàn tất với giá trị 0 hoặc 30.

**Giới hạn dữ liệu.** EV05 phải được giữ là đường đi thực tế sai cấp trong As-Is nếu thuộc phạm vi khảo sát. Mô hình tuân theo quy tắc là một góc nhìn khác, không xóa sự kiện sai. Vì thiếu thời điểm bắt đầu ở cấp đúng, chưa tính được thời gian chờ tới khi đúng cấp bắt đầu.

**Đường đi qua end.** End không có sequence flow đi ra. Đề xuất vừa kết thúc vừa tiếp tục cùng đường đi là sai. Nó còn bỏ qua yêu cầu kiểm tra lại tiền và chứng từ của bản gửi lại nếu chỉ đi thẳng tới chọn cấp.

## 10. Kiểm tra sự kiện trước khi walkthrough

Trước khi dùng mô hình để xác nhận yêu cầu hoặc chuẩn bị nghiệm thu, BA có thể kiểm tra theo chuỗi câu hỏi sau:

1. Mỗi start có trigger và đơn vị instance rõ ràng chưa?
2. Message start và intermediate message catch đã phân biệt khởi tạo mới với tiếp tục trường hợp đang chờ chưa?
3. Thông điệp có bên gửi, bên nhận và thông tin tương quan phù hợp chưa?
4. Mỗi điểm chờ có điều kiện tiếp tục rõ ràng chưa, hay đang là một nhãn chung chung?
5. Timer có căn cứ hành vi theo thời gian, hay chỉ được thêm vì muốn đo lường?
6. Boundary event có gắn đúng hoạt động và thể hiện đúng ngắt/không ngắt không?
7. End có tên đúng kết quả trong phạm vi, không có luồng đi ra và không tuyên bố công việc chưa xảy ra không?
8. Nếu có nhánh song song, đã kiểm tra sự khác nhau giữa kết thúc một đường đi và terminate cả phạm vi chưa?
9. Nhánh tiền sai và thiếu chứng từ có ngăn đi tới chọn cấp theo đúng thứ tự không?
10. Các dấu thời gian và đơn vị đo có truy được tới dữ liệu thực tế thay vì suy ra từ nhãn trên mô hình không?

Sự kiện được mô hình hóa tốt giúp người đọc phân biệt điều đã xảy ra, điều đang được chờ và điều thật sự kết thúc. Khi ranh giới này rõ, BA có cơ sở trao đổi chính xác hơn về trách nhiệm, yêu cầu hệ thống, dữ liệu đo và các trường hợp nghiệm thu.