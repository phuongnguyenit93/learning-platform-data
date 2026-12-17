# Định nghĩa công thức, đơn vị, phân đoạn và tần suất đo

Hai báo cáo cùng mang tên “thời gian chờ” có thể đưa ra hai con số khác nhau mà không có lỗi tính toán: một báo cáo tính từ lúc gửi phiếu đến khi hoàn tất, báo cáo kia tính từ phân công đến khi bắt đầu xem xét. Một bảng nhóm theo đơn vị hiện tại, bảng khác theo đơn vị lúc gửi. Nếu không định nghĩa các thành phần này, nhóm rất dễ thảo luận về những đại lượng khác nhau như thể chúng là cùng một chỉ số.

BA cần làm rõ **công thức, đơn vị, đối tượng đếm, phân đoạn và lịch đo** trước khi dùng số liệu để nghiệm thu hoặc quyết định kinh doanh. Định nghĩa tốt cho phép người khác tính lại, nhận ra phần chưa có bằng chứng và biết một con số được dùng để trả lời câu hỏi nào.

Bài học thuộc chương **Chỉ số và đo lường** của BUSINESS_ANALYSIS, kết nối quy trình, quy tắc nghiệp vụ, đặc tả, đối soát và đánh giá sau thay đổi. Các mã chỉ số, cấu trúc dữ liệu, lịch xử lý và số liệu bổ sung dưới đây đều là **giả lập phục vụ học tập**. Không có dữ liệu tổ chức thật được truy vấn, một mục tiêu thật được phê duyệt hoặc một báo cáo thật được công bố.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Định nghĩa chỉ số bằng câu hỏi nghiệp vụ, đối tượng, tập dữ liệu và công thức có thể tính lại.
- Chọn đơn vị phù hợp và phân biệt tỷ lệ, phần trăm, điểm phần trăm với thay đổi tương đối.
- Xác định cách tổng hợp mà không lấy trung bình các tỷ lệ hoặc trung bình nhóm sai trọng số.
- Thiết kế phân đoạn có ý nghĩa, có mốc gắn nhóm và không làm trùng đối tượng.
- Phân biệt cửa sổ đo, thời điểm chốt, lịch thu thập, lịch cập nhật và lịch ra quyết định.
- Quản lý dữ liệu thiếu, bản ghi trùng, sự kiện đến muộn và phiên bản định nghĩa.
- Bàn giao hồ sơ cho người thu dữ liệu, tính, kiểm chứng và sử dụng chỉ số.

## 2. Bắt đầu bằng câu hỏi và đối tượng đo

Một định nghĩa nên bắt đầu bằng câu hỏi mà số liệu cần hỗ trợ, không chỉ tên trường đang có. “Có cột ngày cập nhật nên lấy cột đó để tính chờ” là lựa chọn dữ liệu trước khi xác nhận nghĩa nghiệp vụ.

| Câu hỏi | Đối tượng và đại lượng cần làm rõ |
|---|---|
| Phiếu đủ điều kiện phải chờ bao lâu trước khi thực sự được xem xét? | Phiếu, mốc phân công ban đầu, mốc bắt đầu xem xét, nhóm chưa bắt đầu và dữ liệu thiếu |
| Có bao nhiêu phiếu đi sai cấp lần đầu? | Mã phiếu đủ điều kiện đã phân công lần đầu, cấp kỳ vọng, cấp ban đầu |
| Đơn vị nào có nhiều phiếu đang chờ hơn? | Đơn vị được gắn theo mốc nào, số/tỷ lệ pending và tuổi chờ tại cùng điểm chốt |
| Bằng chứng thời gian bao phủ đến đâu? | Phiếu được xác nhận đã bắt đầu, số có đủ mốc hợp lệ và nguồn xác nhận |
| Khi nào phải điều chỉnh công việc? | Người nhận số liệu, chu kỳ quyết định, ngưỡng/căn cứ và hành động thuộc quyền |

Đối tượng đếm có thể là phiếu, sự kiện, ý định giao dịch, lần gọi API hoặc người dùng. Một phiếu có nhiều sự kiện và một sự kiện có thể được nhận lại. Không thay số phiếu bằng số dòng lịch sử chỉ vì chúng nằm trong cùng một bảng.

**Cấp hạt** là ý nghĩa của một dòng dữ liệu. Trước khi nối hoặc tổng hợp, phải biết một dòng là phiếu, lần phân công, lần gửi hay lần xem xét. Nếu nối một phiếu với ba dòng lịch sử rồi cộng, cùng phiếu có thể bị tính ba lần. Thêm DISTINCT tùy tiện không thay cho việc xác định đúng khóa và cấp hạt.

## 3. Cấu trúc hồ sơ định nghĩa chỉ số

Một câu công thức ngắn có thể dẫn đến hồ sơ chi tiết được quản lý phiên bản. Nội dung cần đủ để hai người dùng cùng dữ liệu đưa ra cùng kết quả, hoặc chỉ ra chính xác thông tin còn thiếu.

| Thành phần | Nội dung cần ghi |
|---|---|
| Mã, tên và mục đích | Câu hỏi nghiệp vụ, kết quả cần quan sát và quyết định sẽ dùng số |
| Đối tượng/khóa | Đơn vị đếm, mã duy nhất, phạm vi mã và quan hệ với nguồn khác |
| Tập thuộc phạm vi | Điều kiện đủ, mốc chọn vào nhóm, cửa sổ và các trường hợp loại có căn cứ |
| Công thức | Tử số, mẫu số, phép tổng hợp, điều kiện so sánh và xử lý nhóm không có phần tử |
| Đơn vị | Đồng, phút lịch/phút làm việc, số phiếu, tỷ lệ hoặc phần trăm; đơn vị lưu và hiển thị |
| Mốc thời gian | Nghĩa sự kiện đầu/cuối, múi giờ, nguồn đồng hồ và độ chính xác |
| Phân đoạn | Thuộc tính nhóm, thời điểm gắn nhóm, nhóm chưa biết và khả năng một đối tượng thuộc nhiều nhóm |
| Lịch đo | Thu thập, cửa sổ, chốt, cập nhật, công bố và xem xét hành động |
| Nguồn/kiểm chứng | Nguồn có thẩm quyền, cách lấy đủ, ánh xạ và đối soát hai chiều |
| Ngoại lệ | Sửa, trùng, chưa bắt đầu, thiếu mốc, đến muộn, dữ liệu sai và hiệu chỉnh |
| Trách nhiệm | Người xác nhận nghĩa, cung cấp, tính, kiểm chứng, diễn giải và có quyền hành động |
| Ngưỡng/giới hạn | Mục tiêu hoặc ngưỡng nếu đã được xác nhận; điều số liệu không chứng minh |
| Phiên bản | Thay đổi định nghĩa/nguồn, hiệu lực, ảnh hưởng lịch sử và kết quả tính lại |

Mẫu này là công cụ phân tích, không phải danh sách mọi ô phải được tự điền bằng giả định. Khi cần một quyết định chưa có, ghi trạng thái, ảnh hưởng và người cần làm rõ. Một ngưỡng đang đề xuất không được trình bày như đã được chủ quy trình chấp thuận.

## 4. Tình huống xuyên suốt: đo quy trình duyệt phiếu

### 4.1. Dữ kiện nghiệp vụ bắt buộc

Quy trình dùng đồng Việt Nam và giữ đúng thứ tự:

1. Kiểm tra số tiền là **số nguyên dương**. Không tự làm tròn số thập phân để đi tiếp.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải một quyết định đã duyệt. Cấp đúng cũng chưa chứng minh một cá nhân có quyền xử lý phiếu; danh tính, đơn vị và ủy quyền cần quy tắc riêng được xác nhận nếu thuộc phạm vi. Bài chỉ kiểm tra cấp theo dữ kiện tiền/chứng từ đã cho.

Ví dụ, 0, số âm và 1,5 đồng không qua kiểm tra tiền. 19.999.999 đồng thiếu chứng từ vẫn chưa được chọn cấp. 20.000.000 đồng đủ chứng từ thuộc giám đốc. Dấu chấm tách hàng nghìn, 1,5 là số thập phân; cách đọc chuỗi nhập cần được đặc tả theo kênh thật.

### 4.2. Mục đích đo giả lập

Người quản lý cần hiểu chờ bắt đầu xem xét, nhóm còn đang chờ, lần sai cấp ban đầu và chất lượng dữ liệu, theo đơn vị và cấp kỳ vọng. Bài giả định có thể xác nhận trạng thái đã bắt đầu bằng một nguồn riêng khi mất dấu thời gian. Đây là điều kiện dữ liệu của bài, không mặc định mọi hệ thống thực đều có.

