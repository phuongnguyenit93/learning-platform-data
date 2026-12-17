Một lớp điểm GPS có tọa độ 106,7 và 10,8 nhưng nhà phân tích nhập vào phần mềm theo trục x là vĩ độ; bước kiểm chứng phù hợp là gì?
A. Đổi hệ quy chiếu sang hệ phẳng trước khi xem ý nghĩa hai trục.
B. Đối chiếu quy ước kinh độ-vĩ độ và trật tự trục của nguồn.
C. Làm tròn mỗi tọa độ đến ba chữ số rồi kiểm tra khoảng cách.
D. Lấy trọng tâm toàn bộ điểm để quyết định trục nào đúng.
Đáp án đúng: B

Dữ liệu ở EPSG:4326 cần tạo vùng đệm bán kính 500 mét quanh trạm y tế; phép xử lý phù hợp là gì?
A. Chuyển sang phép đo mét thích hợp hoặc dùng phép đo trắc địa.
B. Giữ kinh độ-vĩ độ rồi đặt khoảng đệm số học bằng 500 đơn vị.
C. Đổi bán kính thành 0,5 độ vì hệ kinh-vĩ độ dùng độ góc.
D. Chỉ tính khoảng cách giữa các trung tâm phường rồi cộng thêm đệm.
Đáp án đúng: A

Một phép đo khoảng cách dùng phép chiếu UTM nằm ngoài múi thiết kế; kết quả cần được kiểm tra ra sao?
A. Đánh giá độ méo theo phạm vi nghiên cứu rồi chọn CRS phù hợp.
B. Chấp nhận mọi khoảng cách vì UTM luôn bảo toàn độ dài toàn cầu.
C. Đổi mọi điểm về cùng một mã vùng hành chính trước khi đo.
D. Chỉ so sánh thứ tự các điểm để bỏ qua mọi sai số phép chiếu.
Đáp án đúng: A

Khi so diện tích hai huyện ở các vĩ độ khác nhau, tiêu chí chọn phép chiếu nên ưu tiên là gì?
A. Một CRS bảo toàn góc vì nó luôn giữ nguyên diện tích thực.
B. Một CRS kinh-vĩ độ rồi tính trực tiếp diện tích bằng độ vuông.
C. Một CRS cực địa phương cho từng điểm và bỏ qua diện tích vùng.
D. Một CRS bằng diện tích phù hợp với phạm vi cần phân tích.
Đáp án đúng: D

Một tệp tọa độ không có thông tin CRS nhưng nhiều điểm vẫn rơi trong Việt Nam khi giả định WGS84; cần làm gì?
A. Gán WGS84 vì một vài điểm rơi vào địa điểm có thể nhận diện.
B. Chọn CRS cho phép nối được nhiều điểm nhất vào các polygon.
C. Xác minh CRS gốc từ metadata hoặc nguồn trước khi chuyển đổi.
D. Đổi trật tự trục cho đến khi các điểm có khoảng cách gần nhau.
Đáp án đúng: C

Hai bộ điểm cùng ghi tên đường nhưng lệch đều khoảng 40 mét do khác datum; hướng kiểm tra thích hợp là gì?
A. Gộp các điểm bằng cách lấy trung bình tọa độ của hai nguồn.
B. Tăng bán kính ghép lên 50 mét mà không tìm nguyên nhân.
C. Chỉ giữ bộ điểm có số lượng bản ghi nhiều nhất trong kỳ.
D. Kiểm tra datum và phép biến đổi CRS trước khi ghép vị trí.
Đáp án đúng: D

Tọa độ nhà ở được làm tròn hai chữ số thập phân, trong khi ranh giới tổ dân phố rất nhỏ; rủi ro chủ yếu là gì?
A. Sai số vị trí có thể lớn hơn đơn vị vùng cần phân bổ.
B. Dân số vùng sẽ tăng vì có nhiều điểm cùng tọa độ.
C. Mọi điểm sau làm tròn đều nằm chính xác ở tâm vùng gốc.
D. Quan hệ kề nhau của các đa giác sẽ tự mất sau phép làm tròn.
Đáp án đúng: A

Một hộ có sai số định vị 80 mét nhưng cách ranh phường chỉ 20 mét; báo cáo phân bổ cần làm gì?
A. Gán chắc chắn hộ vào vùng có trọng tâm gần vị trí ghi nhận nhất.
B. Đánh dấu phân loại vùng chưa chắc chắn và thử phân bổ nhạy cảm.
C. Tăng mức độ chính xác bằng cách bổ sung hai chữ số thập phân.
D. Chọn vùng có nhiều dân nhất và giữ nguyên kết quả như dữ liệu thật.
Đáp án đúng: B

