Bạn phân định vai trò của khách hàng, đơn vị bán hàng, cổng thanh toán và bên xử lý thanh toán trong từng bước của vòng đời giao dịch như thế nào?
Bạn tách trạng thái đơn hàng khỏi trạng thái thanh toán như thế nào khi khách hàng có thể thử trả tiền nhiều lần?
Bạn mô hình hóa quan hệ giữa một mã đơn hàng, nhiều lần thử thanh toán và các mã giao dịch do bên xử lý trả về ra sao?
Bạn phân biệt mã đơn hàng, mã giao dịch và mã hoàn tiền khi truy vết một yêu cầu hoàn trả như thế nào?
Bạn xác định các mã định danh cần truyền qua yêu cầu, phản hồi và thông báo bất đồng bộ để ghép đúng lần thử thanh toán ra sao?
Bạn định nghĩa các trạng thái khởi tạo, đang xử lý, được cấp phép, đã thu tiền, thất bại và hủy ở cấp giao dịch như thế nào?
Bạn quy định nguồn dữ liệu có thẩm quyền xác nhận trạng thái đơn hàng và trạng thái giao dịch thanh toán theo từng giai đoạn ra sao?
Bạn xác định những chuyển trạng thái nào được phép và những chuyển trạng thái nào phải bị chặn trong vòng đời thanh toán?
Khi khách hàng đổi phương thức thanh toán sau lần thử thất bại, bạn bảo toàn lịch sử và số tiền phải thu của đơn hàng như thế nào?
Bạn xác định số tiền, tiền tệ, người nhận và mã tham chiếu cần được kiểm chứng trước khi tạo yêu cầu thanh toán ra sao?
Với phương thức cho phép cấp phép trước rồi thu tiền sau, bạn phân biệt ý nghĩa và thời điểm của hai nghiệp vụ đó như thế nào?
Khi yêu cầu cấp phép được chấp nhận nhưng thu tiền chưa thực hiện, hệ thống bán hàng nên thể hiện trạng thái nào và vì sao?
Bạn xử lý trường hợp cấp phép hết hiệu lực trước khi đơn vị bán hàng yêu cầu thu tiền như thế nào?
Khi đơn hàng chỉ được giao một phần, bạn xác định điều kiện và giới hạn số tiền thu từng phần như thế nào?
Bạn ngăn tổng tiền của nhiều lần thu trên cùng khoản cấp phép vượt quá số tiền được phép thu bằng cách nào?
Bạn phân biệt hủy khoản cấp phép chưa thu tiền với hoàn trả khoản đã thu tiền trong luồng xử lý như thế nào?
Khi đơn hàng bị hủy trước bước thu tiền, bạn mô tả trạng thái cần cập nhật ở đơn vị bán hàng và bên xử lý thanh toán ra sao?
Khi đơn hàng bị hủy sau khi đã thu tiền, bạn xác định quy trình hoàn trả và trách nhiệm mỗi bên như thế nào?
Nếu yêu cầu thanh toán hết thời gian chờ nhưng bên xử lý chưa trả kết quả, bạn quyết định giữ trạng thái chưa xác định và tra cứu lại bằng cách nào?
Khi phản hồi cấp phép thành công đến muộn sau một lần thử bị đánh dấu quá hạn, bạn quyết định kết quả cuối cùng dựa trên bằng chứng nào?
Khi hai thông báo về cùng mã giao dịch đến sai thứ tự, bạn áp dụng quy tắc chuyển trạng thái để tránh quay lùi trạng thái ra sao?
Bạn phát hiện và bỏ qua tác động nghiệp vụ của thông báo thanh toán được gửi trùng mà vẫn giữ nhật ký tiếp nhận như thế nào?
Bạn sử dụng khóa chống xử lý lặp ở yêu cầu tạo giao dịch và ở thông báo kết quả theo các phạm vi khác nhau ra sao?
Khi khách hàng nhấn thanh toán lại trong lúc lần thử trước chưa có kết quả, bạn thiết kế cách kiểm soát rủi ro thu tiền hai lần như thế nào?
Nếu hai lần thử của một đơn hàng đều được báo thu tiền thành công, bạn xác định giao dịch cần giữ và xử lý khoản thu thừa ra sao?
Bạn xử lý thông báo thành công đến sau khi đơn hàng đã đóng hoặc hủy để không ghi nhận sai doanh thu như thế nào?
Khi thông báo kết quả bị thất lạc, bạn đối chiếu kết quả tra cứu giao dịch với lịch sử thông báo và trạng thái đơn hàng bằng cách nào?
Bạn xác định thời hạn chờ, chu kỳ tra cứu và điều kiện chuyển xử lý thủ công cho giao dịch chưa rõ kết quả như thế nào?
Ở điểm giao tiếp cấp phép với ngân hàng thông qua bên xử lý, bạn cần nhận những thông tin nào để kết luận thành công, từ chối hoặc chưa xác định?
Bạn phân biệt giao dịch bị từ chối thật với giao dịch lỗi truyền thông để quyết định có cho khách hàng thử lại như thế nào?
Khi có nhiều yêu cầu thanh toán cùng một giá trị, bạn phân biệt giao dịch hợp lệ khác nhau với yêu cầu gửi lặp bằng những thuộc tính nào?
Bạn xác định điều kiện cho phép hoàn tiền từng phần dựa trên số tiền đã thu và các khoản đã hoàn trước đó như thế nào?
Với một giao dịch đã thu tiền và hai lần hoàn tiền từng phần, bạn tính số tiền còn có thể hoàn ở lần tiếp theo bằng cách nào?
Bạn gắn từng mã hoàn tiền với mã giao dịch gốc, mã đơn hàng và thời điểm xử lý để đối chiếu lịch sử ra sao?
Khi một yêu cầu hoàn tiền được gửi trùng, bạn ngăn tạo hai khoản hoàn mà vẫn trả được kết quả nhất quán cho bên gọi như thế nào?
Bạn xử lý trạng thái hoàn tiền đang chờ, thành công, thất bại hoặc không rõ kết quả giữa đơn vị bán hàng và bên xử lý ra sao?
Khi thông báo hoàn tiền thành công đến muộn sau khi nhân viên đã yêu cầu thử lại, bạn tránh ghi nhận hoàn trùng bằng cách nào?
Bạn đặc tả cách kiểm soát tổng tiền hoàn trên nhiều mã hoàn tiền để không vượt tổng tiền thực thu được hoàn trả ra sao?
Khi đơn hàng có nhiều lần thử và chỉ một giao dịch được thu tiền thành công, bạn xác định đúng nguồn giao dịch để hoàn như thế nào?
Bạn phân biệt yêu cầu hủy hoàn tiền chưa xử lý với trường hợp khoản hoàn đã hoàn tất và không thể đảo lại ra sao?
Khi khách hàng mở tranh chấp đối với một khoản đã thanh toán, bạn liên kết hồ sơ tranh chấp với giao dịch và đơn hàng bằng cách nào?
Bạn xác định trách nhiệm cung cấp chứng cứ, thời hạn phản hồi và bên quyết định trong từng bước xử lý tranh chấp ra sao?
Khi một khoản hoàn tiền được chấp nhận trong lúc tranh chấp đang mở, bạn kiểm soát nguy cơ khách hàng nhận bù hai lần như thế nào?
Bạn quản lý các trạng thái yêu cầu cung cấp thông tin, phản hồi chứng cứ, kết quả tranh chấp và điều chỉnh tiền tương ứng như thế nào?
Khi khoản tiền bị thu hồi do tranh chấp, bạn phản ánh ảnh hưởng lên công nợ với đơn vị bán hàng và lịch sử giao dịch ra sao?
Bạn mô tả dữ liệu tối thiểu cần đối soát giữa đơn hàng, lần thử thanh toán, giao dịch, hoàn tiền và tranh chấp như thế nào?
Bạn lựa chọn khóa đối soát nào khi bên xử lý sử dụng mã giao dịch riêng còn đơn vị bán hàng dùng mã đơn hàng nội bộ?
Bạn phát hiện giao dịch đã thu tiền nhưng thiếu trong báo cáo đối soát, hoặc có trên báo cáo nhưng thiếu trong hệ thống bán hàng ra sao?
Bạn phân biệt khoản đã cấp phép, đã thu tiền, đã hoàn, bị tranh chấp và đã quyết toán khi tổng hợp số tiền đối soát như thế nào?
Bạn xác định thời điểm chốt ngày giao dịch và múi giờ áp dụng để tránh chênh lệch khi hai bên xuất báo cáo khác kỳ ra sao?
Khi báo cáo đối soát có dòng bị gửi trùng hoặc thiếu, bạn nhận biết bằng mã tham chiếu và dữ liệu phiên bản báo cáo thế nào?
Bạn giải thích chênh lệch giữa số tiền giao dịch gộp và số tiền quyết toán thực nhận qua phí xử lý, hoàn tiền và điều chỉnh như thế nào?
Khi số tiền quyết toán từ bên xử lý lệch với sổ của đơn vị bán hàng, bạn xây dựng các bước khoanh vùng nguyên nhân theo giao dịch ra sao?
Bạn đối chiếu số tiền quyết toán theo từng đợt với dòng tiền được chuyển qua điểm giao tiếp ngân hàng mà không giả định nghiệp vụ nội bộ ngân hàng như thế nào?
Bạn xử lý một khoản thu tiền thuộc kỳ trước nhưng chỉ được đưa vào kỳ quyết toán sau để tránh ghi nhận thiếu hoặc trùng ra sao?
Khi hoàn tiền được thực hiện sau kỳ quyết toán ban đầu, bạn xác định khoản bù trừ ở kỳ tiếp theo và dấu vết kế toán như thế nào?
Bạn phân loại sai lệch do phí, tỷ giá, làm tròn, thời điểm ghi nhận hoặc thiếu giao dịch để giao đúng bên xử lý như thế nào?
Bạn xác định ngưỡng sai lệch cho phép, người chịu trách nhiệm và hạn giải quyết các khoản đối soát chưa khớp ra sao?
Bạn thiết kế tiêu chí nghiệm thu nào để xác nhận phản hồi đến muộn không làm thay đổi sai trạng thái giao dịch hoặc đơn hàng?
Bạn thiết kế tiêu chí nghiệm thu nào để chứng minh thông báo gửi trùng không phát sinh thêm lần thu hay hoàn tiền?
Bạn thiết kế bộ tình huống nghiệm thu nào cho hoàn tiền từng phần, hoàn thất bại và hai yêu cầu hoàn trùng mã tham chiếu?
Bạn kiểm chứng bằng những bằng chứng nào rằng tổng tiền thu, tiền hoàn và khoản quyết toán của một đơn hàng được đối soát nhất quán?
Bạn xác định chỉ số theo dõi thời gian chờ kết quả, tỷ lệ giao dịch cần tra cứu lại và số sai lệch quyết toán chưa xử lý ra sao?
Khi phát sinh sự cố giữa các bên xử lý thanh toán, bạn lập tuyến phối hợp và điều kiện đóng sự cố dựa trên trạng thái giao dịch nào?