Không có mục tiêu thời gian hoặc ngưỡng sai số nghiệp vụ định lượng được cung cấp cho bộ dữ liệu. Có thể tính và diễn giải các chỉ số, nhưng chưa tự gắn nhãn đạt/chưa đạt một mục tiêu chờ chưa được xác nhận. Nghĩa vụ tuân thủ quy tắc cấp/đầu vào vẫn phải được giữ.

Các ca hoàn tiền, Fit-Gap hai CRM, lựa chọn ba hồ sơ nhà cung cấp và đối soát giao hàng là các tình huống độc lập. Chúng không thêm phiếu, nhóm đơn vị hoặc mẫu số vào tình huống này. Nếu dùng ví dụ ở mục riêng, các phép tính và phạm vi được giữ tách biệt.

## 5. Định nghĩa công thức với đầy đủ điều kiện

### 5.1. WAIT — chờ đến bắt đầu xem xét

    Chờ của một phiếu = mốc thực sự bắt đầu xem xét
                        − mốc phân công ban đầu vào hàng đợi

Sự kiện bắt đầu cần thể hiện hành vi nghiệp vụ đã xác nhận. Mở danh sách nền hoặc thời điểm hoàn tất không tự thay cho bắt đầu xem xét.

Giữ mốc phân công ban đầu khi sửa cấp/người nhận. Có thể lưu thêm mốc sửa để phân tích, nhưng không đặt lại chờ từ mốc mới. Một lỗi đã sửa không làm khoảng chờ trước đó biến mất.

    WAIT trung bình = tổng chờ của phiếu đủ điều kiện, đã bắt đầu và đủ mốc hợp lệ
                      / số phiếu của đúng nhóm này

Tên hiển thị cần phản ánh nhóm, chẳng hạn “chờ trung bình — đã bắt đầu, đủ mốc”. Phiếu chưa bắt đầu chưa có độ chờ hoàn chỉnh. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu. Không đưa một trong hai nhóm vào công thức bằng không phút.

### 5.2. PENDING — nhóm chưa bắt đầu tại mốc chốt

    PENDING tỷ lệ = số phiếu đủ điều kiện đã phân công, chưa bắt đầu tại mốc chốt
                    / số phiếu đủ điều kiện đã phân công thuộc nhóm được chọn

    Tuổi chờ của phiếu pending = mốc chốt − mốc phân công ban đầu

Báo số lượng/tỷ lệ cùng tuổi chờ phù hợp. Tuổi chờ không phải chờ hoàn chỉnh đến bắt đầu. Khi đổi mốc quan sát, tuổi tăng nếu phiếu vẫn pending; không giữ cố định con số của một mốc cũ.

### 5.3. WRONG-FIRST — sai cấp ban đầu

    WRONG-FIRST = số mã phiếu đủ điều kiện chọn sai cấp lần đầu
                  / số mã phiếu đủ điều kiện đã phân công lần đầu

Đếm mã phiếu duy nhất, cấp kỳ vọng theo tiền/chứng từ và phiên bản quy tắc có hiệu lực, cấp thực ở lần đầu. Phiếu từng sai rồi sửa vẫn nằm trong tử số. Cấp hiện tại đúng là thông tin khác, không được dùng để xóa sai lệch ban đầu.

Phiếu chưa đủ điều kiện vẫn bị phân công phải báo riêng như lỗi kiểm soát đầu vào. Không đưa chúng vào mẫu số WRONG-FIRST để làm loãng tỷ lệ.

### 5.4. INPUT-ERROR — phân công khi chưa đủ điều kiện

Trong bài, báo số mã phiếu có tiền không hợp lệ hoặc thiếu chứng từ nhưng vẫn bị chọn/tạo cấp hoặc phân công. Có thể phân tách nguyên nhân kiểm soát tiền và chứng từ. Nếu muốn tỷ lệ, phải có tập đầu vào và công thức riêng, không dùng ngẫu nhiên mẫu số của WRONG-FIRST.

Trạng thái cuối trả bổ sung chưa đủ để nói không có lỗi. Nếu đã tạo cấp trước đó, thứ tự bắt buộc vẫn bị vi phạm. Cần lịch sử/tác động, không chỉ trường hiện tại.

### 5.5. START-DATA — độ đầy đủ mốc của nhóm đã bắt đầu

    START-DATA = số phiếu đã bắt đầu có đủ mốc hợp lệ để tính chờ
                 / số phiếu được xác nhận đã bắt đầu trong nhóm đủ điều kiện

Phiếu chưa bắt đầu không thiếu một mốc bắt đầu đáng lẽ phải có, nên không tự đưa chúng vào mẫu số của chỉ số này. Nguồn trạng thái và nghĩa mốc phải được kiểm tra, không chỉ kiểm tra cột khác rỗng.

Nếu không xác định được phiếu đã bắt đầu hay chưa, cần thêm nhóm chưa rõ trạng thái thay vì ép vào pending. Bộ dữ liệu của bài không có tình huống đó, nhưng định nghĩa thật cần quy tắc tương ứng.

### 5.6. Mẫu số bằng không và giá trị không xác định

Nhóm không có phiếu đủ điều kiện đã phân công làm WRONG-FIRST/PENDING chưa xác định. Nhóm không có phiếu đã bắt đầu làm START-DATA chưa xác định. Không có phiếu tính được chờ làm WAIT trung bình chưa xác định.

Có thể hiển thị “chưa xác định/không có đối tượng theo mẫu số” cùng số lượng, theo quy ước đã chốt. Không gán 0% hoặc không phút như thể đã đo được kết quả tốt. Một tỷ lệ 0% có mẫu số dương mang nghĩa khác với không có mẫu số.

## 6. Chốt đơn vị lưu, tính và hiển thị

| Đại lượng | Đơn vị cần ghi | Điểm dễ sai |
|---|---|---|
| Giá trị phiếu | Đồng Việt Nam, số nguyên dương cho luồng đi tiếp | Chuỗi định dạng, đơn vị nghìn đồng hoặc tiền thập phân bị hiểu khác |
| Chờ/tuổi chờ | Phút lịch trong bài | Trộn phút làm việc hoặc bỏ thời gian ngoài ca mà chưa có lịch |
| Số đối tượng | Mã phiếu duy nhất | Đếm dòng lịch sử/lần gửi thay phiếu |
| Tỷ lệ | Số chia không có đơn vị, có thể hiển thị % | Nhầm 0,1 với 0,1% thay vì 10% |
| Chênh lệch tỷ lệ | Điểm phần trăm hoặc thay đổi tương đối có mẫu số rõ | Gọi giảm 10% xuống 5% là giảm 5% mà không rõ nghĩa |

### 6.1. Phút lịch và phút làm việc là hai phép đo

Bài lấy hiệu thời gian thực theo phút lịch. Nếu doanh nghiệp cần phút làm việc, phải có lịch, ngày nghỉ, ca, múi giờ, cách xử lý ngoài giờ và trường hợp chuyển đơn vị. Không chỉ đổi nhãn “phút” hoặc chia theo số giờ mỗi ngày.

Có thể cần cả hai để trả lời các câu hỏi khác nhau. Giữ mã/tên, định nghĩa và nguồn lịch của từng chỉ số; không nối lịch sử hai cách tính thành một xu hướng duy nhất mà không nêu thay đổi.

### 6.2. Tính từ giá trị gốc, định dạng ở cuối

Nếu lưu giây hoặc mili giây, quy đổi nhất quán trước khi tổng hợp. Không làm tròn từng phiếu xuống phút rồi mới lấy trung bình nếu định nghĩa yêu cầu độ chính xác cao hơn. 59 giây không tự là không phút; việc hiển thị tròn một phút cũng không làm giá trị đo trở thành đúng 60 giây.

Giữ dữ liệu đủ chính xác, chốt quy tắc làm tròn hiển thị và so ngưỡng bằng cách đã thống nhất. Nếu đồng hồ/độ chính xác không đủ gần một ngưỡng, ghi giới hạn và xử lý phương pháp đo, không dùng nhiều chữ số để tạo cảm giác chắc chắn.

### 6.3. Phần trăm và điểm phần trăm

Ví dụ giả lập riêng: tỷ lệ từ 10% xuống 5% là giảm **năm điểm phần trăm**; giảm tương đối là (10% − 5%)/10% = **50%**. Hai phát biểu cùng có thể đúng nhưng trả lời khác câu hỏi.