Một điểm rơi đúng lên đường biên của polygon; lựa chọn contains và covers khác nhau thế nào trong bài toán này?
A. Contains nhận điểm biên, còn covers chỉ nhận điểm nội thất.
B. Hai phép luôn loại điểm biên vì ranh giới không có diện tích.
C. Covers có thể nhận điểm biên, còn contains loại điểm nằm biên.
D. Hai phép luôn gán một điểm biên cho đúng một polygon.
Đáp án đúng: C

Một điểm nằm trên biên chung của hai xã đều được xét bằng covers; cần bổ sung quy tắc nào để tránh đếm đôi?
A. Cộng điểm vào cả hai xã rồi chia tổng dân số toàn huyện cho hai.
B. Ưu tiên xã có diện tích lớn hơn mà không ghi quy tắc xử lý.
C. Thay điểm bằng trọng tâm huyện trước khi nối sang cấp xã.
D. Quy định cách phân điểm biên và lưu mọi trường hợp mơ hồ.
Đáp án đúng: D

Lớp ranh giới có hai đa giác chồng nhau do lỗi số hóa; spatial join một điểm trả hai xã, cần xử lý gì?
A. Giữ hai lần ghép vì một điểm có thể nằm trong nhiều vùng hợp pháp.
B. Chuyển phép nối từ giao cắt sang khoảng cách gần nhất toàn vùng.
C. Kiểm tra chồng lấn và hiệu chỉnh topology trước khi tổng hợp.
D. Bỏ mọi điểm có hơn một kết quả rồi coi là không có dân cư.
Đáp án đúng: C

Một polygon ranh phường tự cắt tạo hình không hợp lệ, làm phép nối điểm ra kết quả thất thường; nên làm gì?
A. Chỉ đổi màu polygon để xác định đường bao có khép kín.
B. Chuyển tọa độ điểm thành chuỗi rồi ghép bằng mã địa chỉ.
C. Tính trung bình các đỉnh của polygon và bỏ đường biên.
D. Kiểm tra và sửa tính hợp lệ hình học trước khi chạy nối.
Đáp án đúng: D

Một khu bảo tồn được mô tả bằng polygon có lỗ cho khu dân cư bên trong; nối điểm phải phân biệt gì?
A. Điểm trong lỗ thuộc cả khu bảo tồn lẫn vùng ngoài ranh giới.
B. Tất cả điểm trong hộp bao đều thuộc khu bảo tồn nguyên vẹn.
C. Điểm trong lỗ không thuộc phần diện tích polygon có hiệu lực.
D. Chỉ các điểm rơi lên ranh lỗ mới không thuộc polygon.
Đáp án đúng: C

Phường A được chia thành A1 và A2 từ ngày 1/1, nhưng bản đồ đang nối dữ liệu dân cư tháng 12 theo ranh mới; cần kiểm tra gì?
A. Luôn dùng bản mới nhất vì nó có độ phân giải không gian tốt.
B. Lấy tên phường ở thời điểm xuất báo cáo để thay mã cũ.
C. Bỏ các hộ thuộc A vì mã đơn vị không còn tồn tại hiện nay.
D. Dùng ranh đúng thời điểm hoặc quy đổi ranh kèm nhật ký.
Đáp án đúng: D

Trong lớp vùng, có khoảng trống nhỏ giữa hai polygon do lỗi số hóa; các điểm trong khe hở cần xử lý thế nào?
A. Tự động gán tất cả điểm vào polygon có mã số thấp nhất.
B. Ghi nhận điểm không ghép và kiểm tra lỗi phủ kín trước khi gán.
C. Loại luôn các điểm không ghép khỏi mẫu mà không lập báo cáo.
D. Nhân đôi các điểm gần khe hở để tổng hai vùng cân bằng.
Đáp án đúng: B

Khi dùng điểm trung tâm tòa nhà thay vị trí lối vào, đo đi bộ đến trạm xe buýt có thể sai vì sao?
A. Trọng tâm luôn nằm trên tuyến đi bộ có thời gian ngắn nhất.
B. Lối vào thực có thể nối vào đoạn đường khác với trọng tâm.
C. Mọi tòa nhà đều có lối vào trùng với vị trí trọng tâm hình học.
D. Sai khác chỉ xuất hiện nếu sử dụng mạng đường có một chiều.
Đáp án đúng: B

