Một đơn đặt trên website có ba dòng sản phẩm, trong đó hai dòng được giao từ cửa hàng A và một dòng từ kho trung tâm; báo cáo đang gán toàn bộ doanh số cho kho trung tâm vì chỉ lưu địa điểm thực hiện ở cấp đơn.
Khách thanh toán ở ứng dụng và nhận hàng tại cửa hàng B, nhưng nhân viên cửa hàng ghi thêm một giao dịch khi quét mã nhận; số đơn hàng và doanh thu của hai kênh cùng tăng dù khách chỉ mua một lần.
Dòng đơn bán từ cửa hàng C được khách trả tại cửa hàng D sau 12 ngày; báo cáo doanh số thuần đang trừ khoản hoàn vào cửa hàng nhận trả thay vì truy về điểm bán gốc.
Một giỏ trực tuyến được chia thành hai đơn thực hiện từ hai địa điểm do thiếu hàng; báo cáo số giỏ chuyển đổi tính hai lượt mua và khiến giá trị đơn hàng trung bình giảm bất thường.
Dòng sản phẩm áo cỡ M được đặt qua ứng dụng, lấy từ kho chi nhánh và đổi sang cỡ L tại cửa hàng khác; ba hệ thống đang dùng mã giao dịch riêng nên không xác định được lượng bán thực còn giữ.
Báo cáo bán lẻ ghi doanh thu theo mã cửa hàng phát hành hóa đơn, trong khi hệ thống thương mại điện tử ghi theo cửa hàng chuẩn bị hàng; nhóm phân tích không đối chiếu được doanh thu đa kênh theo điểm bán.
Một cửa hàng đóng vai trò điểm nhận hàng của các đơn đặt trực tuyến cho khách ở khu vực lân cận, nhưng bảng năng suất bán hàng của cửa hàng tính mọi lượt nhận như một đơn bán mới.
Dữ liệu POS lưu các dòng đơn theo mã sản phẩm tại thời điểm bán, còn hệ thống trả hàng lưu mã hàng thay thế sau khi đổi mẫu; tỷ lệ hoàn trả theo SKU có nhiều dòng bán không tìm được giao dịch gốc.
Hai sản phẩm có cùng mã hiển thị trên website nhưng khác mã biến thể màu trong POS; bảng xếp hạng sản phẩm bán chạy cộng cả hai rồi bỏ mất thông tin màu đang hết hàng.
Một combo gồm áo và quần được bán dưới một SKU bộ, trong khi kho xuất và ghi nhận hoàn trả theo hai SKU thành phần; báo cáo lãi theo mặt hàng không thể đối chiếu số lượng và giá vốn.
Cửa hàng bán chai nước theo thùng 24 chai, còn website bán lẻ từng chai với mã quy đổi khác; so sánh sức bán theo đơn vị đã khiến kênh cửa hàng có sản lượng lớn gấp nhiều lần dù số chai tương đương.
Bảng doanh thu theo ngày ghi một đơn thanh toán lúc 23:55 ở Việt Nam, còn dữ liệu nền tảng trực tuyến dùng mốc UTC; báo cáo khuyến mãi cuối tháng bị lệch kỳ ở hai hệ thống.
Một đơn đặt trực tuyến được tạo ngày 29/09, xuất hàng ngày 01/10 và khách nhận ngày 03/10; nhóm báo cáo bán hàng chưa thống nhất thời điểm nhận doanh số khi so sánh hai kênh.
Doanh nghiệp bán phiếu quà tặng 500.000 đồng rồi khách dùng phiếu để mua hai mặt hàng sau một tháng; báo cáo tổng doanh thu đang cộng cả tiền bán phiếu lẫn giá trị hàng mua.
Dữ liệu đơn hàng có một dòng quà tặng giá 0 đồng đi kèm chương trình quảng bá; chỉ số số đơn vị bán được tăng nhưng tỷ lệ doanh thu trên đơn vị giảm khi nhóm phân tích gộp hàng tặng với hàng bán.
Khi khách trả một trong ba dòng hàng đã mua bằng mã giảm giá cho cả giỏ, báo cáo hoàn tiền phân bổ toàn bộ ưu đãi vào dòng được trả; lợi nhuận từng sản phẩm đang có giá trị âm bất thường.
Một mặt hàng có giá niêm yết 300.000 đồng, khuyến mãi tại quầy 20.000 đồng và mã hội viên thêm 15.000 đồng; báo cáo theo kênh chỉ lưu tổng giảm giá nên không xác định được hiệu quả từng ưu đãi.
Khách mua giỏ hàng trị giá 1,2 triệu đồng để đủ mức miễn phí giao hàng nhưng sau đó hoàn trả 500.000 đồng; phân tích chi phí hỗ trợ bán đang chưa đối chiếu được ngưỡng ưu đãi và doanh số giữ lại.
Chương trình mua hai tặng một áp dụng riêng cho nước giặt, nhưng hệ thống bán ghi ba đơn vị ở cùng giá sau phân bổ; báo cáo doanh thu đơn vị và tỷ lệ bán hàng tặng giữa hai kênh không thống nhất.
Một mã khuyến mãi áp dụng cho giỏ có cả thực phẩm và mỹ phẩm, nhưng quy định chỉ cho nhóm mỹ phẩm; dữ liệu báo cáo không chỉ ra phần giá trị bị giảm ở các dòng hàng không đủ điều kiện.
Cửa hàng E đạt doanh số tuần tăng 25% sau khi phát phiếu giảm giá, nhưng cùng kỳ có đợt khai trương trung tâm thương mại kế bên; đội tiếp thị chưa có nhóm so sánh phù hợp để đánh giá phần tăng thêm.
Chương trình giảm giá cho khách mới làm số đơn trực tuyến tăng mạnh, nhưng nhiều khách vốn mua tại cửa hàng chuyển sang ứng dụng để dùng ưu đãi; báo cáo chỉ thể hiện doanh số tăng ở kênh trực tuyến.
Một thương hiệu chạy khuyến mãi cuối tuần ở cửa hàng A và website, khách đặt online rồi nhận tại cửa hàng A; tổng doanh thu cộng từ hai bộ phận đang được dùng để đánh giá chiến dịch chung.
Sản phẩm bán chạy tăng số đơn trong đợt tặng quà kèm theo, nhưng nhóm tài chính ghi giá vốn hàng tặng vào chi phí tiếp thị riêng; báo cáo biên đóng góp của sản phẩm không phản ánh đủ chi phí biến đổi.
Mã giảm giá dành cho hội viên chỉ áp dụng trước 20:00 ngày cuối chiến dịch, nhưng POS và website sử dụng múi giờ chốt khác nhau; khoản giảm giá theo ngày hiệu lực đang không khớp khi đối soát.
Một chương trình giảm giá theo bậc giá trị giỏ được triển khai trong tháng, nhưng giỏ đã qua ngưỡng 700.000 đồng có nhiều dòng trả sau chiến dịch; phân tích khuyến mãi chưa xác định phần doanh thu ròng gắn với bậc ưu đãi.
Một sản phẩm được giảm giá 30% ở kênh trực tuyến còn cửa hàng giữ giá thường, khách mua trực tuyến tại quầy của cửa hàng; bảng doanh số điểm bán không phân biệt ảnh hưởng giá và chuyển kênh.
Khách hủy phần sản phẩm hết hàng sau khi đã nhận phần còn lại của giỏ; báo cáo phân tích sức bán dựa trên số lượng đặt và tính cả nhu cầu chưa được đáp ứng thành hàng đã bán.
Một dòng sản phẩm bị giao thiếu so với lượng đặt, nhưng bảng sức bán đang dùng lượng đặt ở cấp đơn thay cho lượng thực bán; báo cáo tỷ lệ hoàn thành nhu cầu theo SKU bị thổi phồng.
Cửa hàng F hết cà phê hạt 250 g trong sáu ngày, khách chuyển sang gói 500 g; báo cáo sức bán cho rằng nhu cầu gói lớn tăng tự nhiên mà chưa xét gián đoạn tồn kho gói nhỏ.
Website hết màu đen của tai nghe nhưng đề xuất màu trắng cùng mẫu; số giỏ chuyển đổi vẫn giữ mức cũ trong khi nhu cầu theo biến thể và tỷ lệ chọn hàng thay thế biến động mạnh.
Một chi nhánh thiếu sữa không đường, khách mua sữa có đường cùng nhãn; phân tích doanh số theo ngành hàng không phân biệt thay thế trong cùng thương hiệu với tăng nhu cầu thực.
Sản phẩm nhập khẩu A vắng hàng hai tuần và hàng nội địa B tăng bán, nhưng B vẫn tăng nhẹ sau khi A có hàng lại; nhóm danh mục cần phân biệt doanh số thay thế tạm thời và thay đổi sở thích dài hạn.
Khách bỏ giỏ sau khi thấy mặt hàng chính hết tồn tại địa điểm giao, rồi mua mặt hàng khác tại cửa hàng gần nhà; dữ liệu hai kênh chưa liên kết hành vi thay thế ở cấp người mua.
Giỏ trực tuyến có 12 món nhưng chỉ 9 món được thực hiện vì thiếu tồn ở kho chọn; bảng phân tích giỏ đang so số món đặt với doanh thu thực thu như hai đại lượng cùng thời điểm.
Một SKU có tỷ lệ được thêm vào giỏ cao nhưng doanh số thấp hơn các SKU tương tự; trang sản phẩm chỉ hiển thị có hàng trong khi địa điểm thực hiện của đa số khách không còn tồn.
Cửa hàng G có tỷ lệ bán kèm pin với đồ chơi giảm, song năm nay nhiều mẫu đồ chơi đã tích hợp pin sẵn; báo cáo giỏ hàng chưa xét thay đổi cơ cấu và yêu cầu phụ kiện.
Khách mua mỹ phẩm và dụng cụ trang điểm trong cùng giỏ, nhưng đơn bị chia thành hai lần thanh toán do trục trặc kết nối; phép phân tích sản phẩm thường mua cùng nhau coi đây là hai giỏ độc lập.
Cùng một sản phẩm có hai mã SKU trước và sau khi đổi bao bì, các đơn năm trước dùng mã cũ còn năm nay dùng mã mới; biểu đồ tăng trưởng theo SKU cho thấy một mặt hàng mới đột ngột bùng nổ.
Một cửa hàng tăng số đơn nhưng giảm giá trị giỏ trung bình vì thêm quầy sản phẩm giá thấp; đội quản lý đang kết luận khách giảm chi tiêu mà chưa đối chiếu thay đổi danh mục hàng bán.
Hai chi nhánh có cùng tổng doanh thu nhưng một chi nhánh bán nhiều đơn giá thấp, chi nhánh kia ít đơn giá cao; xếp hạng sức bán đang chỉ dùng tổng doanh thu làm tiêu chí.
Một đợt tiếp thị làm số lượng sản phẩm trên mỗi giỏ tăng nhưng tỷ lệ lợi nhuận giảm vì khách thêm chủ yếu hàng khuyến mãi; nhóm phân tích chỉ báo chỉ số số món mỗi giỏ.
Hàng có biên lợi nhuận gộp cao nhưng thường đi kèm đơn hàng được miễn phí vận chuyển; báo cáo lãi theo giỏ chưa kết nối chi phí giao hàng với các dòng sản phẩm phát sinh.
Khách đặt từ điện thoại ở tỉnh A nhưng chọn nhận tại cửa hàng thuộc tỉnh B, còn đơn đổi trả phát sinh tại tỉnh C; phân tích hiệu quả theo địa bàn đang dùng tỉnh người mua cho cả bán, thực hiện và trả.
Bộ phận phân tích so sánh cửa hàng H hoạt động đủ 12 tháng với cửa hàng I mới mở 4 tháng; kết luận H tăng chậm hơn mà chưa xác định tập cửa hàng cùng điều kiện vận hành.
Chuỗi có một cửa hàng đóng cửa để sửa chữa trong 30 ngày và mở lại giữa kỳ; báo cáo tăng trưởng cùng cửa hàng vẫn dùng đầy đủ doanh thu hai năm để xếp hạng chi nhánh.
Một cửa hàng chuyển từ diện tích bán 120 m² lên 300 m² sau cải tạo, trong khi cửa hàng đối chứng giữ nguyên; so sánh doanh số trên cửa hàng không phản ánh chênh lệch năng lực mặt bằng.
Cửa hàng J mở tất cả ngày trong tháng, còn cửa hàng K đóng mỗi Chủ nhật; bảng doanh số bình quân theo tháng dùng cùng mẫu số 30 ngày và cho kết luận sai về hiệu suất bán.
Trong mùa mưa, ba cửa hàng khu du lịch giảm doanh thu do lượng khách vãng lai sụt, còn các cửa hàng khu dân cư giữ ổn định; nhóm phân tích chưa tách đặc điểm vị trí khi chọn cửa hàng đối chứng.
Cửa hàng L chuyển mô hình từ bán tại quầy sang kết hợp nhận đơn trực tuyến giữa năm; doanh thu tại POS giảm dù tổng đơn thực hiện tại địa điểm tăng và tập cửa hàng so sánh chưa điều chỉnh.
Một nhóm cửa hàng mới triển khai tự thanh toán nhưng đồng thời tuyển thêm nhân viên tư vấn; phân tích hiệu quả thay đổi trải nghiệm đang dùng mọi cửa hàng chưa triển khai làm nhóm đối chứng.
Doanh số cùng cửa hàng tăng sau khai trương khu dân cư mới, nhưng cửa hàng đối chứng nằm ở khu vực dân số giảm; nhóm phân tích đang quy toàn bộ chênh lệch cho chiến dịch trưng bày.
Báo cáo tăng trưởng theo cửa hàng trộn cửa hàng nhượng quyền và cửa hàng công ty, trong khi chính sách giá và thời gian mở cửa khác nhau; tỷ lệ so sánh cần làm rõ khả năng tương đồng của tập.
Tại cửa hàng M, số hóa đơn giảm 10% sau khi ứng dụng mua trước nhận sau ra mắt, nhưng số đơn giao từ cửa hàng tăng 18%; nhóm điều hành chưa phân biệt doanh số dịch chuyển giữa kênh và mất doanh số.
Khách xem sản phẩm tại cửa hàng rồi mua trên website có giao từ kho trung tâm, nhưng báo cáo quy toàn bộ doanh thu cho website; phân tích ảnh hưởng điểm tiếp xúc tại cửa hàng và nơi thực hiện đang bị lẫn.
Một chuỗi triển khai ưu đãi riêng trên ứng dụng ở bán kính quanh cửa hàng N, doanh số ứng dụng tăng 35% và doanh số quầy giảm 22%; đội tiếp thị ghi cả phần tăng ứng dụng là doanh thu mới.
Đơn mua trực tuyến chọn nhận tại cửa hàng O được ghi như đơn online trong báo cáo kênh và như doanh thu cửa hàng trong báo cáo quản lý điểm; hai báo cáo không có quy tắc cộng gộp rõ ràng.
Khách thường mua tại cửa hàng P nay mua trên sàn thương mại điện tử do mã giảm giá, rồi trả hàng tại cửa hàng P; phân tích lợi nhuận theo kênh đang gán doanh thu, phí và hoàn tiền cho ba đơn vị khác nhau.
Chương trình giới thiệu sản phẩm trên mạng xã hội dẫn người mua đến cả website và quầy bán; tổng số đơn hai kênh tăng nhưng khách chuyển từ mua offline sang online chưa được nhận diện trong báo cáo tăng thêm.
Mặt hàng đồ gia dụng hết ở kho online nên website gợi ý khách đến cửa hàng còn tồn; doanh số online giảm nhưng doanh số hệ thống không đổi, trong khi nhóm kênh đang đánh giá chương trình bán hàng thất bại.
Một khách đặt hàng qua website, đổi sản phẩm tại cửa hàng và dùng phần chênh lệch mua thêm phụ kiện; báo cáo tỷ lệ bán kèm và doanh số thuần không liên kết giao dịch đổi trả với giỏ bán bổ sung.
Cửa hàng Q nhận nhiều hàng trả từ các đơn bán online của khu vực khác, khiến KPI tỷ lệ hoàn trả của cửa hàng tăng dù số sản phẩm cửa hàng Q bán ra không thay đổi.
Một đơn bán tháng 1 trị giá 2 triệu đồng được khách trả toàn bộ tháng 3; báo cáo lợi nhuận tháng 1 chưa điều chỉnh doanh thu giữ lại, còn tháng 3 có doanh số âm khó so sánh với cửa hàng khác.
Một dòng hàng bán ngày 28/06 được đổi trả ngày 05/08 sau khi kết thúc chương trình thưởng tháng 6; bảng KPI khuyến mãi không nhất quán giữa kỳ bán và kỳ nhận trả.
Chính sách giả lập của chuỗi Hồng Hà cho phép hoàn trả trong 30 ngày từ khi nhận hàng, nhưng báo cáo tỷ lệ hoàn của các đơn bán tuần gần nhất đang so trực tiếp với nhóm đơn đã đủ 30 ngày theo dõi.
Báo cáo tỷ lệ trả hàng của cửa hàng R chỉ dùng hàng trả nhận trong tháng chia cho hàng bán cùng tháng; kỳ bán cao điểm tháng trước tạo lượng hàng trả lớn làm tỷ lệ tháng hiện tại vượt 100%.
Một sản phẩm được bán với giá khuyến mãi trong tháng 4 và hoàn tiền theo giá sau chiết khấu tháng 5, nhưng bảng tính lợi nhuận lại lấy giá niêm yết hiện tại để ghi khoản giảm.
Khách trả một trong hai sản phẩm của bộ đôi được giảm 15% theo giỏ, nhưng hệ thống hoàn tiền theo giá bán lẻ từng sản phẩm; biên lợi nhuận sau hoàn trả của đơn bị lệch so với số tiền thực thu.
Một dòng đơn đặt online được ghi điểm bán là chi nhánh S, giao từ kho T và nhận trả tại điểm U với phí vận chuyển hai chiều; báo cáo biên đóng góp đang phân bổ toàn bộ phí về nơi nhận trả U.
Doanh nghiệp ghi doanh thu thuần khi bán, nhưng phí thanh toán và phí giao hàng đối soát sau một tuần; báo cáo biên đóng góp theo ngày bán chưa có chi phí biến đổi tương ứng.
Một đơn bán 900.000 đồng có giá vốn 590.000 đồng, giảm giá 90.000 đồng và chi phí giao cùng xử lý 55.000 đồng; dashboard đang hiển thị 310.000 đồng lãi đóng góp vì chỉ trừ giá vốn.
Nhóm tài chính báo lợi nhuận gộp tốt trên sản phẩm chăm sóc cá nhân, còn đội kênh online báo biên đóng góp âm do phí nền tảng và khuyến mãi; hai bộ phận đang so số liệu theo định nghĩa chi phí khác nhau.
Một cửa hàng hoàn 40% lượng hàng của các đơn mua dịp lễ nhưng hoàn trả đến muộn sau 45 ngày; bảng đánh giá hiệu quả khuyến mãi chỉ chốt doanh số ngày bán nên lợi nhuận thực giữ lại bị thổi phồng.
Phí xử lý trả hàng phát sinh tại kho nhận trả, nhưng một bộ phận ghi chi phí vào tháng nhận trả còn bộ phận khác phân bổ về kỳ bán gốc; chênh lệch biên đóng góp theo tháng chưa được giải thích.
Một SKU có 600 đơn vị bán tháng 7, 80 đơn vị được trả tháng 8 và 20 đơn vị trả tháng 9; báo cáo lợi nhuận tháng 7 chưa phân biệt hiệu quả ghi theo kỳ bán với dòng tiền hoàn trong hai kỳ sau.
Khách đổi sản phẩm lỗi sang sản phẩm mới cùng giá trong tháng sau, hệ thống ghi một lượt trả và một lượt bán; bảng phân tích sức bán tháng mới tăng dù không có nhu cầu mua bổ sung.
Kho nhận sản phẩm trả lại dưới dạng không thể bán tiếp, nhưng báo cáo hoàn trả chỉ trừ doanh thu và hoàn nhập toàn bộ giá vốn; biên đóng góp sau trả chưa phản ánh mất giá trị hàng.
Một sản phẩm trả lại còn bán được và được bán lần thứ hai, nhưng nhóm phân tích đang cộng giá vốn hai lần vào chi phí của lô hàng ban đầu; lợi nhuận theo SKU không khớp số vật lý.
Tỷ lệ trả hàng của áo khoác cao ở kênh online, nhưng nhiều đơn online được nhận tại cửa hàng và khách thử tại chỗ; phân tích lý do trả chưa liên kết kênh mua với điểm giao và quy trình thử hàng.
Báo cáo doanh số sản phẩm mới tăng 80% nhưng chỉ gồm các cửa hàng có tồn liên tục, trong khi các cửa hàng thiếu hàng bị loại sau khi xem kết quả; nhóm quản lý chưa đánh giá sai lệch do cách chọn mẫu cửa hàng.
Doanh thu nhãn hàng riêng tăng sau chương trình khuyến mãi đồng thời doanh thu nhãn quốc tế giảm gần bằng phần tăng đó; báo cáo ngành hàng chưa nhận diện khả năng chuyển sang sản phẩm thay thế.
Một chi nhánh chuyển lịch bán hàng sang livestream nhưng sản phẩm vẫn giao từ cửa hàng như trước; hệ thống ghi thêm kênh livestream và báo số cửa hàng mất thị phần nội bộ dù tổng doanh thu địa điểm không đổi.
Báo cáo hiệu quả mùa lễ tổng hợp doanh số thẻ quà tặng, hàng được nhận đổi thẻ, hàng hoàn trả trễ và đơn chuyển kênh, khiến doanh thu thực giữ lại không thể đối chiếu với biên đóng góp theo kỳ bán.