Khi giá trị cơ sở bằng không, không tính phần trăm thay đổi bằng công thức chia cho không. Báo giá trị trước/sau và chênh lệch tuyệt đối có đơn vị thích hợp. Không đổi một giá trị chưa xác định thành không chỉ để tính được tỷ lệ tăng/giảm.

## 7. Phân đoạn để trả lời câu hỏi có ý nghĩa

Phân đoạn là tính cùng một chỉ số cho các nhóm được định nghĩa rõ, chẳng hạn đơn vị, cấp kỳ vọng, kênh hoặc nhóm thời điểm. Nó giúp nhìn thấy khác biệt bị số chung che khuất, nhưng chỉ hữu ích khi nghĩa nhóm và mẫu số nhất quán.

| Phân đoạn | Câu hỏi có thể hỗ trợ | Mốc/điều kiện cần chốt |
|---|---|---|
| Đơn vị lập phiếu | Nhóm công việc nào đang có kết quả/điều kiện khác nhau? | Đơn vị lúc gửi, lúc phân công hay đơn vị hiện tại? |
| Cấp kỳ vọng theo quy tắc | Nhóm cần trưởng bộ phận/giám đốc có tình trạng gì? | Tính từ dữ kiện và quy tắc có hiệu lực ở lần phân công đầu |
| Cấp thực ban đầu | Phân công thực tế đã đi đâu, có sai nhóm nào? | Giữ lịch sử; không dùng cấp hiện tại sau sửa |
| Khoảng tiền | Khác biệt theo nhóm giá trị có ý nghĩa nghiệp vụ không? | Khoảng không chồng lặp, dấu biên, đơn vị tiền |
| Kênh hoặc thời điểm đến | Có khác biệt theo cách vào hoặc lịch công việc không? | Nguồn phân loại, cửa sổ, múi giờ và phiên bản |
| Trạng thái quan sát | Đã bắt đầu, chưa bắt đầu, thiếu dữ liệu có quy mô nào? | Cùng mốc chốt, các nhóm loại trừ nhau hoặc ghi rõ chồng lặp |

Không phân đoạn chỉ vì mọi trường đều có thể làm bộ lọc. Chọn những nhóm liên quan quyết định, có dữ liệu và quyền sử dụng phù hợp. Nhóm nhỏ cần báo số lượng, mức thiếu dữ liệu và giới hạn; một tỷ lệ từ vài phiếu chưa là kết luận rộng về năng lực một đơn vị.

### 7.1. Cấp kỳ vọng khác cấp thực

Một phiếu đủ điều kiện đúng 20.000.000 đồng có cấp kỳ vọng giám đốc. Nếu lần đầu chọn trưởng bộ phận rồi sửa, phân đoạn theo cấp kỳ vọng vẫn là giám đốc; phân đoạn theo cấp thực đầu sẽ ghi trưởng bộ phận. Hai cách có thể cùng phục vụ điều tra, nhưng cần tên đúng.

Nếu dùng cấp hiện tại để nhóm mà lại gọi “cấp ban đầu”, việc sửa làm dịch chuyển dữ liệu lịch sử. Giữ mỗi thuộc tính và mốc nguồn riêng, không ghi đè một cột rồi mong nó trả lời mọi câu hỏi.

### 7.2. Khi người hoặc phiếu chuyển đơn vị

Để so sánh nhóm được tạo từ lúc gửi, có thể cố định đơn vị tại lúc gửi. Nếu cần phân công công việc hiện tại, có thể xem đơn vị đang chịu trách nhiệm ở mốc chốt. Cần hai thuộc tính/định nghĩa thay vì để thay đổi hiện tại viết lại lịch sử không thông báo.

Một phiếu có thể liên quan nhiều đơn vị. Nếu cho xuất hiện ở nhiều nhóm, tổng nhóm có thể lớn hơn tổng phiếu duy nhất; phải ghi rõ đó là nhóm không cộng được. Nếu cần tổng cộng, chọn một quy tắc phân bổ có căn cứ và người xác nhận, không chia tùy tiện để số khớp.

### 7.3. Nhóm thiếu phân loại cần được nhìn thấy

Không bỏ các dòng không có đơn vị/kênh/cấp kỳ vọng khỏi báo cáo mà giữ nguyên tuyên bố “toàn bộ”. Dùng nhóm chưa xác định, báo số lượng và ảnh hưởng; xác minh dữ liệu theo nguồn. Không gán ngẫu nhiên nhóm “khác” như thể đó là một loại nghiệp vụ thật đã được xác nhận.

Một bảng chỉ có các nhóm có dữ liệu tốt có thể che chính nhóm cần điều tra. Độ đầy đủ theo phân đoạn là một phần diễn giải, không chỉ một dòng chất lượng chung ở cuối báo cáo.

## 8. Tổng hợp đúng mẫu số và trọng số

### 8.1. Trung bình toàn bộ phải dùng số quan sát thực

Nếu hai nhóm có tổng chờ S1, S2 và số phiếu tính được n1, n2:

    Trung bình gộp = (S1 + S2) / (n1 + n2)

Tương đương trung bình nhóm có trọng số theo số phiếu tính được. Không lấy (trung bình nhóm 1 + trung bình nhóm 2)/2 trừ khi chủ ý đo trung bình của các nhóm có trọng số bằng nhau; đại lượng đó có nghĩa khác và cần tên riêng.

Trọng số WAIT là số phiếu có đủ mốc trong mỗi nhóm, không tự là tổng phiếu đã phân công. Nếu một nhóm nhiều pending hoặc thiếu mốc, dùng tổng phiếu làm trọng số sẽ biến trung bình quan sát thành số khác không có dữ kiện đầy đủ.

### 8.2. Tỷ lệ gộp phải cộng tử số/mẫu số tương ứng

    Tỷ lệ gộp = tổng tử số các nhóm không chồng lặp
                / tổng mẫu số các nhóm đó

Không lấy trung bình các phần trăm của nhóm có mẫu số khác nhau rồi gọi là tỷ lệ phiếu chung. Đừng cộng hai tỷ lệ có mẫu số khác nghĩa, chẳng hạn PENDING và START-DATA, thành “tỷ lệ sẵn sàng”.

Tỷ lệ gộp chỉ có nghĩa nếu cùng định nghĩa, mốc, phạm vi và các nhóm không đếm trùng. Nếu nhóm chồng lặp, quay về khóa đối tượng hoặc một quy tắc phân bổ rõ trước khi cộng.

### 8.3. Phân vị và giá trị lớn nhất không gộp như trung bình

Không lấy trung bình p95 các nhóm để suy p95 toàn bộ. Cần dữ liệu phân bố hoặc thời lượng từng đối tượng cùng phương pháp phân vị. Giá trị lớn nhất có thể lấy lớn nhất của các cực trị nhóm nếu cùng tập/mốc và đủ dữ liệu, nhưng nó chỉ mô tả một đầu phân bố.

Nếu dùng p95, chốt cách tính, mẫu số và xử lý phiếu chưa có thời lượng hoàn chỉnh. Nhóm pending chưa có độ chờ đến bắt đầu; không gán một thời lượng giả để tính p95 hoàn chỉnh. Có thể báo tuổi chờ pending như một phân bố riêng có tên đúng.

### 8.4. So sánh các nhóm chưa tự xác định nguyên nhân

Một đơn vị có chờ trung bình cao hơn có thể khác về tải, loại phiếu, cấp, nguồn lực hoặc mức dữ liệu thiếu. Có thể dùng khác biệt để đặt câu hỏi điều tra. Chưa đủ để xếp hạng năng lực cá nhân/đơn vị hoặc khẳng định hệ thống gây ra toàn bộ khác biệt.

Khi tỷ trọng nhóm thay đổi giữa hai lượt đo, số chung có thể thay đổi dù từng nhóm không thay đổi theo cùng chiều. Giữ cơ cấu/tổng/mẫu số và xem phân đoạn phù hợp trước kết luận. Không tự “điều chỉnh” số chung bằng trọng số mới mà không ghi phương pháp và mục đích.

## 9. Phân biệt các khái niệm thời gian trong lịch đo

