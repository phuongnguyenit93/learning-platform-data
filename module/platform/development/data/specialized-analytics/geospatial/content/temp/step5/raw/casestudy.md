Nhóm phân tích điểm đặt trạm y tế nhận hai tệp tọa độ cùng tên cột x và y, nhưng một tệp dùng WGS84 theo độ còn tệp kia dùng phép chiếu phẳng theo mét; kết quả nối điểm với phường tạo nhiều trạm nằm ngoài địa giới thành phố.
Bộ dữ liệu cơ sở giáo dục ghi vị trí theo thứ tự vĩ độ rồi kinh độ, trong khi bước xử lý tiếp nhận theo thứ tự kinh độ rồi vĩ độ; nhiều điểm được chuyển tới vùng biển xa địa bàn nghiên cứu.
Một báo cáo đo khoảng cách từ hộ gia đình tới bệnh viện bằng phép tính Euclid trực tiếp trên kinh độ và vĩ độ, dẫn đến giá trị được gắn nhãn kilômét dù dữ liệu chưa chuyển sang hệ tọa độ phù hợp.
Vùng khảo sát trải qua hai múi chiếu UTM nhưng các nhóm nguồn dùng cùng số EPSG theo địa phương; khi ghép dữ liệu, những điểm ở rìa khu vực xuất hiện sai lệch hàng trăm mét so với đường ranh chính thức.
Hai cơ quan cung cấp cùng địa điểm công cộng bằng hệ tọa độ địa lý nhưng khác mốc quy chiếu trắc địa; sai lệch vị trí nhỏ vẫn làm thay đổi việc điểm được gán cho thửa đất hoặc phường nào.
Dữ liệu tọa độ của điểm cứu hộ chỉ được làm tròn tới hai chữ số thập phân theo độ, nhưng báo cáo kết luận khoảng cách tiếp cận chính xác đến vài chục mét giữa các cơ sở cạnh tranh.
Đơn vị cung cấp dữ liệu GPS giao nhận thông báo sai số vị trí từ 20 đến 80 mét, trong khi nhiều điểm nằm cách ranh giới phường chưa tới 30 mét; thống kê theo phường thay đổi mạnh theo thuật toán gán điểm.
Địa chỉ khách hàng được geocode về tâm tuyến đường thay vì lối vào tòa nhà; khi đánh giá khả năng đi bộ đến trạm xe buýt, khoảng cách nối vào mạng đường không phản ánh đường vào thực tế.
Một khu chung cư có bốn tòa và một mã địa chỉ chung được geocode thành một điểm, khiến toàn bộ cư dân được gán cho một phường dù khuôn viên kéo dài qua hai địa giới.
Tệp vị trí cơ sở dịch vụ lưu tọa độ của trụ sở pháp lý thay vì nơi tiếp đón người dân, làm vùng tiếp cận dịch vụ 15 phút bao phủ sai các khu dân cư cần phục vụ.
Khi kiểm tra dữ liệu điểm cấp nước, một số bản ghi có kinh độ bằng 0 hoặc vĩ độ bằng 0 do thiếu dữ liệu nhưng vẫn được hệ thống xem là tọa độ hợp lệ để tính khoảng cách.
Các điểm trường học có thông tin độ chính xác khác nhau giữa địa chỉ geocode, đo GPS ngoài thực địa và vị trí nhập thủ công; báo cáo vùng phục vụ chưa gắn độ tin cậy theo nguồn tọa độ.
Một địa điểm nằm đúng trên đường ranh hai quận; phép spatial join dùng contains loại điểm này khỏi cả hai quận, trong khi phép intersects lại tạo hai bản ghi và đếm trùng cơ sở.
Điểm khám chữa bệnh nằm cách ranh phường 2 mét nhưng nguồn tọa độ có sai số 15 mét; báo cáo tỷ lệ phủ dịch vụ theo phường đang coi kết quả gán vùng là hoàn toàn chắc chắn.
Dữ liệu đường biên hành chính ở hai lớp bản đồ không khớp từng mét, tạo dải khe hở và chồng lấn nhỏ; các điểm nằm trong dải này không thể được gán một mã vùng ổn định.
Một polygon phường tự cắt tại góc ranh sau lần cập nhật hình học, khiến diện tích tính khác thường và thao tác gán nhiều địa điểm bị thất bại nhưng chưa có kiểm tra topology trước phân tích.
Một quận gồm phần đất liền và đảo nhỏ được biểu diễn dưới dạng nhiều polygon rời; pipeline chuyển nhầm sang một polygon đơn và bỏ mất các cơ sở dịch vụ trên đảo.
Khi đánh giá khoảng cách của điểm gần biên giới tỉnh, nhóm phân tích chỉ tải mạng đường trong tỉnh đó; cơ sở gần nhất bên kia ranh giới bị loại dù người dân vẫn có thể tiếp cận.
Một phường ven sông có ranh hình học cắt dọc con sông nhưng điểm GPS phương tiện ghi trên mặt nước được làm tròn về bờ; quy tắc gán phường khiến số chuyến của các đơn vị thay đổi bất thường.
Kho dữ liệu lưu phiên bản địa giới mới và cũ nhưng thiếu ngày có hiệu lực cho từng polygon; số liệu dân số năm trước đang bị ghép với địa giới hiện tại mà không ghi quy tắc chuyển đổi.
Đầu năm, một xã được tách thành hai xã mới, nhưng dữ liệu dân số chỉ có tổng số của xã cũ; báo cáo tiếp cận dịch vụ theo xã mới có mẫu số chưa được phân bổ.
Hai phường sáp nhập thành một đơn vị từ giữa năm, trong khi số cơ sở khám bệnh vẫn ghi mã phường cũ; bảng so sánh trước và sau đang có số cơ sở ở đơn vị mới không khớp tổng lịch sử.
Một phần dân cư từ huyện A chuyển sang huyện B do điều chỉnh địa giới, nhưng báo cáo tăng dân số huyện B coi toàn bộ phần được chuyển như tăng dân số tự nhiên.
Tổng dân số sau khi chuyển từ địa giới năm 2020 sang năm 2025 cao hơn tổng dân số gốc vì các phần giao diện tích bị chồng lấn trong bảng phân bổ.
Khi dùng tỷ trọng diện tích để phân bổ dân số phường cũ sang phường mới, một phường có 70% diện tích là khu công nghiệp và hồ nước khiến giả định dân cư phân bố đều thiếu hợp lý.
Một điểm dân cư tập trung trong các tòa cao tầng chiếm diện tích nhỏ, nhưng phép nội suy diện tích gán phần lớn dân số sang vùng mới rộng hơn và ít nhà ở hơn.
Dữ liệu raster dân số theo ô lưới có năm tham chiếu khác với dữ liệu ranh giới, khiến việc phân bổ lại dân số cần phân biệt thay đổi địa giới với tăng giảm dân số thực tế.
Chỉ tiêu số học sinh trên 1.000 trẻ em được so qua các phiên bản quận, nhưng nhóm tuổi trong nguồn dân số theo quận cũ chưa được phân bổ riêng mà dùng luôn tỷ trọng của tổng dân số.
Trong nghiên cứu vùng thiếu bác sĩ, người phân tích chuyển số bác sĩ và dân số bằng hai bảng crosswalk khác nhau; tỷ lệ bác sĩ trên dân số ở địa giới mới trở nên khó đối soát.
Một đoạn ranh giới thay đổi nhưng các mã vùng cũ được tái sử dụng cho hai polygon khác nhau theo năm; phép nối bằng mã vùng không kèm phiên bản làm báo cáo gộp sai lịch sử.
Dữ liệu khảo sát hộ gia đình được công bố ở cấp huyện theo địa giới năm 2021, còn chỉ số dịch vụ ở cấp xã theo năm 2026; báo cáo đang so sánh trực tiếp hai đơn vị không tương đương.
Sau tái tổ chức hành chính, báo cáo cần duy trì cả chuỗi xu hướng theo địa giới gốc và ảnh chụp theo địa giới hiện tại, nhưng kho dữ liệu chỉ giữ duy nhất polygon mới nhất.
Nhóm nghiên cứu muốn so tỷ lệ tiếp cận trường học trước và sau khi tách phường; tỷ lệ tăng dù số trường và tuyến đường không đổi, do mẫu số dân số được phân bổ lại khác phương pháp.
Một nhóm lập bản đồ rủi ro theo mã xã năm 2024 nhưng danh sách điểm đo năm 2026 theo xã mới; các xã không tìm thấy khóa nối bị loại khỏi số liệu cuối mà không có bảng đối chiếu.
Trong báo cáo dân số theo vùng, dân số được phân bổ dưới dạng số thực rồi làm tròn độc lập từng xã mới; tổng số người sau làm tròn lệch khỏi tổng dân số gốc ở nhiều huyện.
Ranh giới hành chính được cập nhật qua nhiều đợt nhỏ, nhưng bản đồ dữ liệu không ghi nguồn, thời điểm phát hành và người xác nhận; chỉ số khu vực thay đổi mà không truy được phiên bản.
Một quận ven đô có tăng dân số mạnh và đồng thời thay đổi địa giới; báo cáo mức độ tiếp cận cơ sở y tế dùng dân số năm cũ nhưng mạng lưới dịch vụ năm mới mà không ghi rõ chênh thời điểm.
Chương trình phân bổ ngân sách dựa trên dân số nằm trong bán kính 2 km của trung tâm hành chính, nhưng nhiều hộ phải đi vòng 7 km vì chỉ có một cầu bắc qua sông.
Bán kính đường chim bay 1,5 km từ bệnh viện phủ phần lớn một khu dân cư, nhưng mạng đường thực tế có hàng rào đường sắt và chỉ một đường hầm cho người đi bộ.
Trung tâm tiếp nhận hồ sơ nằm gần khu dân cư theo khoảng cách Euclid, nhưng đường một chiều buộc ô tô phải đi vòng; kết quả vùng phục vụ bằng mạng đường khác đáng kể vùng bán kính.
Một xã miền núi cách trạm y tế 4 km theo đường thẳng, nhưng tuyến đường bộ qua đèo dài 18 km; báo cáo so sánh khả năng tiếp cận giữa xã núi và xã đồng bằng đang dùng cùng bán kính.
Nhóm phân tích vùng phục vụ xe cứu thương chỉ có thời gian di chuyển ô tô ban ngày, trong khi đường tới một số thôn bị đóng về đêm; kết quả vùng 15 phút không phản ánh giờ trực thực tế.
Trong bài toán tiếp cận trường học bằng đi bộ, mạng đường thiếu lối đi bộ nối hai cụm dân cư, khiến thuật toán tìm đường dài hơn nhiều so với tuyến mà cư dân sử dụng hằng ngày.
Dữ liệu tuyến xe buýt có điểm dừng nhưng không có lịch chạy hoặc thời gian chờ, trong khi báo cáo ghi khả năng tiếp cận bằng phương tiện công cộng trong 30 phút dựa trên thời gian ngồi xe.
Hai phòng khám nằm cách khu nhà ở tương đương theo đường thẳng, nhưng một nơi chỉ có đường tiếp cận dành cho xe máy, nơi còn lại có tuyến đi bộ và xe buýt trực tiếp.
Nhóm phân tích kết nối một điểm dân cư tới nút mạng gần nhất nhưng nút ở phía bên kia đường cao tốc không có lối băng qua; vùng đi lại tạo tuyến rút ngắn không tồn tại trong thực tế.
Một cầu vượt vừa hoàn thành làm thời gian tới bệnh viện giảm nhiều, nhưng mạng đường dùng để đo accessibility chưa cập nhật; so sánh năm trước và năm sau bỏ sót thay đổi hạ tầng.
Đường giao thông trong khu công nghiệp có cổng chỉ mở trong giờ hành chính, nhưng phân tích vùng phục vụ ngoài giờ vẫn coi tất cả đoạn đường đi qua được.
Khi tính vùng đi lại 20 phút, nhà phân tích dùng tốc độ trung bình đồng nhất cho đường cao tốc, đường nội bộ và đường đất; các xã có địa hình khó khăn được ghi là dễ tiếp cận hơn thực tế.
Một trung tâm hỗ trợ có thể phục vụ 200 người mỗi ngày nhưng vùng 15 phút chứa 10.000 cư dân; chỉ số phần dân số trong vùng tiếp cận đang được hiểu nhầm là phần thực sự được đáp ứng nhu cầu.
Nhóm đánh giá khả năng tiếp cận dịch vụ theo mạng đường chỉ đếm cơ sở gần nhất mà không xét giờ mở cửa; nhiều hộ có tuyến đi nhanh tới một cơ sở đóng cửa vào cuối tuần.
Trong vùng nội thành, cùng một điểm xuất phát mất 12 phút di chuyển tới cơ sở vào sáng Chủ nhật nhưng 35 phút vào giờ cao điểm; báo cáo accessibility chỉ lưu một giá trị tĩnh.
Một khu dân cư nằm trong vòng tròn 3 km của ba bệnh viện nhưng chỉ đi được tới một bệnh viện trong 20 phút; tổng số lựa chọn khả dụng đang bị phóng đại theo bán kính.
Trong khu vực nông thôn, cư dân phải đi phà qua sông với thời gian chờ phụ thuộc lịch chuyến; kết quả mạng đường mặc định phà không chờ làm thời gian tiếp cận quá lạc quan.
Khi một tuyến đường bị ngập theo mùa, vùng đi lại của trạm y tế đổi mạnh trong mùa mưa, nhưng phân tích chỉ dùng mạng đường và vận tốc của mùa khô.
Một khu vực đảo nhỏ có đường bộ nội đảo nhưng không kết nối với mạng đường đất liền; phép tính accessibility trả không thể đến bệnh viện dù cư dân có tuyến tàu vận tải hành khách.
Điểm đại diện xã được đặt tại tâm hình học rơi vào rừng không có đường, khiến khoảng cách tới trung tâm dịch vụ không thể đại diện cho nơi tập trung dân cư sinh sống.
Một phường có cư dân tập trung gần rìa phía nam nhưng tâm polygon nằm xa mạng đường chính; việc chỉ dùng một tâm phường tạo sai lệch lớn so với tính theo ô dân số.
Khi tổng hợp số dân trong vùng phục vụ 15 phút, các ô raster dân số bị cắt bởi ranh isochrone đang được đếm nguyên ô, khiến dân số tiếp cận tăng nhảy theo độ phân giải lưới.
Vùng 10 phút theo đường đi của nhiều cơ sở có thể chồng lên cùng một khu dân cư; cộng riêng số dân phục vụ bởi từng cơ sở tạo tổng cao hơn dân số thực trong vùng.
Địa bàn A có nhiều cơ sở dịch vụ gần nhau nhưng dân số rất đông, còn địa bàn B ít cơ sở nhưng dân số thưa; so sánh chỉ số số cơ sở trên km² đang che khuất khả năng tiếp cận trên đầu người.
Một huyện có nhiều trạm y tế ở trung tâm huyện và ít trạm tại vùng sâu; tỷ lệ cơ sở trên 10.000 dân tốt nhưng phân bố thời gian đi lại của các thôn xa vẫn rất bất lợi.
Khi dùng vùng phục vụ theo xe máy để đánh giá tiếp cận trường học của học sinh tiểu học, báo cáo không xét khả năng tự đi bộ hoặc giới hạn phương tiện của nhóm được phục vụ.
Một chỉ số bất bình đẳng vùng được tính từ thời gian tới cơ sở gần nhất, nhưng bỏ qua chi phí di chuyển và giờ làm việc; hai xã có cùng thời gian nhưng điều kiện sử dụng dịch vụ khác nhau.
Khi so hai tỉnh có quy mô dân số rất khác nhau, nhóm phân tích lấy trung bình không trọng số thời gian tiếp cận của các xã, làm xã nhỏ và xã đông dân có tác động bằng nhau lên kết quả.
Một quận có 80% dân số đến dịch vụ trong 20 phút nhưng 20% còn lại cần hơn một giờ; chỉ số trung bình toàn quận che khuất phần đuôi phân bố khó tiếp cận.
Trong báo cáo tiếp cận theo nhóm tuổi, dữ liệu độ tuổi chỉ có ở cấp huyện còn vùng đi lại ở cấp ô lưới; phép phân bổ nhóm tuổi theo diện tích không kiểm chứng giả định cư trú đồng đều.
Nhóm phân tích coi tất cả bệnh viện là điểm đến tương đương, dù cơ sở chỉ cung cấp một số chuyên khoa; kết quả khoảng cách tiếp cận cho nhu cầu khám chuyên khoa không phản ánh khả năng phục vụ.
Khi đánh giá lợi ích mở thêm một điểm dịch vụ, nhóm chỉ so diện tích vùng phục vụ mới mà không đo số cư dân mới được phục vụ và mức giảm thời gian đi lại cho các vùng đang thiếu.
Một trạm dịch vụ mới có vùng đường đi 15 phút mở rộng ít do trùng vùng cơ sở cũ, nhưng giảm thời gian đi lại đáng kể cho khu dân cư đông người nằm trong phần chồng lấn.
Đơn vị phân tích công bố tỷ lệ cư dân có thể đi tới hai cơ sở trong 30 phút nhưng bộ mạng đường mới có thêm đường một chiều; thống kê thay đổi dù vị trí cơ sở và dân số giữ nguyên.
Một khu vực có điểm tiếp cận gần mạng đường bị gắn nhầm vào đoạn đường dành cho phương tiện khẩn cấp, khiến mô hình đi bộ cho kết quả tuyến đường ngắn không hợp lệ.
Nhà phân tích nhận kết quả Moran's I dương trên tỷ lệ thiếu dịch vụ theo xã, nhưng trọng số lân cận dựa trên tiếp giáp ranh giới chưa được chuẩn hóa và có nhiều xã đảo không có hàng xóm.
Hai phường chỉ chạm nhau tại một đỉnh, không chia sẻ cạnh ranh; ma trận lân cận queen và rook đưa chúng vào hai cấu hình khác nhau làm chỉ số tự tương quan thay đổi.
Đối với vùng đảo không tiếp giáp bất kỳ xã nào, cách gán hàng xóm theo tiếp giáp tạo hàng toàn số không trong ma trận trọng số không gian và làm diễn giải tự tương quan thiếu nhất quán.
Nhóm nghiên cứu dùng vùng ảnh hưởng trong bán kính 5 km cho đô thị đông xã nhỏ và huyện miền núi xã rất lớn; số hàng xóm trung bình thay đổi mạnh giữa hai địa bàn.
Một báo cáo tỷ lệ bệnh nhân trên dân số dùng trọng số số người để tính trung bình nhưng tính Moran's I trên tỷ lệ chưa xét sai số do xã có dân số rất nhỏ.
Nhóm phân tích nhận diện cụm giá nhà cao từ Moran's I toàn cục, nhưng chỉ số toàn cục không cho biết cụ thể các đơn vị nào tạo cụm hay điểm ngoại lệ không gian.
Phân tích LISA trên 500 xã trả về hàng chục cụm có p-value nhỏ hơn 0,05; báo cáo đang coi tất cả có ý nghĩa mà chưa kiểm tra vấn đề kiểm định nhiều vị trí.
Trong một thành phố có một vùng rất giàu nằm cạnh các vùng nghèo, phân tích local autocorrelation gắn nhãn high-low nhưng dashboard lại diễn giải đó là cụm high-high.
Để phát hiện cụm vùng khó tiếp cận dịch vụ, nhóm dùng tỷ lệ thiếu tiếp cận theo xã chưa chuẩn hóa năm dân số và không kiểm tra giá trị ngoại lệ do mẫu số nhỏ.
Chỉ số Moran's I được tính trên số lượng cơ sở dịch vụ theo xã, nhưng xã có diện tích lớn chứa nhiều cơ sở hơn; kết quả có thể phản ánh quy mô địa bàn thay vì mô hình phân bố tiếp cận.
Khi thay trọng số lân cận từ chung cạnh sang k láng giềng gần nhất, thống kê tự tương quan trên cùng dữ liệu đổi dấu; báo cáo chưa kiểm tra tính bền vững theo định nghĩa láng giềng.
Trong một huyện, các vùng tỷ lệ tiếp cận thấp nằm sát nhau do cùng bị ngăn bởi sông; nhóm phân tích quy cụm không gian cho đặc điểm dân cư mà chưa xét rào cản giao thông.
Một báo cáo so độ tập trung của thiếu dịch vụ trước và sau mở cầu dùng khác phiên bản ranh giới, khiến cấu trúc láng giềng cũng thay đổi và kết quả tự tương quan khó đối chiếu trực tiếp.
Khi điểm cơ sở tập trung dọc quốc lộ, nhóm sử dụng phương pháp phân tích mật độ điểm trên mặt phẳng mà không xét cơ sở chỉ có thể tiếp cận qua mạng đường.
Mẫu vị trí được ghi từ những hộ chịu khó tham gia khảo sát và tập trung quanh trung tâm thị trấn, khiến các vùng ít quan sát bị gắn nhãn thưa dân dù không có dữ liệu khảo sát đáng tin.
Bản phân tích cho thấy sự liên hệ giữa tỷ lệ nghèo và thiếu tiếp cận ở cấp xã, nhưng các hộ nghèo và hộ xa dịch vụ không nhất thiết là cùng hộ; kết luận về từng cá nhân vượt phạm vi dữ liệu tổng hợp.
Khi phát hiện cụm vùng đi lại dài, nhóm dựa vào chỉ số tự tương quan nhưng không đánh giá ảnh hưởng của cấu trúc mạng đường có điểm nút tập trung quanh một cây cầu.
Đơn vị nghiên cứu dùng kết quả hồi quy thông thường trên số liệu xã nhưng phần dư có tự tương quan không gian rõ, khiến độ bất định của các hệ số có nguy cơ bị đánh giá thấp.
Moran's I của các xã là dương trong năm đầu nhưng gần bằng không năm sau; phân tích không nêu việc thay đổi ranh giới, dân số và ma trận trọng số khiến đối chiếu chưa đáng tin.
Khi một quận được tách thành nhiều phường nhỏ hơn, tỷ lệ có dịch vụ trong 15 phút ở cấp phường cho thấy chênh lệch lớn hơn nhiều so với cách gộp theo quận.
Nhóm so bất bình đẳng tiếp cận qua các quận nhưng dùng ranh giới hành chính mới ở năm sau, làm số vùng và diện tích thay đổi nên chênh lệch có thể phản ánh MAUP.
Kết luận rằng một khu vực là điểm nóng thiếu dịch vụ biến mất khi chuyển từ đơn vị phường sang ô lưới 1 km, nhưng nhóm chưa báo cáo độ nhạy theo cách chia vùng.
Trong một bản phân tích, cùng các hộ dân và cơ sở dịch vụ được gộp thành vùng hành chính hoặc các lưới vuông khác nhau; mối tương quan giữa mật độ dân số và tiếp cận đổi đáng kể.
Hai phương pháp ghép phường nhỏ vào cụm vùng lớn đều hợp lệ về mặt địa giới nhưng tạo thứ hạng bất bình đẳng tiếp cận khác nhau giữa các vùng.
Nhóm báo cáo tỷ lệ dân cư chưa có dịch vụ bằng trung bình cộng tỷ lệ các phường, trong khi số dân các phường rất khác nhau và kết quả khác với tỷ lệ tổng dân số toàn quận.
Khi phân vùng theo khoảng cách Euclid tới bệnh viện thay vì theo mạng đường, người dân phía bên kia sông được xếp cùng cụm thuận lợi dù thiếu cầu nối trực tiếp.
Chỉ số vùng thiếu dịch vụ thay đổi mạnh khi dịch gốc lưới ô vuông đi nửa kích thước ô, dù dữ liệu điểm và dân cư không đổi; báo cáo chưa kiểm tra ảnh hưởng vị trí lưới.
Nhóm muốn so kết quả giữa lưới 500 m và lưới 2 km nhưng ngưỡng số dân tối thiểu trong mỗi ô chưa được điều chỉnh, khiến ô nhỏ nhiều nhiễu và ô lớn che mất cụm khó tiếp cận.
Đơn vị dùng số trường học theo địa giới năm 2020 và dân số theo địa giới năm 2026 để tính chênh lệch huyện; kết quả tăng giảm rất lớn ở huyện vừa tách.
Một điểm trên biên quận được geocode với độ chính xác thấp, và cùng điểm này thay đổi quận khi dùng phiên bản polygon khác; nhật ký phân tích chưa ghi cả độ chính xác lẫn phiên bản địa giới.
Một dự án đánh giá dịch vụ sau khi sáp nhập huyện, dùng tỷ trọng diện tích để chia dân số và tỉ lệ trung bình để gộp chỉ số tiếp cận, làm tổng dân số đối chiếu đúng nhưng tỷ lệ tiếp cận không phản ánh vị trí cư trú.
Khi tính tỷ lệ người có đường đi dưới 30 phút tại các đơn vị mới, vùng đi lại theo mạng đường cắt qua ranh giới nhưng thống kê chỉ dùng cơ sở và cư dân nằm trong cùng xã.
Với ba phiên bản ranh giới kế tiếp, bảng đối chiếu dân số gắn các ô chuyển tiếp độc lập mà không kiểm tra tổng các tỷ trọng bằng một; kết quả phân bổ nhiều bước làm mất hoặc tạo thêm dân số.
Bộ dữ liệu báo số cơ sở dịch vụ theo tọa độ đã hiệu chỉnh sau khi đổi đường phố, nhưng điểm được phân vùng bằng lớp địa giới cũ và không ghi ngày hiệu lực của địa chỉ hay polygon.
Trong một báo cáo đánh giá hai địa phương có cùng tỷ lệ bao phủ bán kính 2 km, người phân tích không so độ dài tuyến đường, tốc độ thực tế và hạn chế qua cầu, nên thứ hạng khả năng tiếp cận có thể đảo chiều.
Đội phân tích công bố cụm xã khó tiếp cận là bằng chứng phân bổ nguồn lực không công bằng, nhưng chưa kiểm tra tự tương quan không gian, độ nhạy với lân cận và thay đổi khi gộp xã.
Nhóm nghiên cứu sử dụng số dân cực nhỏ ở một vài ô lưới để công bố tỷ lệ tiếp cận chi tiết cùng vị trí các hộ dân; kết quả tuy chính xác theo phép tính nhưng có nguy cơ tái nhận diện người cư trú.
Một đợt cập nhật mạng đường thay đổi kết nối quanh bệnh viện nhưng không thay đổi số trạm; báo cáo so hai năm không lưu phiên bản mạng đường nên không tách được thay đổi hạ tầng với biến động điểm dịch vụ.
Khi lãnh đạo yêu cầu kết luận địa bàn nào bị thiệt thòi nhất, bộ phân tích chỉ có một chỉ số trung bình cấp huyện; dữ liệu ở cấp ô dân số cho thấy nhiều cộng đồng nhỏ xa dịch vụ trong chính huyện có điểm trung bình tốt.