Một huyện cũ tách thành ba huyện mới, cần so dân số hai năm theo cơ cấu chung; cách làm phù hợp là gì?
A. Ghép theo tên huyện mới và bỏ mã của huyện trước khi tách.
B. Cộng dân số ba huyện mới vào từng huyện cũ trong báo cáo.
C. Chỉ dùng số dân hiện tại vì ranh lịch sử không còn giá trị.
D. Lập bảng chuyển đổi vùng giữa các phiên bản địa giới.
Đáp án đúng: D

Khi phân bổ dân số vùng cũ sang vùng mới theo tỷ lệ diện tích giao nhau, giả định nền tảng là gì?
A. Giả định mật độ dân cư đồng đều trong vùng nguồn.
B. Dân số chỉ tập trung tại giao điểm của các đường biên vùng mới.
C. Mỗi vùng mới phải nhận cùng lượng dân bất kể phần diện tích.
D. Dân số có mật độ tỷ lệ nghịch với diện tích vùng được chồng.
Đáp án đúng: A

Trong một xã có hồ lớn không có người ở, chuyển dân số sang xã mới theo diện tích thuần có thể sai vì sao?
A. Hồ nước tự làm tăng dân số nếu hai xã có tỷ lệ chồng lấn.
B. Diện tích chồng lấn không thể tính được nếu có vùng không ở.
C. Diện tích mặt nước làm trọng số khác phân bố cư dân thực tế.
D. Mọi xã có hồ đều cần được phân dân theo diện tích thửa đất.
Đáp án đúng: C

Khi có raster mật độ dân cư đáng tin cậy, làm sao nâng chất lượng chuyển dân số qua ranh giới mới?
A. Lấy trung bình raster toàn tỉnh rồi gán đều cho từng huyện mới.
B. Gán toàn bộ dân của vùng cũ vào ô raster có giá trị lớn nhất.
C. Ưu tiên trọng số dân cư theo vùng giao thay diện tích.
D. Chỉ tính diện tích giao nhau vì raster không liên quan dân số.
Đáp án đúng: C

Một vùng cũ chia thành hai vùng mới, kết quả chuyển đổi cộng lại lớn hơn dân số nguồn 8%; phép QA cần kiểm tra gì?
A. Tăng dân số nguồn để khớp tổng hai vùng mới trong kỳ.
B. Bảo toàn tổng dân và xử lý chồng lấn trọng số crosswalk.
C. Làm tròn từng vùng mới lên số nguyên trước khi kiểm tra.
D. Thay mỗi trọng số bằng một để đỡ bị mất dân số trong phép chia.
Đáp án đúng: B

Bảng crosswalk dùng tỷ lệ diện tích nhưng tổng tỷ lệ của mỗi vùng nguồn bằng 0,95; bước kiểm tra phù hợp là gì?
A. Kiểm tra phần diện tích thiếu, ranh và tổng trọng số nguồn.
B. Chuẩn hóa tùy ý mà không lưu vùng không được ánh xạ.
C. Nhân dân số mỗi vùng với 0,95 để kết thúc chuyển đổi.
D. Chỉ bỏ năm phần trăm dân số và ghi là sai số ngẫu nhiên.
Đáp án đúng: A

Hai năm có ranh quận khác nhau, báo cáo tăng trưởng theo quận hiện tại cần làm gì trước?
A. Dùng ranh mỗi năm rồi so trực tiếp các mã quận giống tên.
B. Chỉ so tổng dân số toàn thành phố rồi gọi là tăng trưởng quận.
C. Quy đổi dân số cả hai năm về cùng phiên bản địa giới.
D. Bỏ năm trước của quận đã đổi tên khỏi toàn bộ phân tích.
Đáp án đúng: C

Một vùng có 1.000 hộ nhưng chỉ 200 hộ được geocode chính xác, số còn lại ở mức mã bưu chính; phân tích cần báo gì?
A. Một bản đồ chỉ chứa 200 hộ như thể toàn bộ vùng có vậy.
B. Tổng 1.000 điểm chính xác vì mọi hộ có cùng mã bưu chính.
C. Mọi hộ còn lại thuộc vùng chứa vị trí của hộ đầu tiên.
D. Độ chính xác định vị và độ nhạy của phân bổ theo vùng.
Đáp án đúng: D