| Khái niệm | Nghĩa | Ví dụ lịch học tập |
|---|---|---|
| Tần suất thu nhận | Sự kiện/dữ liệu được ghi hoặc lấy về thường xuyên đến đâu? | Sự kiện thao tác được ghi khi phát sinh theo thiết kế đã xác nhận |
| Cửa sổ chọn nhóm | Khoảng mốc nghiệp vụ dùng để chọn phiếu thuộc tập | Phân công lần đầu trong [08:00, 09:00) |
| Thời điểm chốt | Trạng thái và tuổi chờ được đánh giá đến mốc nào? | 10:00 cùng ngày |
| Tần suất cập nhật | Bao lâu hệ thống tính/hiển thị một bản mới? | Mỗi năm phút cho màn hình theo dõi công việc, nếu đã được chốt |
| Thời điểm công bố | Khi nào báo cáo có phiên bản được phát cho người nhận? | Bản tạm 10:05, bản chốt dữ liệu đã kiểm tra 10:30 |
| Nhịp xem xét/hành động | Khi nào người có trách nhiệm đọc và quyết định? | Theo dõi ngoại lệ trong ngày; xem xu hướng theo tuần |
| Cửa sổ hiệu chỉnh | Dữ liệu muộn được tiếp nhận/sửa kết quả cũ thế nào? | Có bản hiệu chỉnh và lịch sử, không sửa âm thầm |

Các nhịp/giờ minh họa không phải một lịch vận hành đã được phê duyệt. Chọn theo quyết định cần hỗ trợ, độ trễ nguồn, tải và trách nhiệm, không theo việc công cụ cho làm mới nhanh đến đâu.

Làm mới màn hình mỗi năm phút không biến báo cáo thành “số liệu năm phút gần nhất”. Nó có thể vẫn hiển thị nhóm [08:00, 09:00) với một mốc chốt cụ thể. Ngược lại, một cửa sổ trượt 60 phút là tập thay đổi theo lần xem; cần nhãn/công thức khác với nhóm cố định.

### 9.1. Quy ước biên tránh đếm hai lần

Khoảng [08:00, 09:00) gồm 08:00 và không gồm 09:00. Cửa sổ tiếp theo [09:00, 10:00) nhận đúng 09:00. Quy ước này ngăn một phiếu nằm trong hai nhóm liền nhau chỉ vì dùng cả hai đầu đều đóng.

Cần chốt độ chính xác mốc và múi giờ. Nếu dữ liệu nguồn có UTC còn báo cáo theo UTC+7, chuyển đổi nhất quán trước khi chọn ngày/giờ; giữ dấu vết mốc gốc. Không dùng định dạng ngày hiển thị như bằng chứng nguồn đã cùng lịch.

### 9.2. Nhóm cố định và ảnh chụp tồn đọng khác nhau

Một nhóm phân công trong một giờ có thể được theo dõi đến 10:00, 11:00 hoặc một ngày sau. Tập phiếu giữ nguyên, trạng thái/tuổi quan sát thay đổi. Một ảnh chụp toàn bộ hàng đợi lúc 10:00 có thể chứa phiếu từ nhiều ngày; đó là tập khác.

Cần biết đang phân tích nhóm công việc mới hay tồn đọng. Không ghép trung bình nhóm mới với tuổi chờ tồn đọng rồi so như cùng chỉ số. Nếu tổng hợp nhiều lượt ảnh chụp, cùng một phiếu pending có thể xuất hiện nhiều lần; không cộng chúng thành số phiếu duy nhất của cả tuần.

### 9.3. Lịch đo gắn với người hành động

Chỉ số phục vụ điều phối cần có đầu mối nhìn thấy ngoại lệ đủ sớm. Chỉ số đánh giá xu hướng cần đủ dữ liệu/cửa sổ và thời gian kiểm chứng. Có thể duy trì hai nhịp với tên, trạng thái dữ liệu và mục đích rõ.

Không có người nhận hoặc hành động theo quyền thì cập nhật nhanh hơn chưa tạo giá trị. Thời hạn xử lý một ngoại lệ cũng khác tần suất tính báo cáo; cần ghi ai nhận, ai quyết định và điều kiện chuyển cấp khi chưa giải quyết.

## 10. Bộ dữ liệu FORMULA-01 để thực hành

### 10.1. Phạm vi và giả định

Mọi mốc cùng ngày **21/09/2027, UTC+7**; chốt trạng thái lúc **10:00**, tính phút lịch. Nguồn xác nhận có đúng **14 mã phiếu duy nhất** được tiếp nhận trong [08:00, 09:00), không có bản gửi lại được đếm thành phiếu mới.

Trong đó 12 phiếu A1–A6/B1–B6 có tiền nguyên dương và đủ chứng từ khi phân công lần đầu; thời điểm phân công đầu đều trong [08:00, 09:00). X1/X2 chưa đủ điều kiện nhưng vẫn bị phân công trong dữ liệu thử để kiểm tra khả năng phát hiện lỗi. Các sai lệch này không phải hành vi được cho phép của quy trình.

Đơn vị trong bảng là đơn vị của phiếu tại thời điểm tiếp nhận; không có chuyển đơn vị hoặc thay đổi tiền/chứng từ trong cửa sổ. Cấp kỳ vọng được xác định từ tiền và điều kiện đầu vào, không từ cấp hiện tại. A6 đã bắt đầu được xác nhận bằng nguồn riêng, nhưng mất mốc bắt đầu đáng tin cậy trong bản dữ liệu gốc.

Bộ này là dữ liệu thử tự chứa, chưa có lần đo trước hoặc mục tiêu định lượng để kết luận cải thiện/đạt ngưỡng. Thời điểm nhận từng phiếu không được liệt kê, nên không dùng bảng để tính độ trễ từ tiếp nhận đến phân công hoặc toàn hành trình.

### 10.2. Dữ liệu 12 phiếu đủ điều kiện

| Mã | Đơn vị | Tiền, đồng | Cấp kỳ vọng | Cấp/mốc phân công ban đầu | Thay đổi | Bắt đầu xem xét/tình trạng lúc 10:00 |
|---|---|---:|---|---|---|---|
| A1 | DV-A | 10.000.000 | Trưởng bộ phận | Trưởng bộ phận 08:00 | Không | 08:10 |
| A2 | DV-A | 20.000.000 | Giám đốc | Trưởng bộ phận 08:05 | Sửa giám đốc 08:10 | 08:25 |
| A3 | DV-A | 30.000.000 | Giám đốc | Giám đốc 08:10 | Không | 08:40 |
| A4 | DV-A | 19.999.999 | Trưởng bộ phận | Trưởng bộ phận 08:15 | Không | 08:35 |
| A5 | DV-A | 5.000.000 | Trưởng bộ phận | Trưởng bộ phận 08:20 | Không | Chưa bắt đầu |
| A6 | DV-A | 40.000.000 | Giám đốc | Giám đốc 08:25 | Không | Đã bắt đầu, thiếu mốc |
| B1 | DV-B | 8.000.000 | Trưởng bộ phận | Trưởng bộ phận 08:00 | Không | 08:50 |
| B2 | DV-B | 20.000.000 | Giám đốc | Giám đốc 08:05 | Không | 09:15 |
| B3 | DV-B | 25.000.000 | Giám đốc | Giám đốc 08:10 | Không | Chưa bắt đầu |
| B4 | DV-B | 12.000.000 | Trưởng bộ phận | Trưởng bộ phận 08:15 | Không | Chưa bắt đầu |
| B5 | DV-B | 18.000.000 | Trưởng bộ phận | Trưởng bộ phận 08:20 | Không | Chưa bắt đầu |
| B6 | DV-B | 50.000.000 | Giám đốc | Giám đốc 08:25 | Không | Chưa bắt đầu |

### 10.3. Hai lỗi đầu vào độc lập với mẫu số 12

| Mã | Đơn vị lúc tiếp nhận | Tiền/chứng từ | Phân công quan sát trong dữ liệu thử | Kết luận theo quy tắc |
|---|---|---|---|---|
| X1 | DV-A | 0 đồng, chứng từ đủ | Trưởng bộ phận 08:30 | Tiền không hợp lệ, không được đi tiếp chọn cấp |
| X2 | DV-B | 7.000.000 đồng, chứng từ thiếu | Trưởng bộ phận 08:35 | Phải bổ sung trước chọn cấp, chưa thuộc nhóm đủ điều kiện |

Có 14 phiếu tiếp nhận, nhưng WRONG-FIRST/PENDING của nhóm đủ điều kiện dùng mẫu số 12. INPUT-ERROR là hai phiếu. Nếu định nghĩa tỷ lệ lỗi đầu vào trên toàn bộ nhóm tiếp nhận, có thể tính riêng 2/14 ≈ 14,29%; phải đặt tên đầy đủ và giữ nguồn 14 phiếu đã được xác nhận. Nó không thay tỷ lệ sai cấp ban đầu của nhóm 12.

## 11. Tính kết quả chung và theo phân đoạn

### 11.1. WAIT trên nhóm có đủ mốc

