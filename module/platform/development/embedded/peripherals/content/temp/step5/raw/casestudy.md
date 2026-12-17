Nút nhấn nối vào GPIO đầu vào của vi điều khiển tạo trạng thái cao thấp ngẫu nhiên khi không ai chạm, trong khi firmware coi mọi cạnh lên là một lần bật đèn.
Mạch dùng nút nhấn nối xuống đất với điện trở kéo lên nội, nhưng bản firmware mới coi mức cao là đã nhấn khiến đèn cảnh báo sáng liên tục khi không thao tác.
Một chân GPIO điều khiển LED tác động mức thấp, nhưng bản ghi trạng thái lại coi mức cao của chân là LED đang bật khiến dashboard phản ánh sai tình trạng thiết bị.
MCU và ngoại vi chia sẻ một đường tín hiệu open-drain, nhưng firmware đổi chân MCU sang push-pull khiến hai bên đôi lúc cùng kéo đường truyền về mức đối nghịch.
Mô-đun cảm biến xuất tín hiệu số 5 V trong khi chân GPIO MCU thuộc miền 3,3 V; sau vài tuần sử dụng số lần đọc sai tăng và một số bo không còn nhận đầu vào.
Một chân GPIO công suất nhỏ được dùng cấp trực tiếp cho nhiều LED song song, khiến điện áp đầu ra sụt và vi điều khiển tự khởi động lại khi tất cả LED bật.
Chân GPIO điều khiển rơ-le tạo xung ngắn trong lúc boot do phần mềm chuyển sang đầu ra trước khi thiết lập mức chốt an toàn, làm tải bật thoáng qua.
Hai bộ điều khiển được nối trực tiếp cùng đường trạng thái và đều ở chế độ push-pull; dòng tiêu thụ tăng bất thường khi hai đầu xuất mức logic khác nhau.
Chân đang phát PWM cho quạt bị chế độ chẩn đoán cấu hình lại thành GPIO thông thường, khiến quạt dừng dù bộ đếm timer PWM vẫn chạy.
Thiết bị ngủ sâu rồi thức dậy, nhưng chân điều khiển nguồn cảm biến bị đổi trạng thái trong giai đoạn chuyển chế độ làm mất dữ liệu đo đầu tiên.
Mạch điều khiển motor yêu cầu chân enable giữ mức an toàn trong reset, nhưng GPIO ở trạng thái trở kháng cao trước khi khởi tạo khiến motor đôi lúc tự nhúc nhích.
Một chân đo điện áp analog bị bật nhầm điện trở kéo lên nội, làm kết quả ADC thay đổi khi firmware kích hoạt các chức năng GPIO ở cùng cổng.
Bàn phím cơ nối GPIO gây một lần nhấn tạo nhiều cạnh trong vài mili giây; bộ đếm thao tác trên màn hình tăng bốn lần sau một lần bấm.
Công tắc hành trình nối qua cáp dài gần biến tần xuất hiện các xung nhiễu ngắn, khiến ngắt an toàn kích hoạt dù cơ cấu cơ khí chưa chạm công tắc.
Chân dữ liệu của bus hai chiều bị đặt thành đầu ra đúng lúc cảm biến bắt đầu phát, khiến một số byte đọc về sai và công suất tiêu thụ tăng theo nhịp truyền.
Ma trận phím 4×4 báo xuất hiện một phím không được nhấn khi người dùng giữ đồng thời ba phím nằm trên hai hàng và hai cột.
Bộ mã hóa quay hai kênh A/B thỉnh thoảng báo một bước quay ngược khi trục đang xoay chậm theo một chiều duy nhất, làm giao diện tăng giảm khó kiểm soát.
Cảm biến hành trình cơ khí phát xung rộng 40 micro giây khi băng chuyền chạy nhanh, nhưng vòng lặp thăm dò GPIO chỉ đọc trạng thái sau mỗi 5 mili giây.
Đầu ra cảm biến mới tạo xung tác động mức thấp trong khi EXTI được cấu hình cạnh lên, khiến firmware không nhận được sự kiện đi qua nào.
Hai cảm biến dùng chân thuộc cùng nhóm ngắt ngoài, nhưng trình xử lý ngắt chỉ đọc cờ của cảm biến thứ nhất nên sự kiện cảm biến còn lại bị bỏ sót.
Đường ngắt mức thấp từ cảm biến giữ trạng thái tác động cho tới khi MCU đọc thanh ghi cảnh báo, khiến CPU liên tục vào lại ISR trước khi có thể xử lý việc khác.
ISR của cảm biến đợi truyền xong bản tin UART 200 byte mới kết thúc, làm nhiều xung đo tốc độ encoder đến trong khoảng đó bị mất.
Ngắt timer điều khiển motor được đặt ưu tiên thấp hơn tác vụ xuất log dày đặc, khiến độ lệch thời điểm điều khiển tăng rõ khi bật debug.
Hai ngắt ADC và encoder đến sát nhau, nhưng log chỉ có timestamp theo mili giây nên không thể biết sự kiện lấy mẫu nào diễn ra trước.
Biến đếm xung tăng trong ISR và bị đọc rồi đặt lại ở vòng lặp chính; tổng số xung từng giây đôi lúc nhỏ hơn số đo của máy đếm ngoài.
Một biến cờ do ISR cập nhật được vòng lặp chính thăm dò liên tục, nhưng bản build tối ưu cao khiến trạng thái cờ hiếm khi được quan sát thay đổi.
Bộ đếm thời gian rộng 32 bit được đọc qua hai thanh ghi 16 bit trong lúc phần cứng vẫn tăng, tạo ra những bước nhảy thời gian vô lý ở điểm tràn thấp.
Ngắt đánh thức MCU chỉ nhạy với một cạnh, nhưng cảm biến đã giữ tín hiệu tác động trước khi thiết bị vào ngủ sâu nên không tạo cạnh mới để đánh thức.
Ngắt ngoài từ nút bấm được cấu hình cả hai cạnh và bộ lọc sự kiện không phân biệt dội tiếp điểm, khiến một lần nhấn có nhiều lệnh điều khiển đối nghịch.
Luồng phát xung từ cảm biến lưu lượng ở tốc độ cao làm CPU dành hầu hết thời gian cho ISR từng xung, khiến các công việc ngoại vi khác không kịp hạn xử lý.
Timer 16 bit được đặt đếm ở 1 MHz để đo thời gian phản hồi cảm biến, nhưng giá trị 80 ms bị báo thành khoảng 14 ms sau khi bộ đếm tràn.
Firmware giảm tần số clock hệ thống từ 48 MHz xuống 24 MHz trong chế độ tiết kiệm điện mà không cập nhật prescaler timer, khiến nhịp lấy mẫu 10 ms thành 20 ms.
Timer định kỳ tạo ngắt mỗi 1 ms nhưng ISR mất hơn 1 ms trong một số tình huống, làm nhiều lần cập nhật cảm biến bị dồn và dữ liệu không đều.
Hai bo mạch cùng chạy timer danh nghĩa 1 kHz nhưng một dùng dao động nội và một dùng thạch anh, sau một giờ dữ liệu timestamp của chúng lệch nhau đáng kể.
Ứng dụng trừ hai giá trị timer tự do để đo thời gian thao tác, nhưng phép tính sai ở lần đo cắt qua thời điểm tràn của bộ đếm.
Chân input-capture nhận xung điều khiển rộng 1–2 ms, nhưng cấu hình cạnh khiến phần mềm đo khoảng cách giữa hai xung liên tiếp thay vì độ rộng từng xung.
Ở tốc độ trục cao, xung encoder chỉ tồn tại vài micro giây và bộ lọc đầu vào timer chặn một phần xung, dẫn tới vận tốc đo được giảm khi trục quay nhanh hơn.
Tần số cảm biến lưu lượng xuống rất thấp làm khoảng cách giữa hai xung dài hơn chu kỳ tràn của timer, khiến chương trình tính tần số cao giả tạo.
Timer đếm encoder hai kênh A/B dùng chế độ quadrature, nhưng sau lần thay dây hai kênh vị trí lại giảm khi trục quay theo chiều tăng.
Timer đo chu kỳ xung từ cảm biến nhưng lưu chỉ mẫu capture mới nhất; khi có hai cạnh sát nhau trước khi xử lý ngắt, độ dài xung được báo thay đổi mạnh.
Một bộ điều khiển muốn phát xung kích van sau đúng 500 micro giây bằng one-pulse timer, nhưng lệnh kích thứ hai đến khi xung đầu chưa hoàn thành và không tạo sự kiện mới.
Thiết bị dùng timer để giữ nhịp đọc cảm biến qua các đợt ngủ sâu, nhưng clock của timer bị dừng trong lúc ngủ khiến log thời gian có những khoảng dài không được tính.
Firmware dùng cùng timer cho chống dội nút 20 ms và phát PWM; khi thay tần số PWM, khoảng chống dội thay đổi khiến nút nhấn hoạt động thất thường.
Đèn LED được điều khiển PWM ở tần số 100 Hz, camera quan sát dải sáng tối dù mắt thường nhìn thấy ánh sáng có vẻ ổn định.
Bộ điều khiển quạt muốn phát PWM 20 kHz với độ phân giải 12 bit nhưng clock timer không đủ cao để cùng đáp ứng hai yêu cầu, làm các mức duty bị làm tròn.
Servo nhận xung 1–2 ms lặp lại mỗi 20 ms nhưng firmware đổi cả chu kỳ lặp khi thay đổi góc, khiến servo rung ở một số giá trị mục tiêu.
Hệ thống tăng duty cycle LED tuyến tính từ 10% lên 90%, nhưng người dùng nhận thấy bước thay đổi độ sáng rất không đều dù giá trị timer tăng bằng nhau.
Driver motor sử dụng hai kênh PWM bổ sung và mạch công suất bị quá dòng khi chuyển trạng thái tại duty lớn, do hai đường điều khiển đồng thời dẫn trong thời gian ngắn.
ADC lấy mẫu dòng động cơ đúng lúc cạnh PWM chuyển trạng thái, khiến kết quả có nhiều đỉnh nhiễu trùng nhịp dù dòng trung bình trên máy đo ngoài ổn định.
Hai kênh PWM điều khiển hai quạt dùng chung một timer; yêu cầu đặt tần số khác nhau cho mỗi quạt làm thay tần số cả hai khi cấu hình một kênh.
Firmware cập nhật chu kỳ và duty của PWM trong lúc timer đang đếm, đôi khi tạo một chu kỳ xung dài bất thường khiến van điện từ đóng mở sai.
Hai timer độc lập phát PWM cho hai dãy LED không cùng pha, làm dòng nguồn dao động lớn mỗi khi các cạnh xung vô tình trùng nhau.
Điều khiển motor dùng PWM center-aligned trong một bản firmware và edge-aligned ở bản khác, nhưng phép tính tần số và các mốc lấy mẫu vẫn giữ công thức cũ.
Một timer đa kênh phát PWM và ngắt update, nhưng cờ sự kiện từ chu kỳ trước chưa được xóa khi bật lại timer, khiến ISR chạy ngay lúc khởi động.
Bộ đếm tốc độ quạt dùng số cạnh encoder trong cửa sổ 100 ms, nhưng ở tốc độ rất thấp có nhiều cửa sổ không thấy cạnh và đồ thị RPM nhảy giữa 0 và giá trị cao.
Phép đo duty của tín hiệu đầu vào dùng capture ở hai cạnh, nhưng xung ngắn gần mức tối thiểu bị ghi thiếu một cạnh khi CPU đang phục vụ ngắt khác.
Đèn báo có PWM tần số đúng nhưng duty luôn 100% sau khi firmware đặt giá trị compare lớn hơn period của timer, làm mất khả năng điều chỉnh độ sáng.
Một bộ điều khiển servo dùng hai kênh PWM có yêu cầu cập nhật vị trí đồng thời, nhưng tác vụ thay compare từng kênh tại hai thời điểm khác nhau làm hai trục lệch nhau trong một chu kỳ.
Thiết bị cần timestamp một sự kiện ngoài trong vài micro giây nhưng firmware lấy thời điểm khi ISR bắt đầu chạy thay vì thời điểm capture phần cứng, gây độ trễ đo biến thiên.
Hệ thống phát xung PWM điều khiển bơm trong khi tần số clock chuyển đổi theo chế độ năng lượng; lưu lượng bơm thay đổi dù duty hiển thị giữ nguyên.
Cảm biến ánh sáng xuất điện áp 0–3,3 V vào ADC 12 bit, nhưng bản tin truyền giá trị ADC thô còn chương trình hiển thị lại diễn giải số nguyên này là điện áp volt.
Mạch đo pin dùng cầu chia áp trước chân ADC để đưa nguồn cao về miền an toàn, nhưng phần mềm báo đúng điện áp tại nút chia thay vì điện áp pin thực.
Đầu ra cảm biến analog tiệm cận điện áp tham chiếu làm nhiều lần chuyển đổi ADC trả về mã cực đại, báo cáo chưa thể phân biệt tín hiệu tăng tiếp và ADC bão hòa.
Cảm biến áp suất có trở kháng đầu ra cao được đọc ngay sau kênh điện áp pin cao, khiến mẫu ADC đầu của áp suất bị ảnh hưởng mạnh bởi kênh trước.
ADC quét luân phiên nhiều cảm biến qua bộ đa hợp nhưng đặt thời gian lấy mẫu quá ngắn, nên dữ liệu kênh hiện tại thay đổi theo điện áp kênh vừa đọc.
Firmware đổi thứ tự sáu kênh trong chuỗi quét ADC, còn bảng giải mã DMA giữ cấu trúc cũ làm dữ liệu áp suất và nhiệt độ bị tráo trong báo cáo.
Điện áp tham chiếu ADC dao động theo mỗi lần bộ phát vô tuyến truyền gói, khiến chỉ số pin tăng giảm đồng bộ hoạt động truyền dù điện áp thực gần như không đổi.
Cảm biến nhiệt NTC có quan hệ điện trở và nhiệt độ phi tuyến, nhưng firmware dùng một hệ số chuyển đổi tuyến tính khiến sai số ở hai đầu dải nhiệt tăng mạnh.
Bo đo dòng qua điện trở shunt cho kết quả dương khi dòng tải bằng không, khiến tổng điện lượng nạp và xả bị lệch trong suốt thời gian vận hành.
Hai bo mạch cùng loại đọc cùng điện áp chuẩn nhưng mã ADC chênh nhau đáng kể, trong khi cơ sở dữ liệu không lưu hệ số hiệu chuẩn theo từng bo.
Phần mềm lấy trung bình 64 mẫu ADC để giảm nhiễu, nhưng xung lực cần phát hiện chỉ kéo dài 2 ms nên giá trị đỉnh giảm mạnh và cảnh báo va chạm đến muộn.
ADC chạy chuyển đổi liên tục nhanh hơn CPU đọc dữ liệu, cờ overrun được ghi nhưng hệ thống vẫn gửi các mẫu thiếu liên tiếp như thể từng lần đo đều hợp lệ.
Thiết bị cần lấy mẫu 12 kênh ADC ở 1 kHz mỗi kênh, nhưng tổng thời gian lấy mẫu và chuyển đổi của cấu hình hiện tại vượt ngân sách thời gian một chu kỳ.
Bộ đa hợp analog bên ngoài vừa chuyển sang cảm biến áp suất khác đã được MCU kích ADC đọc ngay, khiến vài kết quả đầu vẫn mang điện áp cảm biến cũ.
Dây analog đi song song dây nguồn 50 Hz trên cáp dài làm dữ liệu ADC có nhiễu tuần hoàn, nhưng tần suất đọc mẫu không đều nên phổ đo thay đổi giữa các lần thử.
Bộ đo tín hiệu dao động cao tần lấy mẫu ADC ở tốc độ quá thấp và hiển thị thành dao động có tần số khác nhiều so với tín hiệu trên máy hiện sóng.
Ứng dụng đọc thanh ghi ADC trước khi hoàn tất chuyển đổi sau lần đổi kênh, khiến số liệu của cảm biến mới thỉnh thoảng là mẫu trước đó.
Thiết bị đo tín hiệu cảm biến tỉ lệ với điện áp cấp nhưng firmware đổi tham chiếu ADC sang nguồn cố định mà không đổi phép quy đổi sang đơn vị vật lý.
Cảm biến âm thanh có offset DC tại ngõ ra, nhưng phần mềm tính biên độ từ giá trị ADC tuyệt đối và báo âm thanh lớn cả khi không có tiếng động.
ADC được timer kích lấy mẫu ổn định 2 kHz nhưng firmware dùng thời điểm gói UART được gửi làm timestamp của mẫu, gây sai lệch thời gian khi đường truyền bận.
Một bộ điều khiển phát điện áp đặt bằng DAC, nhưng chân tương ứng đang ở chế độ GPIO số và ngõ ra chỉ hiện hai mức thay vì biến thiên liên tục.
DAC tạo sóng sin ở 10 ksample/s từ bảng tra nhưng vòng lặp chính cập nhật từng giá trị không đều, làm méo dạng sóng mỗi khi CPU phục vụ ngắt dài.
DAC 12 bit được nối trực tiếp với tải trở kháng thấp, khiến điện áp thực tại chân ra thấp hơn giá trị danh nghĩa dù thanh ghi dữ liệu đúng.
Hai kênh DAC cần phát hai dạng sóng cùng pha nhưng được kích cập nhật bởi hai lệnh phần mềm tuần tự, làm các đỉnh sóng lệch nhau theo tải CPU.
Ngõ ra DAC điều khiển van trong khoảng 0,5–2,5 V nhưng ở gần giới hạn dải điện áp không đạt mức đặt mong muốn, khiến van không về vị trí cuối hành trình.
DAC phát bảng sóng qua DMA vòng, nhưng phần mềm cập nhật vùng nhớ tạo sóng mới không kịp khiến đầu ra lặp lại các khối mẫu cũ sau mỗi lần quay vòng.
Mạch đo dùng DAC tạo điện áp chuẩn rồi đưa hồi tiếp về ADC, nhưng độ lệch của vòng đo tăng theo nhiệt độ dù không đổi mã đặt và hệ số chuyển đổi.
Máy hiện sóng quan sát các bậc răng cưa rõ ở đầu ra DAC khi tạo sóng thấp tần, trong khi bộ khuếch đại nối sau cần tín hiệu analog mượt hơn.
Bộ phát âm tần đổi chiều dài bảng mẫu DAC giữa hai chu kỳ mà con trỏ DMA vẫn giữ kích thước cũ, khiến một đoạn tín hiệu bị phát lặp sai pha.
Một bộ điều khiển dùng DAC để phát điện áp thử cho cảm biến và đọc kết quả phản hồi, nhưng khoảng chờ ổn định sau khi đổi điện áp quá ngắn nên dữ liệu ở nấc đầu bị lệch.
ADC lấy mẫu bốn kênh qua DMA vào mảng vòng, nhưng tác vụ phân tích đọc mảng đúng lúc DMA đang ghi nên một khung đo chứa cả dữ liệu mới và cũ.
DMA nhận dữ liệu cảm biến theo khối 256 mẫu và báo ngắt nửa đệm, nhưng ứng dụng chỉ xử lý ngắt đầy bộ đệm nên kết quả đến muộn nửa chu kỳ.
MCU có data cache; DMA ghi dữ liệu ADC mới vào RAM nhưng CPU vẫn đọc giá trị cũ từ cache, tạo chuỗi gói cảm biến lặp lại dù ngõ vào biến đổi.
Một giao dịch DMA dùng vùng nhớ cục bộ của hàm khởi tạo, sau khi hàm thoát bộ nhớ bị dùng lại khiến dữ liệu truyền ngoại vi đổi ngẫu nhiên giữa gói.
DMA được cấu hình truyền đơn vị 32 bit vào một mảng byte 8 bit, làm các trường nhớ kế cận bị ghi đè khi ngoại vi gửi đủ số phần tử.
Hai kênh DMA đồng thời phục vụ ADC tốc độ cao và SPI ghi bộ nhớ, nhưng khi lưu lượng SPI tăng thì bộ đệm ADC tràn dù tốc độ lấy mẫu không đổi.
DMA UART ở chế độ vòng được dùng nhận dòng dữ liệu liên tục, nhưng chương trình không xử lý vị trí con trỏ quấn vòng nên mất byte sau khi bộ đệm đầy lần đầu.
Thông điệp UART độ dài thay đổi được nhận bằng DMA vòng, nhưng ứng dụng chỉ xét dữ liệu khi đầy đệm nên khung ngắn phải đợi một khung khác đến mới được xử lý.
Bộ đệm DMA hai nửa A và B được CPU xử lý tuần tự, nhưng công việc xử lý một nửa lâu hơn thời gian DMA ghi nửa tiếp theo và dữ liệu chưa dùng bị ghi đè.
Giao dịch SPI DMA bị hủy giữa chừng, nhưng lần giao dịch kế tiếp bắt đầu khi kênh cũ vẫn còn cờ sự kiện và một phần dữ liệu cuối gói trước bị ghép vào gói mới.
DMA phát dữ liệu UART báo xong khi byte cuối chỉ mới vào thanh ghi truyền, nhưng ứng dụng tắt bộ phát RS-485 ngay làm đoạn cuối byte trên dây bị cắt.
DMA được yêu cầu đọc một buffer ở vùng bộ nhớ chỉ CPU truy cập được; CPU kiểm tra dữ liệu thấy đúng nhưng bộ điều khiển DMA luôn báo lỗi truyền.
Cảm biến gia tốc SPI trả ba trục 16 bit qua DMA, nhưng lớp giải mã đảo thứ tự byte khiến giá trị x, y, z xuất hiện các bước nhảy mạnh khi dấu bit thay đổi.
DMA ghi dữ liệu ADC liên tục trong lúc cấu hình kênh được thay ở giữa vòng chuyển, khiến thứ tự và độ dài khung mẫu không trùng với cấu hình đã ghi trong metadata.
Ứng dụng dùng cùng một buffer cho DMA phát UART và CPU bổ sung checksum gói tiếp theo, khiến checksum bị sửa trước khi phần cứng phát tới vị trí đó.
Cảm biến nhiệt độ I2C có địa chỉ 7 bit, nhưng phần mềm chuyển giá trị địa chỉ đã dịch bit vào hàm điều khiển nhận địa chỉ 7 bit làm mọi lần đọc bị NACK.
Hai cảm biến ánh sáng dùng cùng một địa chỉ I2C mặc định và được nối cùng bus, khiến kết quả chỉ sai khi cả hai đồng thời hoạt động dù từng cảm biến đọc độc lập bình thường.
Bus I2C qua dây cáp dài hơn 1 m và có nhiều thiết bị nhưng chỉ dùng điện trở kéo lên yếu, khiến cạnh lên kéo dài và lỗi đọc tăng khi nâng tốc độ clock.
Một cảm biến I2C gặp lỗi rồi giữ đường SDA ở mức thấp, khiến toàn bộ bus luôn báo bận ngay cả sau khi MCU khởi tạo lại ngoại vi I2C.
MCU ghi địa chỉ thanh ghi cảm biến qua I2C rồi phát STOP trước khi đọc, trong khi giao dịch của cảm biến đòi chuỗi ghi-đọc nối tiếp không ngắt.
Cảm biến đo độ ẩm giữ SCL thấp để kéo dài chu kỳ xử lý, nhưng master có timeout cố định ngắn khiến lỗi đọc chỉ xuất hiện ở những lần chuyển đổi lâu.
Trên bus I2C 400 kHz có một ngoại vi chỉ hỗ trợ tốc độ chậm hơn, nên lỗi chỉ xuất hiện khi ngoại vi đó cùng được khởi tạo trong hệ thống đầy đủ.
Mô-đun I2C dùng logic 1,8 V được nối trực tiếp với đường 3,3 V của MCU; dữ liệu không ổn định và một số thiết bị hỏng sau nhiều lần khởi động.
Cảm biến I2C trả dữ liệu 16 bit theo thứ tự byte cao trước nhưng firmware ghép ngược byte, khiến nhiệt độ nhảy bất thường khi giá trị đi qua các ngưỡng.
Ngắt báo dữ liệu sẵn sàng từ cảm biến I2C xuất hiện trước khi MCU đọc đủ thanh ghi trạng thái, làm dữ liệu nhiệt và ẩm trong cùng bản ghi thuộc hai chu kỳ đo.
Hai tác vụ đều truy cập bộ điều khiển I2C mà không điều phối quyền sử dụng, khiến lệnh cấu hình của một cảm biến bị xen vào phiên đọc của cảm biến khác.
Bộ chuyển kênh I2C được dùng truy cập bốn cảm biến có cùng địa chỉ, nhưng bản ghi đo không lưu kênh đang chọn khiến các vị trí bị tráo sau mỗi lần chuyển kênh.
Một cảm biến I2C bị NACK trong khi chưa hoàn tất chuyển đổi, nhưng ứng dụng vẫn đóng gói dữ liệu ở lần đọc trước với timestamp mới và coi đó là phép đo mới.
Cảm biến áp suất I2C cần thời gian ổn định sau khi thay chế độ đo, nhưng firmware đọc thanh ghi dữ liệu ngay nên vài lần đo đầu luôn chênh mức so với các lần sau.
Trong hệ thống I2C có nhiều thiết bị, một bộ phận ngoại vi bị mất nguồn nhưng vẫn kéo đường dữ liệu xuống thấp qua đường tín hiệu, khiến cả bus không hoạt động.
Cảm biến áp suất SPI yêu cầu chip-select giữ mức thấp trong cả pha lệnh và pha nhận dữ liệu, nhưng driver nhả chân sau byte lệnh khiến mẫu đọc về luôn bằng không.
Trên cùng bus SPI có màn hình dùng mode 0 và cảm biến dùng mode 3, nhưng firmware không đổi CPOL và CPHA khi chuyển thiết bị nên dữ liệu của cảm biến bị lệch bit.
Hai ngoại vi SPI dùng chung chân MISO nhưng một chip không thả đường ra khi không được chọn, khiến thiết bị kia trả về dữ liệu sai khi lắp đủ hai ngoại vi.
ADC ngoài nhận lệnh đọc qua SPI và chỉ phát dữ liệu sau một byte dummy, nhưng trình giải mã coi byte phản hồi trong giai đoạn lệnh là phần đầu giá trị đo.
Cảm biến SPI gửi kết quả 24 bit trong khi driver xử lý các khung 16 bit, khiến ranh giới các phép đo liên tiếp bị xô lệch khi bus truyền liên tục.
Bus SPI chạy 20 MHz trên PCB mới với đường clock dài hơn phiên bản cũ, dữ liệu bị sai tăng theo nhiệt độ và cấu hình tải dù firmware không đổi.
Bản firmware dùng DMA phát SPI nhưng nhả chip-select ngay khi bộ điều khiển DMA kết thúc đọc bộ nhớ, khiến một phần byte cuối chưa được clock ra đủ.
Cảm biến gia tốc SPI có FIFO 128 mẫu lấy dữ liệu ở 1 kHz nhưng MCU chỉ đọc mỗi 200 ms, tạo các khoảng mất mẫu trong chuỗi đo rung.
Cảm biến từ trường gửi khung SPI kèm CRC nhưng ứng dụng chỉ lưu payload, làm các giá trị lỗi đường truyền được xem là hướng từ trường hợp lệ.
Hai ngoại vi SPI có yêu cầu thời gian giữ chip-select sau cạnh clock cuối khác nhau; driver chung dùng cùng một khoảng khiến thiết bị thứ hai lỗi ở cuối khung.
MCU làm SPI slave cần có dữ liệu phản hồi sẵn khi master cấp clock, nhưng firmware chỉ tạo payload sau khi nhận lệnh làm byte đầu phản hồi không đúng.
Cảm biến SPI dùng đường interrupt để báo đủ dữ liệu nhưng firmware chỉ đọc FIFO khi có lịch định kỳ, khiến số liệu xuất theo đợt và một số bản ghi bị trễ.
Mô-đun UART phát ở 115200 baud trong khi bộ thu dùng 57600 baud, dẫn đến các ký tự sai ngẫu nhiên và bộ đếm lỗi framing tăng liên tục.
Khung cảm biến UART dùng byte đầu và byte cuối để định ranh giới, nhưng giá trị byte kết thúc đôi khi có trong payload nhị phân làm bộ tách khung dừng quá sớm.
Đối tác UART dùng 8 bit dữ liệu với parity chẵn còn MCU đặt 8N1, khiến một số byte trông hợp lệ nhưng phần mềm nhận ghi lỗi parity trên các khung dài.
GPS gửi thông điệp UART dài 180 byte trong khi vùng nhận chỉ có 64 byte; khi CPU bận điều khiển PWM phần cuối bản tin thường bị mất.
Thiết bị nhận nhiều khung UART liên tiếp nhưng chỉ dùng khoảng nghỉ 1 ms để xác định biên khung, làm dữ liệu hai lần đo bị ghép lại khi lưu lượng tăng.
UART dùng truyền nhận với tín hiệu điều khiển luồng phần cứng, nhưng đường điều khiển không được nối; khi bên nhận quá tải nó bỏ byte dù bên gửi vẫn tiếp tục phát.
Thiết bị gửi gói UART có checksum nhưng bộ nhận chỉ đối chiếu byte đầu và cuối, nên một khung bị nhiễu nội dung vẫn được ứng dụng chấp nhận và lưu.
Một MCU ghi log liên tục qua UART tốc độ thấp ngay trong đường xử lý cảm biến khẩn cấp, làm thời điểm đọc cảm biến khác hẳn khi tắt chế độ debug.
Thiết bị RS-485 bán song công giữ chân điều khiển chiều phát quá lâu sau khi gửi yêu cầu Modbus, khiến byte phản hồi đầu tiên của slave bị chặn.
Trên đường RS-485 dài có hai node cùng phát vì không có cơ chế phân lượt, khiến bản tin bị hỏng đúng những lúc hai cảm biến gửi cảnh báo đồng thời.
Bus RS-485 đi qua khu vực motor công suất lớn và có tỷ lệ lỗi CRC tăng khi motor tăng tốc, dù hai node vẫn tạo khung Modbus đúng định dạng.
Một mạng RS-485 được lắp thêm bộ chuyển đổi USB ở đầu xa nhưng chưa xác định rõ cách kết thúc đường truyền, khiến lỗi chỉ tăng khi dùng toàn bộ chiều dài cáp.
Thiết bị RS-485 chỉ hoạt động ổn định khi một cảm biến được nối trực tiếp, nhưng khi ghép thêm bốn cảm biến các lần phản hồi bị trễ và địa chỉ node bị trùng.
MCU CAN chấp nhận tất cả khung từ nhiều ECU dù ứng dụng chỉ cần vài ID, khiến CPU bị quá tải khi lưu lượng bus tăng tới hàng nghìn khung mỗi giây.
Hai node CAN đặt cùng bitrate danh nghĩa nhưng khác điểm lấy mẫu và bộ chia clock, làm node mới thỉnh thoảng chuyển sang error passive khi có nhiều khung truyền.
Mạng CAN được lắp điện trở kết thúc ở giữa cáp thay vì hai đầu vật lý, khiến lỗi truyền tăng mạnh sau khi dây bus được kéo dài.
Bộ điều khiển CAN chuyển sang bus-off sau nhiều lỗi liên tiếp, nhưng ứng dụng vẫn đưa lệnh điều khiển vào hàng đợi và báo đã gửi dù không khung nào ra bus.
Hai ECU CAN phát gần đồng thời với ID khác nhau, nhưng firmware coi một lần thua arbitration của ID ưu tiên thấp là lỗi không thể phục hồi và bỏ hẳn khung.
Đặc tả tín hiệu tốc độ trên CAN dùng hệ số scale và offset, nhưng phần mềm giải mã trực tiếp hai byte thành số nguyên khiến tốc độ hiển thị cao gấp nhiều lần.
Sensor dữ liệu CAN được cập nhật mỗi 10 ms, nhưng ứng dụng xuất báo cáo mỗi 1 s bằng khung cuối mà không giữ timestamp nguồn, khiến sự cố ngắn không được quan sát.
Cảm biến IMU gắn trên robot có trục tọa độ chip khác hệ trục cơ khí, nên sau khi lắp lại bo lệch 90 độ các thành phần gia tốc x và y bị đảo.
Cảm biến IMU có FIFO ở 100 Hz nhưng chương trình đọc theo lịch 30 ms không đều, rồi gắn cùng timestamp cho mọi mẫu trong một lần đọc.
Hệ thống đọc nhiệt độ qua I2C và độ ẩm qua UART cách nhau 500 ms, nhưng hai kết quả được lưu cùng timestamp và được dùng như một cặp đo đồng thời.
Cảm biến chất lượng không khí cần thời gian ổn định sau khi cấp nguồn, nhưng vài mẫu đầu ngay sau khởi động đã được đưa vào thuật toán cảnh báo và gây nhiều cảnh báo giả.
Cảm biến rung cần ghi nhận va đập dài 20 ms trong khi ứng dụng chỉ đọc một mẫu mỗi giây, dẫn đến các cú va chạm mạnh không xuất hiện trong dữ liệu.
Hai cảm biến nhiệt cùng loại đặt cạnh nhau chênh 2 °C trong toàn dải đo, nhưng hệ thống không lưu hiệu chuẩn và vị trí lắp nên không xác định được nguồn sai lệch.
Cảm biến áp suất trả về cả giá trị đo và cờ chất lượng, nhưng bộ ghi log chỉ giữ số liệu đo nên mẫu chưa hợp lệ trong giai đoạn khởi tạo bị dùng để điều khiển bơm.
Thiết bị đọc pin qua ADC và gia tốc qua SPI, nhưng mỗi mẫu chỉ được gắn thời điểm lúc gửi gói UART nên không biết chính xác điện áp pin tại lúc phát hiện va chạm.