Báo cáo số cơ sở y tế mỗi huyện đang so huyện dân số 20.000 với huyện 200.000; chỉ số bổ sung nào phù hợp?
A. Tỷ lệ cơ sở phục vụ theo dân số hoặc nhu cầu cùng vùng.
B. Số cơ sở tuyệt đối và bỏ mọi khác biệt quy mô dân số.
C. Tổng diện tích huyện vì mọi dân cư phân bố đều tuyệt đối.
D. Số cơ sở tại huyện đông dân được nhân thêm hệ số mười.
Đáp án đúng: A

Một tỷ lệ bệnh hiếm tăng rất cao tại xã chỉ có 30 dân sau một ca mới; cách diễn giải nào phù hợp?
A. Coi tỷ lệ quan sát là xu hướng chắc chắn của toàn khu vực.
B. Kèm mẫu số và độ bất định trước khi xếp hạng các xã.
C. Bỏ mẫu số và chỉ so các phần trăm giữa các xã khác nhau.
D. Nhân số ca quan sát theo diện tích để giảm dao động thống kê.
Đáp án đúng: B

Dân số cư trú theo đêm khác dân số đi làm ban ngày, đánh giá tiếp cận dịch vụ giờ hành chính nên xét gì?
A. Dân số có mặt trong thời điểm dịch vụ phục vụ nếu có dữ liệu.
B. Chỉ dân số thường trú vì mọi người luôn ở nhà lúc ban ngày.
C. Tổng dân số hộ khẩu toàn tỉnh cho mỗi khu vực trong thành phố.
D. Số cơ sở kinh doanh trong vùng thay hoàn toàn số người dùng.
Đáp án đúng: A

Để giữ riêng tư khi công bố phân bố vị trí bệnh nhân theo cụm, lựa chọn nào giúp giảm nguy cơ tái định danh?
A. Xuất từng tọa độ chính xác nhưng xóa họ tên của bệnh nhân.
B. Giữ tọa độ nhà và đổi ký hiệu hiển thị trên bản đồ.
C. Tổng hợp theo vùng đủ lớn và kiểm soát nhóm có số đếm nhỏ.
D. Ghi mã bệnh nhân băm cùng tọa độ và công bố toàn bộ.
Đáp án đúng: C

Khi vị trí hộ gia đình chỉ có tọa độ làm mờ ngẫu nhiên 200 mét, kết luận ở mức tổ phố nhỏ cần được xử lý ra sao?
A. Giảm bán kính làm mờ trên dữ liệu đã công bố để lấy vị trí thật.
B. Gán mọi hộ cho tổ gần nhất rồi báo tỷ lệ không có sai số.
C. Đánh giá sự không chắc chắn thay vì gán chắc từng hộ vào tổ.
D. Chuyển toàn bộ tọa độ sang hệ phẳng để xóa sai số làm mờ.
Đáp án đúng: C

Một bệnh viện cách khu dân cư 2 km theo đường thẳng nhưng có sông và chỉ một cây cầu; thước đo nào sát thực tế hơn?
A. Thời gian di chuyển qua mạng đường và các điểm vượt sông.
B. Bán kính Euclid từ tâm phường đến cổng bệnh viện hiện tại.
C. Diện tích vòng tròn bán kính 2 km quanh bệnh viện đó.
D. Khoảng cách giữa trung tâm huyện và trung tâm thành phố.
Đáp án đúng: A

Hai cơ sở cách hộ dân như nhau theo đường thẳng nhưng một nằm sau tuyến một chiều; đo tiếp cận cần thêm gì?
A. Chỉ tọa độ hình học của đường mà không xét chiều đi.
B. Số dân hành chính trong vùng nơi cơ sở được đăng ký.
C. Thứ tự tên đường trong dữ liệu GIS của từng quận.
D. Hướng được phép đi và cấu trúc liên thông của mạng đường.
Đáp án đúng: D

Một vùng dân cư nằm gần trạm cứu thương qua đường thẳng, nhưng đường nối bị ngập theo mùa; phân tích cần thay đổi gì?
A. Giữ mạng đường cố định và giải thích ngập là nhiễu giá phòng.
B. Chỉ mở rộng bán kính gần nhất theo đường thẳng cho mọi hộ.
C. Cập nhật khả dụng cạnh đường theo thời điểm rồi tính lại hành trình.
D. Gán tốc độ tối đa cho đoạn ngập để giảm thời gian đi đường.
Đáp án đúng: C