| Phiếu | Phép tính từ phân công đầu | Chờ, phút lịch |
|---|---|---:|
| A1 | 08:10 − 08:00 | 10 |
| A2 | 08:25 − 08:05 | 20 |
| A3 | 08:40 − 08:10 | 30 |
| A4 | 08:35 − 08:15 | 20 |
| B1 | 08:50 − 08:00 | 50 |
| B2 | 09:15 − 08:05 | 70 |

Có sáu phiếu tính được WAIT, tổng **200 phút**, trung bình **200/6 ≈ 33,33 phút**. A2 không được tính từ mốc sửa 08:10 thành 15 phút.

Đây là chờ trung bình của sáu phiếu đủ điều kiện, đã bắt đầu và đủ mốc. Nó chưa là chờ của cả 12 phiếu đã phân công. Năm pending và A6 thiếu mốc vẫn phải xuất hiện trong các nhóm riêng.

### 11.2. Theo đơn vị lúc tiếp nhận

| Chỉ số/thành phần | DV-A | DV-B | Chung |
|---|---:|---:|---:|
| Đủ điều kiện đã phân công | 6 | 6 | 12 |
| Đã bắt đầu, đủ mốc | 4 | 2 | 6 |
| Tổng chờ nhóm tính được, phút | 80 | 120 | 200 |
| WAIT trung bình, phút | 20 | 60 | 33,33 |
| Đã bắt đầu nhưng thiếu mốc | 1 | 0 | 1 |
| Chưa bắt đầu tại 10:00 | 1 | 4 | 5 |
| PENDING | 1/6 ≈ 16,67% | 4/6 ≈ 66,67% | 5/12 ≈ 41,67% |
| Tuổi chờ lớn nhất nhóm pending, phút | 100 | 110 | 110 |
| Sai cấp ban đầu | 1 | 0 | 1 |
| WRONG-FIRST | 1/6 ≈ 16,67% | 0/6 = 0% | 1/12 ≈ 8,33% |
| START-DATA | 4/5 = 80% | 2/2 = 100% | 6/7 ≈ 85,71% |

Có bảy phiếu đã được xác nhận bắt đầu, sáu đủ mốc và một thiếu; năm phiếu chưa bắt đầu. Các nhóm này bao phủ 12 phiếu đủ điều kiện, không chồng lặp. X1/X2 không nằm trong bảng mẫu số này; INPUT-ERROR có một ở mỗi đơn vị, tổng hai.

Trung bình hai số 20 và 60 cho **40 phút**, nhưng đó là trung bình hai đơn vị với trọng số ngang nhau, không phải trung bình của sáu phiếu tính được. Trọng số đúng của WAIT chung là bốn và hai:

    (20 × 4 + 60 × 2) / (4 + 2) = 200/6 ≈ 33,33 phút

Nếu dùng sáu/sáu làm trọng số vì mỗi đơn vị có sáu phiếu phân công, sẽ đưa pending/thiếu mốc vào ảnh hưởng của một trung bình mà không biết thời lượng của họ.

START-DATA chung là **6/7 ≈ 85,71%**, không phải (80% + 100%)/2 = 90%. Mẫu số hai nhóm là năm và hai phiếu đã bắt đầu. PENDING/WRONG-FIRST trong ví dụ này có mẫu số đơn vị bằng nhau nên trung bình tỷ lệ tình cờ khớp; đừng suy cách lấy trung bình phần trăm luôn đúng.

### 11.3. Tuổi chờ của từng phiếu pending

| Phiếu | Phân công đầu | Tuổi tại 10:00 |
|---|---|---:|
| A5 | 08:20 | 100 phút |
| B3 | 08:10 | 110 phút |
| B4 | 08:15 | 105 phút |
| B5 | 08:20 | 100 phút |
| B6 | 08:25 | 95 phút |

Các số này mô tả tuổi đến mốc chốt, không phải độ chờ hoàn chỉnh đến khi con người bắt đầu. Nếu chúng vẫn pending lúc 10:15, tuổi sẽ tăng thêm 15 phút; không có sự kiện bắt đầu thì không tự đổi chúng thành thời lượng hoàn chỉnh.

Giá trị lớn nhất 110 phút khả thi trong cửa sổ phân công đã cho. Nếu một báo cáo hiển thị tuổi vượt khoảng có thể có từ mốc nguồn, cần điều tra phạm vi nhóm, múi giờ, mốc hoặc lịch, không tự làm tròn để che khác biệt.

### 11.4. Theo cấp kỳ vọng

Mỗi đơn vị có ba phiếu kỳ vọng trưởng bộ phận và ba phiếu kỳ vọng giám đốc, tổng toàn tập sáu/sáu. A2 vẫn thuộc nhóm kỳ vọng giám đốc dù lần đầu thực chọn trưởng bộ phận.

| Thành phần | Kỳ vọng trưởng bộ phận | Kỳ vọng giám đốc |
|---|---:|---:|
| Phiếu đủ điều kiện | 6 | 6 |
| Đã bắt đầu, đủ mốc | A1/A4/B1: 3 | A2/A3/B2: 3 |
| Tổng chờ tính được | 80 phút | 120 phút |
| WAIT trung bình | 80/3 ≈ 26,67 phút | 120/3 = 40 phút |
| Pending | A5/B4/B5: 3 | B3/B6: 2 |
| Đã bắt đầu, thiếu mốc | 0 | A6: 1 |
| Sai cấp ban đầu | 0 | A2: 1 |

Không lấy trung bình theo cấp để thay nhóm đơn vị nếu câu hỏi đang về đơn vị; chúng là hai phân đoạn của cùng dữ liệu, không phải bốn tập phiếu độc lập để cộng. Nếu tạo bảng giao đơn vị × cấp kỳ vọng, mỗi phiếu vào một ô theo hai thuộc tính đã chốt; báo đủ số lượng/thiếu mốc từng ô.

### 11.5. Điều các con số chưa chứng minh

DV-B có WAIT nhóm tính được cao hơn và nhiều pending hơn trong bộ dữ liệu. Chưa có tải/độ khó, nguồn lực, lịch và điều kiện khác để khẳng định người DV-B làm chậm hoặc thiết kế gây ra khác biệt. DV-A thiếu một mốc trong năm phiếu đã bắt đầu; số 20 phút cũng có giới hạn bao phủ riêng.

Chưa có mục tiêu hoặc lượt trước để nói cả quy trình đạt, cải thiện hoặc tạo giá trị tài chính. Một phiếu sai cấp và hai lỗi đầu vào cần được xem xét theo quy tắc bắt buộc; số trung bình thấp hơn ở một nhóm không bù các sai lệch đó.

## 12. Lịch công bố và dữ liệu đến muộn

### 12.1. Một lịch minh họa có hai mốc khác nghĩa

Giả định đề xuất lịch học tập:

- Nhóm phân công được chọn theo [08:00, 09:00).
- Trạng thái/tuổi chờ được đánh giá đến **10:00**.
- **10:05:** xuất bản tạm với nguồn đã có, kèm tình trạng chất lượng dữ liệu.
- **10:30:** kiểm tra nguồn muộn/đối soát và công bố bản có trạng thái dữ liệu được xác nhận theo quy tắc của nhóm.
- Nếu sau đó có bằng chứng hiệu chỉnh, giữ lịch sử và tạo phiên bản hiệu chỉnh theo cơ chế đã chốt.

10:30 là giờ công bố, không tự thành mốc chốt tuổi chờ. Một báo cáo “chốt 10:00, công bố 10:30” vẫn tính tuổi đến 10:00. Nếu cần ảnh chụp lúc 10:30, tạo lượt quan sát có mốc mới, theo trạng thái thực đến mốc đó.

“Bản chốt” cần có nghĩa về chất lượng/nguồn. Nếu chưa xác nhận đủ dữ liệu, không dùng tên bản chốt để ngầm khẳng định mọi dữ kiện đã hoàn hảo. Cần quy tắc về ngoại lệ, trách nhiệm và hiệu chỉnh.

### 12.2. Nhánh hiệu chỉnh A6

Đây là **nhánh dữ kiện bổ sung để thực hành phiên bản**, không được âm thầm áp vào kết quả gốc ở mục 11:

> Lúc 10:12, nguồn có thẩm quyền cung cấp và xác nhận A6 thực sự bắt đầu lúc **08:55**. Bằng chứng được đối soát đúng phiếu và đáng tin. Không có trạng thái/sự kiện nào khác thay đổi trong nhánh này.

A6 thuộc nhóm đã bắt đầu ở 10:00 ngay trong dữ liệu gốc; chỉ thiếu mốc. Đây là thông tin về một sự kiện trước mốc chốt được nhận muộn, không phải A6 mới bắt đầu lúc 10:12.

