Sổ lệnh cổ phiếu X đã được tái dựng từ các thông điệp tăng giảm khối lượng, nhưng dữ liệu có khoảng trống số thứ tự từ 1.205 đến 1.207 ngay trước một giao dịch lớn; báo cáo độ sâu vẫn dùng trạng thái sổ lệnh sau khoảng trống như thể đã đầy đủ.
Hai thông điệp sửa giá chào mua và hủy khối lượng cùng mang mốc 09:30:00.125 nhưng có số thứ tự sự kiện khác nhau; nhóm phân tích đang sắp chỉ theo thời gian đến máy chủ và ghi nhận lượng dư mua ở mức giá tốt nhất sai.
Một giao dịch lúc 10:05:12.340 đến hệ thống trước thông điệp hủy lệnh có thời điểm sàn 10:05:12.330; phép nối giao dịch với sổ lệnh ghi nhận thanh khoản đã bị hủy thành lượng còn khả dụng để khớp.
Sổ lệnh đầu phiên được khởi tạo bằng snapshot 09:00:00, rồi áp dụng lại những cập nhật đã nằm trong snapshot vì cơ chế phát lại; độ sâu năm mức giá đầu tiên tăng gấp đôi trước khi có giao dịch mới.
Một lần kết nối lại nguồn dữ liệu trả về snapshot có số thứ tự 5.600, trong khi bộ xử lý còn giữ cập nhật 5.597 đến 5.603 trong hàng đợi; đường biến động spread có bước nhảy không do cung cầu thực tế.
Nguồn giao dịch ghi thời gian sàn với độ chính xác micro giây, nhưng nguồn báo giá chỉ lưu đến mili giây; hai giao dịch ở cùng mili giây được gán chung một báo giá dù giữa chúng đã có cập nhật sổ lệnh.
Đồng hồ cổng nhận giao dịch nhanh hơn đồng hồ nguồn báo giá 35 mili giây, khiến nhiều lệnh mua xuất hiện khớp dưới giá chào bán gần nhất; nhóm phân tích chưa hiệu chỉnh chênh lệch đồng hồ trước khi kết luận có cải thiện giá.
Một nhà cung cấp báo giá ghi timestamp lúc phát thông điệp còn nhà cung cấp giao dịch ghi lúc khớp tại sở; dashboard đo độ trễ mặc định hai đồng hồ là đồng nhất và xuất hiện effective spread âm bất thường.
Một phiên có đợt mất gói dữ liệu từ 11:02 đến 11:03, rồi nhận gói gửi bù theo thứ tự đảo; nhóm phân tích vẫn lấy trạng thái sổ lệnh theo thời điểm nhận để tính báo giá khả dụng trước giao dịch.
Một cổ phiếu có nhiều thông điệp điều chỉnh cùng thời điểm hiển thị 14:15:20, nhưng trình tự khớp chỉ xác định được nhờ sequence number; hệ thống ghép giao dịch vào báo giá của sự kiện diễn ra sau.
Dữ liệu thị trường của hai địa điểm giao dịch sử dụng các múi giờ khai báo khác nhau, làm báo giá của địa điểm B xuất hiện trước giờ mở cửa; báo cáo thanh khoản hợp nhất đang lấy nhầm phiên khi ghép giao dịch.
Hệ thống ghi cùng một thông điệp giao dịch hai lần sau khi thiết bị dự phòng chuyển hoạt động, trong khi dữ liệu báo giá chỉ ghi một lần; khối lượng khớp và tác động giá trên mỗi sự kiện bị đếm trùng.
Một giao dịch được sửa hoặc hủy bởi thông điệp đính chính sau vài giây, nhưng thống kê execution quality vẫn giữ cả giá và khối lượng gốc lẫn giá đã sửa.
Sổ lệnh đã tái dựng có mức mua tốt nhất 100,10 và mức bán tốt nhất 100,05 trong 200 mili giây vì chậm một luồng cập nhật; nhóm đo spread âm cần phân biệt trạng thái crossed book không hợp lệ với tình huống khớp thực tế.
Một cổ phiếu tạm ngừng giao dịch trong 15 phút nhưng hệ thống tiếp tục dùng giá mua bán ngay trước lúc ngừng làm báo giá khả dụng; báo cáo spread theo thời gian bị kéo về một mức không thể giao dịch.
Nguồn dữ liệu có giai đoạn đấu giá mở cửa và khớp lệnh liên tục, nhưng nhóm phân tích gộp giá chỉ thị trong đấu giá với best bid và ask liên tục khi tính chênh lệch mua bán toàn phiên.
Khi thị trường chuyển từ phiên liên tục sang đấu giá đóng cửa, số cập nhật sổ lệnh tăng nhanh nhưng quy tắc công bố báo giá thay đổi; biểu đồ spread tính chung hai cơ chế khiến kết luận về thanh khoản cuối ngày khó giải thích.
Báo giá mua 99,95 và bán 100,05 có hiệu lực từ 09:31:00.000 đến 09:31:08.000, rồi đổi thành 99,99 và 100,01 chỉ trong 100 mili giây; nhóm dùng trung bình đơn giản các bản cập nhật để báo spread điển hình trong khoảng này.
Một mã cổ phiếu giữ spread 80 điểm cơ bản trong 20 phút, rồi liên tục sửa báo giá có spread 10 điểm cơ bản trong 10 giây; báo cáo trung bình theo số cập nhật kết luận thanh khoản tốt dù phần lớn thời gian giao dịch có chênh lệch rộng.
Trong 10 phút có 900 lần cập nhật spread quanh 1 bước giá rồi một báo giá rộng được giữ 5 phút mà không cập nhật; hai chỉ tiêu trung bình theo thời gian và theo sự kiện chênh lệch rõ nhưng dashboard chỉ hiển thị một giá trị.
Nhóm so sánh spread bình quân hai mã có giá 5.000 đồng và 500.000 đồng nhưng dùng chênh lệch tuyệt đối bằng đồng; hiệu quả thanh khoản tương đối bị đánh giá sai khi không đối chiếu spread theo điểm cơ bản.
Sau khi mức bước giá tối thiểu thay đổi giữa phiên, số chênh lệch tính theo bước giá giảm nhưng chênh lệch phần trăm gần như giữ nguyên; báo cáo không lưu mốc hiệu lực của chế độ bước giá.
Một giao dịch mua giả lập khớp ở 100,04 khi báo giá trước giao dịch là bid 99,95 và ask 100,05; thống kê effective spread đang lấy giá khớp trừ ask thay vì đo khoảng cách đến midpoint đúng thời điểm.
Một giao dịch bán khớp ở 49,97 khi báo giá trước khớp là bid 49,95 và ask 50,05; bảng đo chất lượng thực hiện dùng công thức cho lệnh mua và ghi dấu spread sai chiều cho lệnh bán.
Một giao dịch khớp lúc 10:00:00.100 và báo giá mới xuất hiện lúc 10:00:00.101, nhưng báo giá mới đến hệ thống trước giao dịch; phép as-of join đang sử dụng giá tương lai và đánh giá chi phí thực hiện thấp giả tạo.
Hai giao dịch mua cùng mức giá khớp nhưng giao dịch thứ nhất gặp spread trước khớp 2 điểm cơ bản còn giao dịch thứ hai gặp spread 25 điểm cơ bản; báo cáo đang xếp chất lượng khớp chỉ theo giá tuyệt đối.
Bảng giao dịch có cờ phía chủ động mua bán, nhưng nhóm lại suy đoán chiều từ giá khớp so với tick trước; các giao dịch ở midpoint bị phân loại khác nhau giữa hai cách và làm sai tác động giá có dấu.
Một giao dịch được báo ngoài sổ lệnh công khai theo cơ chế giao dịch thỏa thuận, nhưng hệ thống ghép vào báo giá liên tục như một lệnh chủ động quét sổ; phân phối effective spread có các ngoại lệ lớn.
Giao dịch có giá khớp ở trong spread của sổ lệnh hiển thị, còn báo cáo phân loại tất cả giao dịch mua là khớp tại ask; chỉ số cải thiện giá từ điểm đặt lệnh không được tính đúng.
Các lệnh khớp một phần của cùng yêu cầu mua 2.000 cổ phiếu được ghi thành năm dòng giao dịch; báo cáo chi phí thực hiện tính trung bình đơn giản theo dòng mà không trọng số khối lượng.
Một lệnh mua thị trường giả lập 1.200 cổ phiếu khi phía ask có 300 cổ phiếu ở 20,00, 400 ở 20,02 và 700 ở 20,05; nhóm báo cáo dùng giá ask tốt nhất 20,00 cho toàn bộ lệnh và bỏ qua chi phí quét nhiều mức giá.
Hai lệnh mua cùng khối lượng 500 cổ phiếu được gửi đến hai thời điểm mà tổng độ sâu năm mức giá chào bán khác nhau; bảng ước lượng chi phí khớp đang dùng chỉ một mức ask tốt nhất để xếp hạng thanh khoản.
Một cổ phiếu có 10.000 cổ phiếu đứng ở giá mua tốt nhất nhưng tổng khối lượng chào bán tại năm mức đầu chỉ là 600; nhóm phân tích dùng tổng độ sâu hai chiều để ước lượng khả năng thực hiện lệnh mua 5.000 cổ phiếu.
Bảng độ sâu phía bán có nhiều mức giá trống giữa ask thứ nhất và ask thứ hai, nhưng báo cáo độ sâu theo năm bậc chỉ cộng số lượng mà không xét khoảng cách giá; chi phí quét sổ dự kiến bị đánh giá thấp.
Một cổ phiếu có top-of-book ổn định trong cả giờ nhưng các mức sâu hơn liên tục bị rút lệnh; chỉ số spread không đổi trong khi chi phí mua khối lượng lớn và rủi ro thiếu thanh khoản tăng.
Sổ lệnh ghi khối lượng chào mua 30.000 cổ phiếu ở ba mức tốt nhất, rồi 80% bị hủy trước khi giao dịch lớn đi qua; nhóm phân tích dùng độ sâu snapshot cũ làm khả năng khớp thực tế.
Sau một lệnh bán chủ động lớn, độ sâu phía mua giảm 70% rồi phục hồi trong 45 giây; báo cáo chỉ lưu độ sâu ngay sau khớp và không đo tốc độ bổ sung thanh khoản.
Một mã có độ sâu hiển thị liên tục cao nhưng giao dịch chỉ khớp một phần nhỏ trước khi báo giá bị rút; đội phân tích cần phân biệt displayed depth và liquidity thực sự có thể thực hiện.
Lệnh giới hạn được đặt ở mức bid tốt nhất lúc 09:45 nhưng không khớp dù có nhiều giao dịch cùng giá; báo cáo fill rate chưa phản ánh vị trí trong hàng đợi và quyền ưu tiên thời gian.
Một lệnh giới hạn sửa giá nhiều lần rồi khớp muộn, trong khi bộ phân tích giữ thời điểm vào hàng đợi ban đầu; chất lượng thực hiện lệnh chờ đang được đánh giá tốt hơn so với khả năng thực tế.
Trong một đợt biến động mạnh, lượng đặt mới tăng cùng lúc lượng hủy tăng; bảng tổng số thông điệp xem số lần cập nhật lớn là dấu hiệu thanh khoản tốt mà không phân biệt thanh khoản được giữ lâu.
Hai mã có cùng spread 0,02 đồng, nhưng mã A có độ sâu bên ask gấp mười lần bên bid còn mã B cân bằng; chỉ số order-book imbalance và diễn biến midpoint sau giao dịch chưa được đối chiếu.
Một hệ thống dùng microprice để theo dõi áp lực mất cân bằng tại best bid và ask, nhưng số lượng của hai phía bị tráo vì nhãn bid/ask khác nhau giữa hai nguồn; tín hiệu ngắn hạn đảo chiều so với sổ lệnh thực.
Độ sâu phía mua tăng đột ngột do một lệnh rất lớn chỉ tồn tại 30 mili giây, trong khi chỉ số time-weighted depth tính lệnh này như tồn tại trọn một giây; kết luận về hỗ trợ giá bị phóng đại.
Một mã có độ sâu trung bình cao nhờ vài thời điểm đột biến, nhưng trung vị độ sâu thấp và nhiều khoảng trống; báo cáo tóm tắt chỉ dùng trung bình để đánh giá năng lực hấp thụ giao dịch.
Dữ liệu giả lập cho thấy midpoint trước khớp 100,00 và midpoint sau một phút là 100,08 sau giao dịch mua 5.000 cổ phiếu; báo cáo tác động giá đang so giá khớp với ask sau giao dịch thay vì so midpoint theo mốc xác định.
Một giao dịch mua được khớp 100,05 khi midpoint trước giao dịch 100,00 và sau 30 giây 100,04; báo cáo realized spread lẫn với effective spread vì dùng cùng một midpoint trước khớp cho cả hai.
Với cùng giao dịch mua, midpoint tăng ngay sau khớp rồi quay lại gần mức ban đầu sau năm phút; nhóm nghiên cứu muốn phân biệt thành phần tác động giá tạm thời và kéo dài nhưng chỉ lấy một mốc sau khớp.
Báo cáo tác động giá đo tại 5 giây cho mã giao dịch sôi động và tại 20 lần cập nhật cho mã giao dịch thưa, rồi so hai con số như cùng một chân trời thời gian.
Trong 30 giây sau một giao dịch, hệ thống nhận 500 bản cập nhật báo giá của mã A nhưng chỉ có hai cập nhật của mã B; phép đo theo số sự kiện và theo thời gian cho thứ hạng tác động giá khác nhau.
Hai giao dịch lớn diễn ra cách nhau 100 mili giây, cửa sổ đo tác động giá sau khớp bị chồng lấn; báo cáo cộng tác động 30 giây của từng giao dịch như hai phần độc lập.
Một lệnh mua chủ động khớp trước khi công bố tin tức quan trọng vài giây, giá tăng mạnh ngay sau đó; phân tích ghi toàn bộ thay đổi midpoint một phút sau là tác động của riêng lệnh mua.
Dữ liệu phía chủ động của một số giao dịch bị thiếu, khiến nhóm lấy giá thay đổi so với giao dịch trước để suy ra chiều; chỉ số signed price impact sai lệch nhiều ở những lần giá đứng yên.
Nhóm cộng tác động giá của giao dịch mua và giao dịch bán mà không đổi dấu theo phía chủ động, làm giá trị trung bình gần bằng không dù từng nhóm giao dịch có phản ứng giá đáng kể.
Những giao dịch lớn được chia thành nhiều phần khớp trong 2 giây; phân tích tác động giá theo từng bản ghi khớp đang đếm chồng phần ảnh hưởng từ một yêu cầu giao dịch gốc.
Một giao dịch có giá khớp cao hơn midpoint trước khớp nhưng midpoint 30 giây sau còn cao hơn giá khớp; dashboard hiện realized spread âm và nhân viên cho rằng dữ liệu chắc chắn lỗi thay vì kiểm tra bất lợi thông tin.
Nhóm đo tác động giá theo 50 lần cập nhật sau khớp trong khoảng nghỉ trưa kéo dài, khiến giá trị ở phiên chiều được ghép cho giao dịch cuối phiên sáng mà không xử lý ranh giới phiên.
Cổ phiếu vừa giao dịch trở lại sau tạm ngừng, midpoint đầu tiên thay đổi mạnh so với báo giá trước khi ngừng; báo cáo quy toàn bộ biến động xuyên thời gian ngừng vào giao dịch khớp cuối cùng trước đó.
Hai địa điểm giao dịch cùng mã chứng khoán có giá bid/ask khác nhau trong 100 mili giây do độ trễ truyền dữ liệu; phân tích price impact sau khớp đang chọn midpoint hợp nhất không cùng mốc với giao dịch tại địa điểm gốc.
Một lệnh mua được gửi lúc 09:59:59.900 nhưng khớp lúc 10:00:00.100 khi spread đã nới rộng; nhóm chấm điểm execution quality dùng báo giá lúc khớp cho cả đo chi phí từ quyết định gửi lệnh.
Lệnh mua 10.000 cổ phiếu khớp thành ba phần ở các giá và thời điểm khác nhau, còn phần dư bị hủy; báo cáo chỉ dùng VWAP của phần đã khớp mà bỏ tỷ lệ không khớp và chênh lệch so với giá quyết định.
Một giao dịch được khớp cải thiện giá so với ask niêm yết, nhưng phí giao dịch tại địa điểm đó cao hơn địa điểm khác; dashboard chỉ xem execution price và bỏ chi phí thực tế sau phí.
Hai tuyến chuyển lệnh có cùng giá khớp trung bình nhưng một tuyến trả kết quả trong 30 mili giây, tuyến còn lại trong 450 mili giây; báo cáo chất lượng thực hiện không đo thời gian chờ và biến động báo giá trong lúc chờ.
Một lệnh giới hạn giá mua không khớp ở một địa điểm giao dịch rồi được hủy và gửi sang địa điểm khác khi giá tăng; đánh giá tuyến chuyển lệnh chỉ ghi giá của các lần khớp thành công.
Một lệnh lớn quét ba mức ask và bị chia thành nhiều giao dịch con, nhưng báo cáo trộn tổng số lần khớp với số lệnh gốc để tính fill rate và market impact.
Một lệnh đặt mua bị từ chối do điều kiện giao dịch tại địa điểm nhận lệnh, nhưng bảng phân tích chỉ giữ các lệnh đã khớp; tỷ lệ thực hiện của địa điểm được báo gần 100% và không phản ánh yêu cầu thất bại.
Bộ giám sát ghi giá khớp tốt hơn midpoint so với báo giá hợp nhất, nhưng bảng giá hợp nhất đã cập nhật sau khi giao dịch hoàn tất 20 mili giây; kết luận về price improvement phụ thuộc việc căn chỉnh thời gian chưa kiểm chứng.
Trong một phiên sôi động, 95% thời gian spread hẹp nhưng 70% khối lượng khớp xảy ra vào các giây spread nới rộng; báo cáo so spread time-weighted với chi phí thực hiện theo giao dịch mà chưa tách trọng số.
Mã A cập nhật báo giá 20.000 lần mỗi phiên còn mã B chỉ 200 lần, trong khi tổng thời gian giao dịch tương đương; bảng spread event-weighted ưu tiên mã A quá mức trong báo cáo tổng hợp thị trường.
Khi gom spread theo từng phút, nhóm dùng giá trị cuối phút để đại diện cả phút dù các mức spread cực rộng chỉ tồn tại trong 100 mili giây giữa phút; báo cáo biến động theo thời gian bị làm phẳng.
Một phiên có hàng nghìn lần sửa báo giá ở cuối ngày, nhưng không có giao dịch tương ứng; số cập nhật cao làm spread trung bình theo sự kiện khác xa spread theo thời gian dù khả năng khớp chưa đổi.
Hai nhà cung cấp báo giá cho cùng cổ phiếu lệch 15 mili giây; khi cho phép as-of join tối đa 50 mili giây thay vì 5 mili giây, số giao dịch ghép được tăng nhưng nhiều giao dịch dùng báo giá cũ.
Báo giá khả dụng gần nhất trước giao dịch đã cũ hơn 2 giây vì nguồn cấp dữ liệu ngắt quãng; dashboard vẫn tính effective spread và không đánh dấu độ tuổi báo giá.
Nhóm thử dịch thời gian nguồn báo giá giả lập thêm và bớt 10, 25, 50 mili giây; thứ hạng các địa điểm theo realized spread đổi đáng kể nhưng báo cáo chính thức chỉ giữ kết quả tại độ trễ bằng không.
Giao dịch và báo giá sử dụng timestamp trao đổi khác với timestamp nhận ở bộ xử lý, và một vài gói tới ngược thứ tự; nhóm kiểm thử đo chi phí khớp bằng cả hai loại mốc nhưng chưa lý giải chênh lệch.
Một nhà cung cấp tăng thời gian truyền từ 5 lên 80 mili giây khi thị trường biến động, khiến quote matching sai lệch tập trung ở những giao dịch lớn; báo cáo độ trễ chỉ đưa một giá trị bình quân cả ngày.
Nguồn sổ lệnh bị gián đoạn một phút ngay lúc giá biến động mạnh, nhưng số liệu chất lượng khớp vẫn được tổng hợp từ các giao dịch còn báo giá; tỷ lệ phủ dữ liệu không hiển thị trong dashboard.
Một bộ lọc tự động loại mọi trạng thái spread âm hoặc bằng không, nhưng các khoảng khóa giá hợp lệ cần được phân biệt với dữ liệu sổ lệnh lỗi; số quan sát bị loại thay đổi mạnh giữa hai địa điểm.
Sau khi nâng cấp kênh dữ liệu, tỷ lệ giao dịch ghép được với báo giá tăng từ 93% lên 99%, đồng thời spread hiệu dụng trung bình giảm; nhóm chưa đánh giá liệu khác biệt đến từ thanh khoản hay từ điều kiện ghép.
Các giao dịch ở 10 phút đầu phiên có nhiều lần khớp vượt mức giá tốt nhất và độ sâu thay đổi nhanh; bảng bình quân toàn phiên che khuất mức chi phí cao vào giờ mở cửa.
Một mã rất ít giao dịch có spread trung vị trong phiên ổn định nhưng các lệnh lớn hiếm khi khớp đủ; nhóm dùng spread một mình để kết luận có thể thực hiện lệnh lớn với chi phí thấp.
Dữ liệu sổ lệnh có trạng thái mỏng ở phía bid trước nhiều giao dịch bán, nhưng nhóm so sánh thanh khoản chỉ tổng hợp độ sâu ask; báo cáo không phản ánh bất cân xứng sức hấp thụ giữa lệnh mua và bán.
Một dashboard theo dõi chất lượng thực hiện lệnh báo số liệu tốt nhờ loại các lệnh hủy hoặc khớp một phần, trong khi bộ phận giao dịch quan tâm tỷ lệ hoàn tất và thời gian chờ của tất cả yêu cầu.
Nhóm phân tích lập bản đồ spread và độ sâu theo giờ cho hai cổ phiếu nhưng không chuẩn hóa độ biến động và giá trị giao dịch; so sánh giữa mã dễ dẫn đến kết luận không tương đồng về thanh khoản.
Hai phiên có cùng spread trung bình nhưng phiên thứ nhất trải qua 10 phút mất dữ liệu ở đỉnh biến động và phiên thứ hai có dữ liệu đầy đủ; người quản lý muốn đánh giá độ tin cậy của bảng xếp hạng thanh khoản.
Một biểu đồ cho thấy mức tác động giá bình quân tăng cùng khối lượng giao dịch, nhưng các giao dịch lớn chủ yếu xảy ra lúc thị trường biến động; báo cáo chưa tách khác biệt quy mô giao dịch với điều kiện thị trường.
Đội giao dịch muốn ước lượng khả năng khớp 5.000 cổ phiếu ngay tại một thời điểm từ sổ lệnh đã tái dựng, nhưng báo cáo chỉ cung cấp chênh lệch bid/ask và lượng tại giá tốt nhất chứ không có đường độ sâu.
Bảng đối chiếu phiên sáng và phiên chiều cho spread bình quân giống nhau, nhưng phiên chiều có nhiều khoảng báo giá đã quá cũ; nhóm chuẩn bị công bố chất lượng khớp mà chưa áp tiêu chí tuổi dữ liệu.
Một báo cáo dùng giá đóng cửa và lợi nhuận giữ danh mục nhiều tháng để giải thích hiệu quả từng giao dịch trong phiên, khiến câu hỏi về spread, độ sâu và tác động giá sau khớp bị lẫn với đánh giá đầu tư nhiều kỳ.