Một khách hàng yêu cầu đo số dân đi bộ được đến trạm y tế trong 15 phút; phương án phù hợp nhất là gì?
A. Tạo vòng tròn 15 km từ tâm trạm vì mốc thời gian là 15.
B. Tạo vùng tiếp cận theo mạng đi bộ và tốc độ phù hợp.
C. Lọc các hộ trong cùng đơn vị xã với trạm y tế được xét.
D. Lấy một bán kính cố định bằng khoảng cách tới điểm xa nhất.
Đáp án đúng: B

Khi so tiếp cận bệnh viện lúc 8h và 22h, dữ liệu nào cần thay đổi để kết quả có nghĩa?
A. Thời gian đi đường và tình trạng dịch vụ theo từng khung giờ.
B. Chỉ tên tuyến đường và số hiệu đơn vị hành chính mỗi đêm.
C. Tổng diện tích vùng bao quanh tất cả bệnh viện trong tỉnh.
D. Số chữ số sau dấu phẩy của kinh độ tại mỗi trạm bệnh viện.
Đáp án đúng: A

Hai nhóm cư dân di chuyển bằng xe buýt và xe máy, cùng xuất phát từ một nơi; đo tiếp cận cần gì?
A. Dùng khoảng cách Euclid giống nhau vì điểm xuất phát không đổi.
B. Chỉ đổi màu các điểm cư dân trong kết quả thống kê đã tính.
C. Áp tốc độ xe máy cho tất cả tuyến xe buýt để so cùng đơn vị.
D. Xét mạng đi và thời gian riêng cho từng phương thức.
Đáp án đúng: D

Khi đo thời gian lái xe, hệ thống bỏ qua cấm rẽ trái ở một giao lộ; hậu quả cần kiểm tra là gì?
A. Mọi hành trình phải dài hơn vì thiếu một quy tắc được lưu trữ.
B. Đường đi tối ưu ảo có thể ngắn hơn tuyến hợp lệ trong thực tế.
C. Tọa độ của tất cả cơ sở gần giao lộ sẽ bị chuyển sang vùng khác.
D. Kết quả chỉ ảnh hưởng phí đường chứ không ảnh hưởng tiếp cận.
Đáp án đúng: B

Trong mô hình tiếp cận, một đoạn đường bị đóng do sửa chữa hai tuần; cách đo trước và sau cần làm gì?
A. Chỉ đổi bán kính từ 2 km sang 3 km cho mọi điểm khởi hành.
B. Xóa đoạn đường khỏi lịch sử mạng để hai kỳ có kết quả giống.
C. Chuyển hộ dân sang xã lân cận theo khoảng cách tâm xã.
D. Chạy hai trạng thái mạng có và không có đoạn đường đang đóng.
Đáp án đúng: D

Một trạm y tế có 10.000 dân trong vùng 15 phút, nhưng chỉ đủ năng lực phục vụ 2.000 người; chỉ số nào cần bổ sung?
A. Tổng số hộ trong vòng tròn 15 km mà không xét năng lực.
B. Khoảng cách ngắn nhất đến trạm bất kể có phục vụ được hay không.
C. Số trạm trong huyện kể cả trạm đã ngừng hoạt động.
D. Năng lực cơ sở so với cầu dân cư trong vùng tiếp cận.
Đáp án đúng: D

Khi bệnh viện gần nhất đang ngừng nhận bệnh nhân, chỉ số tiếp cận cần xử lý thế nào?
A. Loại cơ sở không sẵn sàng hoặc giảm năng lực trong thời đoạn.
B. Giữ cơ sở ở danh sách gần nhất vì vị trí không hề thay đổi.
C. Chuyển toàn bộ dân vùng đó tới bệnh viện xa nhất của tỉnh.
D. Chỉ tính lại khoảng cách địa lý giữa các trung tâm huyện.
Đáp án đúng: A

Muốn kết hợp năng lực bệnh viện và lượng dân trong vùng phục vụ, phương pháp nào phù hợp hơn đếm khoảng cách đơn thuần?
A. Chỉ số số bệnh viện trên số xã mà không xét người có thể tới.
B. Tỷ số cung-cầu theo vùng phục vụ nổi như phương pháp 2SFCA.
C. Trung bình tọa độ bệnh viện so với tọa độ trung tâm tỉnh.
D. Mật độ mạng đường trên toàn tỉnh thay cho cung và cầu dịch vụ.
Đáp án đúng: B