Bản hiệu chỉnh cho mốc 10:00 có thể tính A6 chờ **30 phút** từ 08:25 đến 08:55:

- DV-A có năm phiếu đủ mốc, tổng 80 + 30 = **110 phút**, WAIT = **22 phút**.
- Chung có bảy phiếu đủ mốc, tổng 200 + 30 = **230 phút**, WAIT = **230/7 ≈ 32,86 phút**.
- START-DATA DV-A từ 4/5 thành **5/5 = 100%**, chung từ 6/7 thành **7/7 = 100%**.
- PENDING, WRONG-FIRST và INPUT-ERROR không đổi; tuổi pending vẫn theo 10:00 nếu giữ cùng mốc chốt.

Giữ bản gốc, nguồn mới, lý do, thời điểm biết và kết quả phiên bản mới. Không nói số trung bình giảm vì công việc vận hành đã nhanh hơn: đây là thay đổi bằng chứng/phạm vi đo được của cùng mốc, chưa là kết quả sau một biện pháp.

Nếu nguồn chỉ đề xuất đoán 08:55 từ thời điểm hoàn tất hoặc một thời lượng trung bình, chưa đủ để hiệu chỉnh như dữ kiện thật. Giữ thiếu mốc và điều tra, không lấp giá trị để đạt 100%.

### 12.3. Thay đổi trạng thái sau mốc chốt khác hiệu chỉnh mốc cũ

Nếu A5 thực sự bắt đầu lúc 10:10, ảnh chụp 10:00 vẫn pending; ảnh chụp sau 10:10 có thể chuyển nhóm. Không dùng sự kiện mới để viết lại rằng A5 đã bắt đầu trước 10:00.

Một báo cáo lịch sử cần phân biệt thời điểm nghiệp vụ có hiệu lực và thời điểm hệ thống biết/ghi nhận. Chúng cho phép giải thích vì sao hai phiên bản có thể khác nhau mà không mất lịch sử. Thiết kế lưu/trích xuất cụ thể cần phù hợp nguồn và được kiểm chứng; bài không chỉ định một kiến trúc bắt buộc.

## 13. Bàn giao công thức và lịch đo cho người thực hiện

Một công thức được viết rõ nhưng không có đầu mối bảo vệ nghĩa có thể dần bị thay bằng dữ liệu thuận tiện. Cần phân định trách nhiệm:

| Vai trò | Phần cần xác nhận/cung cấp |
|---|---|
| Chủ mục tiêu/chủ quy trình | Câu hỏi, nghĩa sự kiện, nhóm trách nhiệm, mục tiêu/ngưỡng và cách dùng số |
| Chủ dữ liệu nguồn | Khóa, tập đối tượng, trạng thái, mốc và chất lượng/hiệu chỉnh dữ kiện |
| Kỹ thuật/dữ liệu/báo cáo | Ánh xạ, công thức thực thi, lịch cập nhật và lưu phiên bản đủ tính lại |
| Người kiểm chứng | Dữ liệu mẫu có thể tự tính, đối soát nguồn/đích, trường hợp thiếu/trùng/biên và kết quả lịch |
| Người dùng báo cáo | Hiểu nhóm/phạm vi, phát hiện nhãn sai hoặc thông tin không hỗ trợ tác vụ |
| BA | Giữ liên kết mục tiêu–định nghĩa–nguồn–quyết định, điều phối mâu thuẫn và điểm mở |
| Người có quyền hành động | Điều chỉnh công việc/quy trình/giải pháp trong phạm vi được giao, dựa trên số và giới hạn |

Hồ sơ thực cần người đã tiếp nhận, thời hạn và điều kiện hoàn tất. Một vai trò có trong bảng không chứng minh nhiệm vụ đã được giao đủ. Người làm báo cáo không tự đổi quy tắc nghiệp vụ; chủ quy trình không cần tự chọn cấu trúc truy vấn để có thể xác nhận nghĩa.

### Bộ ca kiểm chứng định nghĩa

Có thể dùng FORMULA-01 để kiểm tra:

1. Đúng ngưỡng, sai rồi sửa vẫn nằm tử số.
2. Pending khác đã bắt đầu/thiếu mốc; không tự điền không.
3. Đầu vào không đủ điều kiện báo riêng.
4. Trung bình/trọng số theo đúng nhóm; tỷ lệ gộp theo đúng mẫu số.
5. Cấp kỳ vọng khác cấp thực ban đầu và cấp hiện tại.
6. Biên cửa sổ [08:00, 09:00), mốc chốt khác giờ công bố.
7. Nhóm rỗng, phân loại thiếu và các bản gửi lại không làm nhân phiếu.
8. Dữ liệu muộn/hiệu chỉnh giữ lịch sử và không đổi mốc quan sát âm thầm.

Đây là kế hoạch kiểm chứng, chưa là kết quả một báo cáo thật đã đạt. Muốn kiểm tra triển khai, cần đầu vào/đầu ra thực, phiên bản và nguồn quan sát phù hợp, không chỉ tính bảng mẫu đúng bằng tay.

### Quản lý thay đổi định nghĩa

Nếu đổi WAIT từ phút lịch sang phút làm việc, nhóm đơn vị từ thời điểm tiếp nhận sang hiện tại, hoặc mốc đầu từ phân công sang gửi, hãy tạo phiên bản và đánh giá ảnh hưởng chuỗi lịch sử. Có thể tính lại lịch sử nếu có dữ liệu đủ và phương pháp được xác nhận; ghi rõ bản hiệu chỉnh và phần không còn so sánh trực tiếp.

Không nối hai cách đo vào cùng một đường xu hướng mà không đánh dấu thay đổi. Không đổi công thức/ngưỡng sau khi nhìn kết quả để tuyên bố kế hoạch cũ đã đạt. Quyết định mới và kết quả theo cơ sở cũ đều cần được giữ.

## 14. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 15. FORMULA-01 gốc và nhánh hiệu chỉnh A6 phải được nhận diện riêng. Không dùng dữ kiện nhánh mới để sửa âm thầm kết quả của đề gốc.

### A. Hoàn thiện một định nghĩa còn mơ hồ

Một bản yêu cầu báo cáo ghi:

> Đo chờ bằng ngày cập nhật trừ ngày tạo. Báo tỷ lệ sai cấp trên tổng số dòng. Chia theo phòng ban hiện tại. Mỗi năm phút chạy một lần nên có thể gọi là kết quả năm phút. Nếu trống thì cho bằng không. Mọi tỷ lệ cao là tốt.

Hãy chỉ ra thông tin thiếu/sai nghĩa và viết khung định nghĩa cho WAIT, WRONG-FIRST cùng PENDING. Bao gồm đối tượng, nguồn/khóa, công thức, đơn vị, nhóm/cửa sổ, mốc, phân đoạn, lịch và ngoại lệ. Chỗ chưa được cung cấp trong một dự án thật phải ghi cần xác nhận, không tự chọn cột thuận tiện làm mốc nghiệp vụ.

Nêu thêm: chiều tốt/xấu của một chỉ số cần gắn với mục đích nào? Có phải tăng START-DATA và tăng WRONG-FIRST đều là tốt vì chúng cùng là phần trăm không?

### B. Tính FORMULA-01 gốc

Dùng đúng mốc chốt 10:00 và dữ liệu ban đầu chưa có mốc A6:

1. Tính WAIT của sáu phiếu đủ mốc và trung bình chung, theo đơn vị.
2. Giải thích vì sao (20 + 60)/2 không là WAIT chung theo phiếu. Trọng số nào đúng?
3. Tính PENDING, tuổi chờ lớn nhất và START-DATA cho từng đơn vị/toàn tập.
4. Tính WRONG-FIRST từng đơn vị/toàn tập. A2 nằm nhóm cấp kỳ vọng nào? Cấp hiện tại đã đúng có làm mất lỗi không?
5. INPUT-ERROR có bao nhiêu, nhóm nào? Nếu tính tỷ lệ lỗi đầu vào trên toàn tập tiếp nhận thì dùng mẫu số nào và vì sao không thay WRONG-FIRST?
6. Có đủ dữ kiện kết luận DV-B làm việc kém, hệ thống đã cải thiện hoặc một ngưỡng chờ đã đạt không?

### C. Phân đoạn và tổng hợp