Hai bệnh viện có cùng thời gian đi từ một khu dân cư nhưng số giường khác nhau; đánh giá tiếp cận công bằng cần làm gì?
A. Xét năng lực thực của từng cơ sở bên cạnh thời gian tiếp cận.
B. Coi hai cơ sở tương đương vì cùng thời gian lái xe từ khu đó.
C. Chỉ ghi số cơ sở vì số giường không thuộc chỉ số tiếp cận.
D. Gán toàn bộ nhu cầu cho cơ sở nhỏ hơn để tránh quá tải.
Đáp án đúng: A

Một hộ được geocode tại tâm khu đất lớn, nhưng lối ra đường nằm ở cạnh đối diện; bước xác định điểm xuất phát mạng cần làm gì?
A. Kết nối vị trí đến lối vào mạng đường thực sự có thể sử dụng.
B. Gán thẳng trọng tâm vào nút đường gần nhất theo đường chim bay.
C. Lấy tâm phường làm xuất phát cho mọi hộ trong khu đất rộng.
D. Chỉ đổi tên trường tọa độ rồi chạy lại thuật toán đường đi.
Đáp án đúng: A

Khi phân tích tiếp cận cho dân cư hai bên ranh quận, cơ sở ở quận bên cạnh có thể phục vụ họ; cần chọn phạm vi nào?
A. Chỉ tính cơ sở trong cùng quận vì hộ thuộc đơn vị hành chính đó.
B. Gán bệnh viện theo địa chỉ đăng ký của người dùng từ trước.
C. Bỏ các hộ gần ranh để giảm mức khác biệt giữa hai quận.
D. Tìm trên mạng đường vượt ranh hành chính với cơ sở đủ điều kiện.
Đáp án đúng: D

So phần trăm dân ở trong vùng đi bộ 10 phút theo hai quận, mẫu số nào nên dùng?
A. Dân số hợp lệ của từng quận trên cùng hệ ranh và kỳ đo.
B. Tổng số điểm cơ sở y tế trong từng quận tại kỳ báo cáo.
C. Tổng chiều dài mạng đường trong từng quận cùng thời điểm.
D. Tổng số lượt truy cập nền tảng tìm đường trong mỗi quận.
Đáp án đúng: A

Dùng trọng tâm xã để tính thời gian đến bệnh viện khiến xã miền núi xa xôi trông dễ tiếp cận; nên cải thiện gì?
A. Tăng độ chính xác trọng tâm bằng cách thêm nhiều số thập phân.
B. Chỉ dùng tâm huyện vì nó ổn định hơn tâm xã giữa các kỳ.
C. Loại toàn bộ xã rộng khỏi phân tích để giảm biến thiên.
D. Phân bố điểm xuất phát theo dân cư trong xã thay cho một tâm.
Đáp án đúng: D

Mạng xe buýt có lịch chạy và thời gian chờ; trong bài toán tiếp cận không thể chỉ đo chiều dài đường vì sao?
A. Mọi tuyến xe buýt có cùng tốc độ và không có thời gian chờ.
B. Thời gian tiếp cận gồm cả chờ, đổi tuyến và đi bộ nối chuyến.
C. Chiều dài đường tự bao gồm thời gian chuyển tuyến theo định nghĩa.
D. Chỉ thời gian đi bộ đến trạm đầu quyết định thời gian hành trình.
Đáp án đúng: B

Hai huyện cùng có 30% dân ngoài vùng tiếp cận 20 phút, nhưng huyện A có nhóm dân khó tiếp cận tập trung ở một xã; cần bổ sung gì?
A. Chỉ dùng tỷ lệ cấp huyện vì hai huyện có cùng một giá trị.
B. Coi mọi xã có cùng tỷ lệ vì thuộc huyện cùng mức thiếu tiếp cận.
C. Chỉ so diện tích các huyện thay cho phân bố dân cư thực tế.
D. Phân rã chỉ số theo nhóm dân và vị trí trong vùng lớn.
Đáp án đúng: D

Một vùng có dân số tăng do thay ranh giới, nhưng tỷ lệ tiếp cận dịch vụ giảm; trước khi kết luận cần làm gì?
A. Coi mức giảm là do dịch vụ kém bất kể thay đổi mẫu dân.
B. Loại dân số mới thêm khỏi mẫu mà không cập nhật phạm vi vùng.
C. Cố định ranh hoặc quy đổi dân số và điểm dịch vụ về cơ cấu chung.
D. Dùng số cơ sở của kỳ mới cho cả hai năm, giữ nguyên dân số.
Đáp án đúng: C