1. Tính số phiếu, số đủ mốc, tổng chờ và WAIT theo cấp kỳ vọng trưởng bộ phận/giám đốc.
2. Nếu nhóm theo cấp thực ban đầu, A2 có thuộc cùng nhóm như cấp kỳ vọng không? Cần đổi tên/nguồn thế nào?
3. Một phiếu chuyển đơn vị sau khi tiếp nhận: có nên để báo cáo quá khứ tự đổi đơn vị không? Nêu hai câu hỏi có thể cần hai thuộc tính khác nhau.
4. Nếu một phiếu được gắn hai nhãn công việc, có thể cộng số phiếu của hai nhãn rồi gọi là tổng duy nhất không?
5. Có được lấy trung bình p95 các đơn vị làm p95 toàn bộ không? Cần dữ liệu/phương pháp nào?
6. Nhóm không có phiếu đủ điều kiện đã phân công nên hiển thị WRONG-FIRST/PENDING ra sao? Nhóm có sáu phiếu và không có sai cấp mang nghĩa khác thế nào?

### D. Lịch đo và phiên bản

Dùng lịch minh họa mốc chốt 10:00, bản tạm 10:05, công bố sau đối soát 10:30:

1. Phiếu phân công đúng 09:00 có thuộc nhóm [08:00, 09:00) không? Vì sao dùng biên nửa mở?
2. Khi công bố 10:30, tuổi pending có tự tính đến 10:30 không?
3. Một dashboard cập nhật mỗi năm phút có nhất thiết chỉ hiển thị năm phút dữ liệu không? Phân biệt cửa sổ cố định và cửa sổ trượt.
4. Dùng nhánh A6 được xác nhận lúc 10:12 đã bắt đầu 08:55: tính WAIT DV-A/chung và START-DATA hiệu chỉnh cho mốc 10:00. Các chỉ số nào không đổi?
5. Có thể nói số WAIT hiệu chỉnh thay đổi vì nhóm đã xử lý nhanh hơn sau 10:05 không?
6. Nếu A5 thực sự bắt đầu 10:10, có thể đổi ảnh chụp 10:00 thành đã bắt đầu không? Phân biệt sự kiện mới với bằng chứng đến muộn của sự kiện cũ.

### E. Ghi kế hoạch bàn giao

Chọn ba điểm chưa đủ trong một triển khai thật: nghĩa sự kiện bắt đầu, đơn vị/mốc gắn nhóm, lịch làm việc, nguồn tập phiếu, vòng hiệu chỉnh, người nhận ngoại lệ hoặc ngưỡng ra quyết định.

Với mỗi điểm, ghi câu hỏi cụ thể, phần chỉ số bị ảnh hưởng, đầu ra cần có, vai trò cần xác nhận và trạng thái khi chưa có câu trả lời. Không tự ghi một người đã nhận hoặc một ngày đã cam kết.

Viết thêm điều kiện kiểm chứng cho báo cáo: dữ liệu nguồn và đầu ra, phiên bản, bộ ca biên/thiếu/trùng, phép tính và cách giữ kết quả trước/sau sửa. Chưa thực hiện thì không ghi đã đạt.

### F. Áp dụng cho hai ca độc lập

**Hoàn tiền:** đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, lần thứ hai gửi trùng. Bổ sung giả định học tập RF-01/RF-02 là hai ý định hợp lệ riêng, bản gửi lại giữ cùng RF-02/cùng nội dung, hai ý định hoàn thành đúng một lần và không có phí/điều chỉnh khác.

- Chọn đối tượng đếm/khóa cho tổng hoàn; tính tổng đúng/giá trị còn lại và số sai nếu cộng bản gửi lại.
- Cùng một giá trị 200.000 đồng có đủ chứng minh cùng ý định trong mọi trường hợp không?
- Nếu muốn đo độ trễ hoàn, cần những mốc/nguồn/phạm vi nào mà dữ kiện hiện tại chưa cung cấp?

**Giao hàng:** một vận đơn có danh mục kỳ vọng S1/S2/S3; lúc 08:35 bên nhận có S1 và hai bản S3 cùng nội dung, S2 đến 08:40. Giả định eventId ổn định/duy nhất trong vận đơn, danh mục đầy đủ, các mốc cùng ngày/múi giờ.

- Tính bản nhận, sự kiện duy nhất, bản nhận lại, cặp chưa thấy và bao phủ nhận tại 08:35.
- Cập nhật lượt sau 08:40 có được sửa hồi tố kết quả trước không?
- Nếu vận đơn khác có eventId S1, có gộp với S1 của vận đơn đầu không? Vì sao cần namespace và cặp khóa?
- Dữ liệu nhận có đủ chứng minh đã áp dụng đúng hoặc tính độ trễ đến kết quả đúng không?

Các ca trên không thêm đối tượng vào FORMULA-01, không dùng ngưỡng cấp duyệt 20.000.000 đồng của phiếu để tự đặt chính sách hoàn tiền và không dùng dữ liệu lựa chọn nhà cung cấp/Fit-Gap CRM làm mẫu số tích hợp.

## 15. Gợi ý tự đối chiếu

### A. Tên chỉ số không sửa được mốc hoặc mẫu số sai

Ngày tạo/cập nhật cần được đọc theo nghĩa nguồn; chưa đủ căn cứ thay phân công đầu/bắt đầu thực. Tổng số dòng có thể đếm lịch sử hoặc lần gửi, không phải mã phiếu duy nhất. Phòng ban hiện tại khác đơn vị tại thời điểm tiếp nhận. Chạy mỗi năm phút chỉ mô tả lịch cập nhật, không xác định cửa sổ dữ liệu. Giá trị trống chưa có nghĩa không.

Khung định nghĩa có thể dùng mục 5, cùng phạm vi/nguồn và lịch tại mục 7–10. Nếu nguồn chưa có mốc hoặc chính sách chưa rõ, ghi chờ xác nhận/thiếu bằng chứng, ảnh hưởng đến phép đo và vai trò cần cung cấp; không tự đổi công thức để vẫn có số.

Chiều tốt/xấu phụ thuộc mục tiêu. START-DATA tăng thường cung cấp bằng chứng đầy đủ hơn trong định nghĩa này; WRONG-FIRST tăng là nhiều lỗi hơn trên mẫu số tương ứng. PENDING cần đọc cùng tuổi, tải và trạng thái; một phần trăm không có chiều đánh giá chung chỉ vì là tỷ lệ.

### B. Kết quả chung và theo đơn vị

WAIT: **10, 20, 30, 20, 50, 70 phút** cho A1/A2/A3/A4/B1/B2. Tổng **200**, số phiếu **sáu**, chung **33,33 phút**. DV-A **80/4 = 20**, DV-B **120/2 = 60 phút**. Trọng số bốn/hai là số phiếu tính được, không phải sáu/sáu số phiếu phân công. 40 phút là trung bình hai đơn vị ngang trọng số, đại lượng khác.

PENDING: DV-A **1/6 ≈ 16,67%**, DV-B **4/6 ≈ 66,67%**, chung **5/12 ≈ 41,67%**. Tuổi lớn nhất tương ứng **100, 110, 110 phút**. START-DATA: **4/5 = 80%**, **2/2 = 100%**, chung **6/7 ≈ 85,71%**, không phải trung bình tỷ lệ 90%.

WRONG-FIRST: DV-A **1/6 ≈ 16,67%**, DV-B **0/6 = 0%**, chung **1/12 ≈ 8,33%**. A2 kỳ vọng giám đốc vì đúng 20.000.000 đồng/đủ chứng từ; cấp thực đầu trưởng bộ phận là sai. Sửa hiện tại không xóa lỗi.

INPUT-ERROR là **hai phiếu**, X1 sai tiền, X2 thiếu chứng từ vẫn phân công; một ở mỗi đơn vị. Nếu dùng tập 14 tiếp nhận để tính tỷ lệ lỗi đầu vào, **2/14 ≈ 14,29%** có tên/mẫu số riêng. Không thêm hai phiếu vào WRONG-FIRST để thành 1/14.

Bộ dữ liệu không cho ngưỡng thời gian, lượt trước hoặc các yếu tố giải thích như độ khó/nguồn lực/tải. Chưa kết luận năng lực DV-B kém, tác động do hệ thống hoặc cải thiện. Có căn cứ điều tra các sai lệch đầu vào/cấp và nhóm chờ, với phạm vi quan sát rõ.

### C. Nhóm cần đúng thuộc tính và cộng được

Cấp kỳ vọng trưởng bộ phận có sáu phiếu, ba đủ mốc A1/A4/B1, tổng **80**, WAIT **26,67 phút**. Giám đốc có sáu, ba đủ mốc A2/A3/B2, tổng **120**, WAIT **40 phút**, A6 thiếu mốc. Pending ba ở nhóm trưởng bộ phận và hai ở giám đốc.

Theo cấp thực đầu, A2 ở trưởng bộ phận, khác nhóm kỳ vọng. Cần giữ tên “cấp thực lần đầu” và nguồn lịch sử; không dùng nó thay “cấp kỳ vọng”. Cấp hiện tại là thuộc tính thứ ba.

Đơn vị tại tiếp nhận hỗ trợ phân tích nhóm công việc được tạo ở đâu; đơn vị chịu trách nhiệm hiện tại hỗ trợ điều phối hiện tại. Giữ mốc/thuộc tính đúng, không để thay đổi hiện tại viết lại lịch sử không thông báo.

Hai nhãn có thể chồng lặp, nên tổng số mỗi nhãn không tự là tổng phiếu duy nhất. Cần phép đếm theo khóa hoặc quy tắc phân bổ được xác nhận. Phân vị gộp cần dữ liệu thời lượng/phân bố cùng phương pháp; không lấy trung bình p95 nhóm để suy p95 chung.

Mẫu số không có phần tử: WRONG-FIRST/PENDING **chưa xác định**, báo số lượng và lý do. Nhóm có sáu phiếu, không sai cấp có **0/6 = 0%**, là bằng chứng không có lỗi trong nhóm đó, chưa chứng minh mọi tương lai không lỗi. Hai tình huống không cùng nghĩa.

### D. Mốc chốt không phải giờ bấm xem

09:00 không thuộc [08:00, 09:00); nó thuộc cửa sổ kế tiếp theo cùng quy ước. Biên nửa mở ngăn đếm hai lần ở các cửa sổ liền nhau. Công bố 10:30 không tự đổi chốt 10:00; nếu cần trạng thái 10:30, phải chọn lượt quan sát mới.

Làm mới mỗi năm phút có thể tính lại nhóm cố định, ảnh chụp hiện tại hoặc cửa sổ trượt; cần định nghĩa/nhãn. Không suy cửa sổ từ nhịp công cụ.

Nhánh A6: chờ **30 phút**, DV-A **110/5 = 22 phút**, chung **230/7 ≈ 32,86 phút**. START-DATA DV-A **100%**, chung **100%**; DV-B vẫn 100%. PENDING, WRONG-FIRST, INPUT-ERROR không đổi trong nhánh. Tuổi chờ vẫn theo 10:00 nếu giữ mốc đó.

Đây là bằng chứng bổ sung cho sự kiện A6 trước chốt, không phải công việc nhanh lên sau khi xuất bản. Giữ bản gốc/hiệu chỉnh, nguồn, thời điểm biết và lý do. Không nhận cải thiện dữ liệu thành cải thiện vận hành.

A5 bắt đầu 10:10 là sự kiện sau mốc chốt, không đổi nó thành đã bắt đầu ở 10:00. Bản sau 10:10 phản ánh trạng thái mới; không sửa hồi tố nghĩa mốc cũ. Nếu nguồn chứng minh trước đó đã ghi sai một sự kiện cũ, đó mới là nhánh hiệu chỉnh và cần lịch sử riêng.

### E. Đầu ra của một điểm mở cần đủ để tiếp tục

Ví dụ nghĩa bắt đầu:

> Chưa xác nhận thao tác nào đại diện người duyệt thực sự bắt đầu xem xét; không thể lấy tải nền danh sách làm mốc chỉ vì đã có timestamp. Cần chủ quy trình/người duyệt cùng kỹ thuật/dữ liệu xác nhận sự kiện, điều kiện ghi và nguồn đối soát. WAIT/START-DATA và các kịch bản liên quan còn phụ thuộc đầu ra này; chủ cụ thể/thời hạn chưa có thì ghi chờ phân công.

Với lịch làm việc, cần lịch/múi giờ, ca/nghỉ và quy tắc khoảng ngoài giờ; với nguồn tập phiếu, cần tập độc lập/khóa/phạm vi và cách lấy đủ; với hiệu chỉnh, cần thời điểm chốt/công bố, nguồn xác nhận, người kiểm chứng và lịch sử phiên bản. Những điều đó không thể được thay bằng một nhãn “báo cáo tự động”.

Kiểm chứng trên dữ liệu mẫu có thể tự tính và đầu ra triển khai, cùng bản/cấu hình/nguồn. Giữ các ca biên, thiếu, sửa, trùng, nhóm rỗng, nhóm chồng lặp và mốc lịch. Trước thực hiện ghi kế hoạch/chưa chạy; sau đó kết luận đúng bằng chứng và phạm vi.

### F. Đúng khóa, đơn vị và tầng kết quả ở các ca khác

Hoàn tiền: tổng đúng **500.000 đồng**, còn **400.000 đồng**. Nếu cộng bản gửi lại, tổng sai **700.000 đồng**, còn **200.000 đồng**. Đối tượng là hai ý định/kết quả hoàn cuối đã được xác nhận, không phải ba lần truyền. Cùng số tiền không tự chứng minh cùng ý định trong mọi trường hợp; dữ kiện của ca đã xác định lần sau cùng RF-02.

Cần mốc bắt đầu/kết thúc có ý nghĩa, nguồn xác nhận kết quả tài chính, đồng hồ, trạng thái chưa biết và tiêu chí thời hạn nếu muốn đo độ trễ. Chưa có trong dữ kiện thì không tính hoặc kết luận đúng hạn. Timeout chưa chứng minh chưa hoàn; giữ mã/nguồn và trách nhiệm đối soát trước hành động tiếp theo theo hợp đồng.

Giao hàng **08:35**: **ba bản nhận**, **hai sự kiện duy nhất**, **một bản nhận lại** S3, **S2 chưa thấy**. Bao phủ nhận **2/3 ≈ 66,67%**. Sau 08:40 có **bốn bản nhận**, **ba sự kiện duy nhất**, bao phủ **100%** ở lượt mới; giữ lịch sử nhận muộn và mốc cũ.

Cùng S1 ở vận đơn khác không tự là cùng sự kiện. Cần cặp vận đơn/eventId và namespace theo hợp đồng. Dữ liệu nhận chỉ cho biết tiếp nhận trong phạm vi; cần nguồn tác động/nội dung/mốc để xác nhận áp dụng đúng và độ trễ đến kết quả đúng. Không gọi nhận đủ là mọi công việc hoàn tất.

## 16. Mẫu bàn giao định nghĩa công thức và lịch đo

| Mục | Nội dung hoàn thiện cho một chỉ số |
|---|---|
| Câu hỏi/mục tiêu | Công việc/kết quả, người sử dụng số và quyết định cần hỗ trợ |
| Mã/phiên bản | Định nghĩa, nguồn/quy tắc, hiệu lực và lịch sử thay đổi |
| Đối tượng/cấp hạt | Khóa duy nhất, namespace, ý nghĩa một dòng và quan hệ với nguồn |
| Tập dữ liệu | Điều kiện thuộc nhóm, cửa sổ chọn, nguồn kỳ vọng và phép đối soát hai chiều |
| Công thức | Tử/mẫu, tổng hợp, trọng số, phân vị nếu dùng và xử lý nhóm rỗng |
| Đơn vị | Đơn vị gốc/tính/hiển thị, quy đổi, độ chính xác và làm tròn |
| Mốc | Sự kiện đầu/cuối, nguồn đồng hồ, lịch, múi giờ và mốc chốt |
| Phân đoạn | Thuộc tính/mốc gắn nhóm, nhóm chưa biết, khả năng chồng lặp và điều kiện cộng |
| Nhịp đo | Thu nhận, cập nhật, công bố, xem xét hành động và cách gắn nhãn bản tạm/chốt |
| Ngoại lệ/hiệu chỉnh | Trùng, sửa, pending, thiếu mốc, xung đột, đến muộn và phiên bản kết quả |
| Ngưỡng/hành động | Căn cứ nếu đã xác nhận, chiều đánh giá, đầu mối và quyền xử lý |
| Kiểm chứng | Bộ dữ liệu tự tính, nguồn đầu vào/đầu ra, ca biên/nhóm và bằng chứng |
| Giới hạn | Mẫu/điều kiện chưa bao phủ, dữ liệu chưa đủ, điều không được suy ra |
| Trách nhiệm | Người xác nhận nghĩa, cung cấp, thực hiện, kiểm chứng và tiếp nhận vấn đề |

Một định nghĩa dùng được giữ nguyên ý nghĩa khi dữ liệu có sửa, trùng, thiếu hoặc đến muộn. Người đọc biết một con số được tính trên ai, theo mốc nào, với đơn vị và cách tổng hợp nào; người thực hiện biết lịch, nguồn và trách nhiệm. Khi những phần đó rõ, chỉ số mới có thể hỗ trợ đối thoại và quyết định thay vì tạo thêm những con số giống tên nhưng khác nghĩa.