Khi muốn xác định hàng xóm không gian theo chung cạnh thay vì chỉ chung điểm góc, loại kề nào phù hợp?
A. Queen contiguity xét đa giác có cạnh hoặc đỉnh chung.
B. Rook contiguity xét đa giác có cạnh chung thực sự.
C. Khoảng cách Euclid xét các tâm nằm trong bán kính bất kỳ.
D. Trọng số theo nghịch đảo khoảng cách từ tâm các vùng.
Đáp án đúng: B

Một đảo không có xã nào chung ranh, ma trận kề vùng theo rook tạo hàng toàn số không; cần xử lý gì?
A. Xác định chính sách cho vùng cô lập và báo số láng giềng bằng không.
B. Tự gán mọi vùng đất liền thành hàng xóm của đảo để đủ số liệu.
C. Xóa đảo khỏi dân số tổng hợp vì không có vùng tiếp giáp.
D. Đặt trọng số tự thân bằng một để tạo láng giềng giả cho đảo.
Đáp án đúng: A

Khi so Moran's I giữa hai thời điểm, một lần dùng kề cạnh và một lần dùng khoảng cách, vấn đề là gì?
A. Hai ma trận luôn cho cùng kết quả vì biến phân bố không đổi.
B. Ma trận trọng số khác khiến kết quả khó so nếu không chuẩn hóa.
C. Chỉ số Moran tự động không còn phụ thuộc trọng số không gian.
D. Có thể cộng hai chỉ số Moran để lấy mức tự tương quan chung.
Đáp án đúng: B

Moran's I dương và có ý nghĩa thống kê đối với tỷ lệ nghèo theo huyện gợi ý điều gì?
A. Mọi huyện nghèo đều tập trung duy nhất ở một điểm địa lý cố định.
B. Tỷ lệ nghèo của huyện này chắc chắn gây ra tỷ lệ nghèo huyện kề.
C. Các huyện giá trị tương tự có xu hướng gần nhau theo ma trận kề.
D. Mỗi huyện nghèo có cùng tỷ lệ với mọi huyện còn lại của cả nước.
Đáp án đúng: C

Khi kiểm định Moran's I bằng hoán vị ngẫu nhiên, cần so giá trị quan sát với dữ liệu nào?
A. Phân phối khoảng cách giữa các cơ sở y tế và điểm dân cư.
B. Phân phối số lượng polygon tạo từ cùng một lớp ranh hành chính.
C. Phân phối diện tích của từng đơn vị vùng trước khi tái chia.
D. Phân phối chỉ số dưới các lần hoán vị nhãn vùng theo giả thuyết không.
Đáp án đúng: D

Local Moran xác định một xã có tỷ lệ cao và hàng xóm cũng cao; nhóm phân tích có thể gắn nhãn gì?
A. Cụm cao-cao nếu kiểm định địa phương hỗ trợ kết luận đó.
B. Điểm ngoại lai cao-thấp bất kể mức của các xã lân cận.
C. Cụm thấp-thấp vì mọi hàng xóm đều có giá trị cao.
D. Không có quan hệ không gian vì chỉ quan sát một xã riêng.
Đáp án đúng: A

Khi kiểm định Local Moran trên hàng trăm xã, báo cáo cụm có ý nghĩa cần lưu ý gì?
A. Chỉ lấy ngưỡng 5% độc lập cho mọi xã mà không kiểm tra.
B. Sai số đa kiểm định và quy tắc điều chỉnh mức ý nghĩa.
C. Tăng số bản đồ xuất ra để bù lại số phép kiểm định lớn.
D. Gộp mọi xã có p-value lớn hơn ngưỡng vào cùng một cụm.
Đáp án đúng: B

Hồi quy tỷ lệ bệnh theo mật độ dân cư có residual vẫn tự tương quan không gian; bước tiếp theo nào hợp lý?
A. Chẩn đoán cấu trúc không gian còn thiếu trước khi suy diễn hệ số.
B. Coi residual tự tương quan là bằng chứng mô hình luôn chính xác.
C. Bỏ kiểm tra residual vì hồi quy đã có biến giải thích rõ ràng.
D. Đổi mọi tỷ lệ thành số tuyệt đối để loại tự tương quan không gian.
Đáp án đúng: A

Khi một vùng lớn bị chia thành nhiều vùng nhỏ, chỉ số tương quan giữa thu nhập và tiếp cận dịch vụ đổi dấu; điều này gợi ý gì?
A. Quan hệ nhân quả đã đảo chiều ở mọi cá nhân trong vùng đó.
B. Hệ tọa độ đã thay đổi nên mọi chỉ số nhân quả bị đảo dấu.
C. Kết quả nhạy với cách chia đơn vị không gian, cần thử MAUP.
D. Sai số vị trí chắc chắn bằng không vì chia vùng nhỏ hơn trước.
Đáp án đúng: C

Một điểm nóng được phát hiện ở cấp phường nhưng biến mất khi gộp lên quận; cách kiểm chứng phù hợp là gì?
A. Chỉ giữ kết quả cấp phường vì nó luôn có độ chính xác cao.
B. Chỉ giữ kết quả cấp quận vì nó luôn chống được biến thiên.
C. Chạy lại trên nhiều thang vùng và báo độ ổn định của cụm.
D. Gán mọi phường của quận điểm nóng cùng mức đo ban đầu.
Đáp án đúng: C

Khi thay đổi ranh vùng làm xuất hiện tương quan mới giữa ô nhiễm và bệnh, nguy cơ suy luận nào cần cảnh giác?
A. Sai số do đơn vị đo hệ mét luôn biến thành độ góc.
B. Ngụy biện sinh thái khi suy từ tổng hợp vùng sang từng cá nhân.
C. Mọi vùng mới có diện tích nhỏ hơn thì tạo quan hệ nhân quả.
D. Trọng số kề nhất thiết bằng nhau sau mỗi lần phân chia vùng.
Đáp án đúng: B

Hai cách phân vùng cho cùng một tập điểm tạo tỷ lệ khu nghèo tiếp cận bệnh viện rất khác; kế hoạch kiểm tra nào phù hợp?
A. Chọn cách chia tạo mức tiếp cận cao nhất để báo cáo chính thức.
B. So độ nhạy của kết quả theo ranh và phân bố cư dân gốc.
C. Lấy trung bình hai tỷ lệ mà không kiểm tra tập dân cư khác nhau.
D. Bỏ toàn bộ điểm ở gần biên cho đến khi hai tỷ lệ bằng nhau.
Đáp án đúng: B

Một bản đồ ranh quận được cập nhật trong khi dữ liệu cơ sở y tế vẫn theo địa chỉ cũ; trước phân tích chênh lệch vùng cần gì?
A. Dùng bảng giá dịch vụ mới để phân biệt ranh hành chính hiện hành.
B. Chỉ đổi nhãn quận của cơ sở mà giữ nguyên số lượng tổng hợp cũ.
C. Chuẩn hóa phiên bản địa giới và gán lại vị trí cơ sở nhất quán.
D. Nhân số cơ sở theo tỷ lệ diện tích mọi quận mới được tạo.
Đáp án đúng: C

Dữ liệu điểm thu thập tập trung dọc đường lớn, thiếu nhiều khu không có đường; dùng mật độ điểm suy ra phân bố dân cư cần kiểm tra gì?
A. Sai số topological giữa tất cả các tuyến đường của tỉnh.
B. Thiên lệch lấy mẫu theo khả năng tiếp cận vị trí thu thập.
C. Thứ tự xuất các điểm theo thời gian ghi nhận dữ liệu.
D. Số chữ số trong mã định danh của thiết bị đo điểm.
Đáp án đúng: B

Một phân tích tìm cụm ô nhiễm không gian rồi diễn giải cụm này là nguyên nhân tỷ lệ bệnh cao; kết luận cần được giới hạn thế nào?
A. Coi tự tương quan dương là bằng chứng trực tiếp của nguyên nhân.
B. Coi mọi vùng tiếp giáp là cùng một nhóm người tiếp xúc độc lập.
C. Phân biệt đồng vị trí thống kê với bằng chứng quan hệ nhân quả.
D. Chỉ dùng vị trí tâm vùng để suy tác động lên từng bệnh nhân.
Đáp án đúng: C

Báo cáo cần so tiếp cận dịch vụ giữa hai vùng sau thay đổi địa giới nhưng chỉ có dữ liệu một phần với tọa độ mờ; điều kiện kiểm chứng tối thiểu là gì?
A. Dùng ranh mới với tọa độ nào cũng được nếu số hộ gần nhau.
B. So trực tiếp số điểm đã nối mà không xét độ phủ hoặc dân số.
C. Coi tất cả điểm ở biên là thuộc cả hai vùng để không mất dữ liệu.
D. Kiểm tra CRS, độ bất định vị trí và chuyển đổi ranh trước khi so.
Đáp án đúng: D
