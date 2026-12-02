# Thiên lệch dữ liệu, công bằng và nhóm người có thể bị ảnh hưởng

Một thuật toán có thể thực hiện đúng các phép toán, vượt qua tất cả bài kiểm thử kỹ thuật, nhưng vẫn tạo ra kết quả thiếu công bằng. Hãy hình dung hệ thống gợi ý khóa học dựa vào lịch sử đăng nhập. Người dùng có kết nối Internet ổn định thường đăng nhập nhiều hơn, nên được gợi ý các khóa nâng cao. Người học thường tải tài liệu về để học ngoại tuyến có thể bị đánh giá nhầm là ít quan tâm, dù năng lực và nhu cầu của họ không kém. Lỗi ở đây không nhất thiết nằm trong phép tính: nó có thể bắt đầu từ **cách đo lường và đại diện cho thực tế bằng dữ liệu**.

Chủ đề này thuộc **trách nhiệm nghề nghiệp** trong khoa học máy tính. Để thiết kế hệ thống đáng tin cậy, người làm nghề phải liên kết tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với thực tế sử dụng. Các quyết định về cơ sở dữ liệu, hệ điều hành, mạng và cách vận hành cũng quyết định ai được phục vụ tốt, ai bị bỏ sót và ai có thể khiếu nại khi sai sót xảy ra.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích thiên lệch (bias) của dữ liệu và kết quả thuật toán; phân biệt thiên lệch với sai số ngẫu nhiên và với khác biệt thực tế giữa các nhóm.
2. Nhận diện các điểm hình thành thiên lệch trong quy trình thu thập, gán nhãn, lưu trữ, xử lý, huấn luyện, đánh giá và vận hành hệ thống.
3. Xác định nhóm có thể chịu tác động bất lợi, kể cả những người không xuất hiện trong tập dữ liệu.
4. Tính và diễn giải một số chỉ số công bằng cơ bản, hiểu giới hạn và đánh đổi của từng chỉ số.
5. Đề xuất cách kiểm tra, giảm thiểu thiên lệch và thiết lập trách nhiệm giải trình với dữ liệu cùng thuật toán.

## 2. Khái niệm nền tảng

### 2.1. Thiên lệch là gì?

Trong bài này, **thiên lệch dữ liệu** là sự lệch có hệ thống giữa dữ liệu mà hệ thống thu thập, biểu diễn hoặc sử dụng và đặc điểm của người, hiện tượng hoặc mục tiêu mà nó cần phản ánh. Thiên lệch có thể khiến một số nhóm thường xuyên bị dự đoán sai, nhận ít cơ hội hoặc gánh nhiều rủi ro hơn.

Không phải mọi khác biệt quan sát được đều chứng minh có thiên lệch. Nếu hai nhóm có tỷ lệ hoàn thành khóa học khác nhau, trước tiên phải xem dữ liệu có đầy đủ, hai nhóm có cùng điều kiện học, chỉ số “hoàn thành” được định nghĩa thế nào và chênh lệch có đáng tin cậy hay không. Ngược lại, hai nhóm có tỷ lệ nhận kết quả giống nhau cũng chưa đủ để kết luận hệ thống công bằng.

Phân biệt ba khái niệm dễ nhầm:

| Khái niệm | Đặc điểm | Ví dụ |
|---|---|---|
| Sai số ngẫu nhiên | Dao động không có hướng cố định, thường giảm khi có nhiều quan sát phù hợp | Độ trễ mạng thay đổi khiến thời điểm ghi nhận lệch vài giây |
| Thiên lệch có hệ thống | Sai khác có xu hướng lặp lại theo một cơ chế | Hồ sơ nộp tại quầy luôn được nhập chậm hơn hồ sơ trực tuyến |
| Khác biệt thực tế | Các nhóm thật sự khác nhau ở một đặc điểm có liên quan đến mục tiêu | Nhu cầu sử dụng lớp học ban ngày khác nhau giữa người làm theo ca và người có giờ làm cố định |

**Công bằng (fairness)** là việc đánh giá cách một hệ thống phân chia cơ hội, lợi ích, rủi ro và gánh nặng giữa những người liên quan. Công bằng là khái niệm có yếu tố đạo đức, pháp lý và bối cảnh; không tồn tại một công thức toán học duy nhất giải quyết đúng mọi bài toán.

Một hệ thống phân loại chính xác trên toàn bộ dữ liệu có thể vẫn có lỗi nghiêm trọng ở một nhóm nhỏ. Vì thế, **độ chính xác tổng thể** và **đánh giá công bằng giữa các nhóm** là hai câu hỏi có liên quan nhưng không thay thế được nhau.

### 2.2. Nhóm có thể bị ảnh hưởng

Nhóm có thể bị ảnh hưởng không chỉ là nhóm được đặt tên trong dữ liệu. Tùy bài toán, cần xem xét:

- **Người trực tiếp sử dụng:** người nhận đề xuất, điểm số, thông báo hoặc quyết định.
- **Người bị quyết định nhưng không trực tiếp thao tác:** ứng viên được chấm hồ sơ, bệnh nhân có hồ sơ được phân loại, người dân có yêu cầu được sắp thứ tự.
- **Người khó tiếp cận dịch vụ:** người có đường truyền yếu, dùng thiết bị cũ, dùng công nghệ hỗ trợ, ít kỹ năng số hoặc không có tài khoản.
- **Người nằm trong nhóm ít quan sát:** nhóm có rất ít mẫu, sinh sống ở vùng ít dữ liệu hoặc có đặc điểm kết hợp hiếm gặp.
- **Người chịu tác động gián tiếp:** gia đình, người chăm sóc, nhân viên hỗ trợ, tổ chức tiếp nhận kết quả và cộng đồng.

Các đặc điểm cần cân nhắc có thể bao gồm khả năng tiếp cận công nghệ, khu vực sinh sống, ngôn ngữ, hoàn cảnh kinh tế, tuổi tác, tình trạng khuyết tật và các đặc điểm khác có liên quan, tùy mục đích đánh giá. Một số đặc điểm là dữ liệu nhạy cảm hoặc chịu giới hạn xử lý theo quy định: **không được tự ý thu thập chỉ vì muốn phân tích công bằng**. Cần xác định mục đích, cơ sở xử lý phù hợp, bảo vệ dữ liệu và cách đánh giá thay thế khi không thể sử dụng thông tin đó.

### 2.3. Thiên lệch, bất bình đẳng và phân biệt đối xử

Thiên lệch kỹ thuật có thể tạo ra hậu quả bất lợi, nhưng việc xác định một hành vi có phải phân biệt đối xử theo pháp luật hay không đòi hỏi xem xét quy định và sự kiện cụ thể. Ngược lại, một kết quả có vẻ hợp lệ về mặt kỹ thuật vẫn cần được kiểm tra nếu nó liên tục tạo bất lợi cho một nhóm mà không có lý do phù hợp.

Ví dụ, hai người có năng lực tương đương nhưng hệ thống chỉ nhìn thấy số giờ trực tuyến: người học ngoại tuyến có thể bị xếp thấp hơn. Đây là dấu hiệu cần điều tra **độ phù hợp của biến đo lường**, không đủ cơ sở để tự động quy kết ý định của người phát triển.

## 3. Thiên lệch xuất hiện ở những đâu?

Thiên lệch có thể bắt đầu từ yêu cầu sản phẩm và tiếp tục tích lũy sau khi triển khai:

~~~mermaid
flowchart TD
    A["Mục tiêu và quy tắc lựa chọn"] --> B["Ai có thể tạo ra dữ liệu?"]
    B --> C["Thu thập và biểu diễn dữ liệu"]
    C --> D["Làm sạch, gán nhãn, kết hợp dữ liệu"]
    D --> E["Thiết kế thuật toán, mô hình hoặc quy tắc"]
    E --> F["Đánh giá theo các nhóm phù hợp"]
    F --> G["Triển khai trên thiết bị và hạ tầng thực"]
    G --> H["Kết quả tác động đến con người"]
    H --> I["Hành vi mới, dữ liệu mới"]
    I --> B
~~~

| Dạng thiên lệch | Cơ chế thường gặp | Minh họa | Câu hỏi kiểm tra |
|---|---|---|---|
| Thiên lệch chọn mẫu | Người có dữ liệu không đại diện cho người cần phục vụ | Chỉ khảo sát người có tài khoản và Internet ổn định | Ai không có khả năng tham gia lấy mẫu? |
| Thiên lệch bao phủ | Một phần đối tượng không đi vào hệ thống ghi nhận | Đăng ký qua điện thoại không được đồng bộ vào ứng dụng | Có kênh hoặc nhóm nào bị bỏ sót? |
| Thiên lệch đo lường | Biến được ghi nhận không phản ánh đúng khái niệm cần đo | Dùng số lần nhấp để suy ra chất lượng học tập | Biến này có cùng ý nghĩa giữa các nhóm không? |
| Thiên lệch gán nhãn | Nhãn chứa đánh giá chủ quan hoặc sai sót có hệ thống | “Không tích cực” được gán cho người học ngoại tuyến | Ai gán nhãn, dựa vào tiêu chí nào? |
| Thiên lệch lịch sử | Dữ liệu quá khứ phản ánh điều kiện cơ hội không đồng đều | Học viên ở khu vực có ít lớp thường ít chứng chỉ | Có đang biến thiếu cơ hội trước đây thành quy tắc tương lai? |
| Thiên lệch qua biến đại diện | Biến tưởng trung tính lại tương quan với đặc điểm cần bảo vệ | Mã bưu chính đại diện gián tiếp cho điều kiện sống | Biến có liên quan hợp lý đến mục tiêu không? |
| Thiên lệch do thiếu dữ liệu | Giá trị thiếu nhiều hơn hoặc khác nguyên nhân ở một nhóm | Số điện thoại thiếu vì người dùng không có SIM cá nhân | Giá trị thiếu có thật sự ngẫu nhiên không? |
| Thiên lệch đánh giá | Tập thử nghiệm, chỉ số hoặc điều kiện thử chưa phù hợp | Chỉ thử mạng nhanh và máy đời mới | Kết quả ở môi trường thực có khác không? |
| Thiên lệch phản hồi | Đầu ra của hệ thống tác động dữ liệu thu vào về sau | Khóa được gợi ý nhiều có thêm lượt nhấp nên lại được gợi ý | Có vòng lặp tự khuếch đại không? |

Những dạng này có thể xuất hiện đồng thời. Một mô hình gợi ý được huấn luyện bằng dữ liệu chọn mẫu lệch, gán nhãn chưa phù hợp và đo bằng chỉ số tổng hợp có thể vẫn đạt kết quả rất đẹp trong báo cáo nội bộ.

### 3.1. Những người không xuất hiện trong bảng dữ liệu

Giả sử nhà phát triển đo mức hài lòng bằng biểu mẫu xuất hiện sau khi người dùng hoàn tất đăng ký. Người không truy cập được trang hoặc bỏ dở giữa chừng sẽ không nhận biểu mẫu. Kết quả “95% người trả lời hài lòng” chỉ mô tả nhóm đã đến được cuối quy trình và phản hồi, không chứng minh 95% người cần dịch vụ đều hài lòng.

Đây là **thiên lệch sống sót/chọn lọc**: quan sát kết quả của người vượt qua các bước trước, bỏ quên người không vượt qua. Một cách khắc phục là xem thêm dữ liệu thất bại, kênh hỗ trợ, phỏng vấn người không hoàn tất và điều kiện tiếp cận của nhóm chưa có tài khoản.

### 3.2. Giá trị thiếu không nhất thiết mang cùng ý nghĩa

Ví dụ trường **số buổi đăng nhập**:

| Người học | Buổi đăng nhập được ghi | Thực tế |
|---|---:|---|
| An | 20 | Học và làm bài trực tuyến |
| Bình | 4 | Tải bài xuống, học ngoại tuyến, chỉ đăng nhập để nộp bài |
| Chi | Không có dữ liệu | Bản ghi chưa đồng bộ do mạng ngắt |

Nếu thay mọi giá trị thiếu bằng 0 và xem “đăng nhập nhiều = học tốt”, hệ thống có thể đánh giá thấp Bình và Chi theo hai cơ chế khác nhau. Về thiết kế dữ liệu, **không ghi nhận**, **đã ghi nhận bằng 0**, và **không áp dụng** là các trạng thái khác nhau. Để phân biệt đúng, có thể cần thêm trạng thái nguồn dữ liệu hoặc lý do thiếu thay vì thêm một giá trị giả.

### 3.3. Thiên lệch qua cách kết hợp dữ liệu

Khi nối bảng học viên với bảng hoạt động trực tuyến bằng phép **INNER JOIN**, chỉ các học viên có bản ghi ở cả hai bảng được giữ lại. Người chưa có hoạt động, hoạt động ngoại tuyến hoặc bản ghi bị lỗi có thể biến mất khỏi tập phân tích.

Giả sử bảng học viên có 1.000 người nhưng sau phép nối chỉ còn 750. Việc tiếp tục phân tích mà không đối chiếu 250 hồ sơ bị loại có thể làm kết quả lệch. Không có phép nối nào luôn đúng: **LEFT JOIN** có thể giữ danh sách đầy đủ hơn nhưng sinh giá trị NULL cần được xử lý chính xác. Người làm dữ liệu phải hiểu tính chất nghiệp vụ của mỗi phép nối, không chỉ cú pháp truy vấn.

### 3.4. Thiên lệch do điều kiện vận hành

Thuật toán chạy trên máy chủ có thể giống nhau cho mọi người, nhưng kết quả cuối cùng chịu ảnh hưởng của thiết bị, hệ điều hành, trình duyệt, băng thông, thời điểm gửi yêu cầu, giới hạn tốc độ và khả năng khôi phục khi mất kết nối. Ví dụ, một bộ đếm thời gian đăng ký chỉ đặt ở trình duyệt có thể không phản ánh chính xác thời điểm máy chủ ghi nhận; cơ chế thử lại có thể khiến một hồ sơ tạo hai bản ghi.

Vì vậy, kiểm thử công bằng cần có kiểm thử hệ thống và mạng thực tế, kiểm tra sự kiện bị mất, gửi trùng và trạng thái không nhất quán. Đó là mối liên hệ trực tiếp giữa công bằng với nền tảng hệ điều hành, mạng và cơ sở dữ liệu.

## 4. Ví dụ xuyên suốt: xét duyệt hỗ trợ học tập bằng thuật toán

Một trung tâm học tập có nguồn hỗ trợ hạn chế và muốn dùng phần mềm **đề xuất thứ tự xem xét hồ sơ**. Mục tiêu hợp lý là hỗ trợ nhân viên tìm hồ sơ cần xử lý; quyết định cuối cùng về quyền lợi cần có quy trình được phê duyệt, giải thích và xem xét lại phù hợp.

Nếu dữ liệu quá khứ chủ yếu gồm học viên có kết nối tốt, mô hình có thể xem “số lần đăng nhập” là tín hiệu tích cực. Khi triển khai toàn cộng đồng, nhóm học ngoại tuyến dễ có điểm thấp dù có nhu cầu hỗ trợ cao. Nếu nhân viên dùng điểm số như kết luận chắc chắn, thiên lệch từ dữ liệu sẽ biến thành khác biệt trong cơ hội được xem xét.

### 4.1. Xác định mục tiêu đúng

Cần phân biệt các bài toán:

| Mục tiêu giả định | Đầu ra có thể tạo | Câu hỏi phải trả lời |
|---|---|---|
| Tìm hồ sơ thiếu thông tin | Danh sách cần bổ sung | Trường nào thực sự bắt buộc, có đường bổ sung ngoại tuyến không? |
| Xác định hồ sơ đủ điều kiện | Kết quả đối chiếu điều kiện đã công bố | Điều kiện có được áp dụng nhất quán, có ngoại lệ được xác nhận không? |
| Ưu tiên hỗ trợ theo nhu cầu | Thứ tự tham khảo cho người xét duyệt | “Nhu cầu” đo bằng gì, ai định nghĩa và kiểm tra? |
| Dự báo người học có nguy cơ bỏ học | Cảnh báo để chủ động hỗ trợ | Cảnh báo dẫn đến giúp đỡ hay khiến người học bị từ chối? |

**Cùng một điểm số có thể gây hậu quả rất khác tùy hành động đi kèm.** Một dự báo dùng để mời người học nhận trợ giúp phải được đánh giá khác với dự báo dùng để cắt cơ hội. Vì vậy, không thể chỉ hỏi “mô hình chính xác bao nhiêu?” mà bỏ qua tác động của quyết định.

### 4.2. Các bên có thể chịu ảnh hưởng

| Nhóm | Khả năng gặp bất lợi | Cách kiểm tra |
|---|---|---|
| Người học ít trực tuyến | Số lần đăng nhập thấp dù vẫn học | Đối chiếu với bài tập, tiến độ ngoại tuyến và phản hồi |
| Người dùng mạng yếu | Thiếu dữ liệu, nộp hồ sơ thất bại | Thử trên mạng chậm, ghi nhận tỷ lệ lỗi và kênh hỗ trợ |
| Người dùng công nghệ hỗ trợ | Biểu mẫu khó nhập hoặc thời hạn không phù hợp | Kiểm thử bàn phím, trình đọc màn hình và tương tác thực tế |
| Người mới tham gia | Ít lịch sử hơn người dùng lâu năm | Đánh giá trường hợp thiếu lịch sử và cách mặc định |
| Người ở khu vực ít cơ hội học | Ít chứng chỉ trước đây | Xem xét chênh lệch cơ hội, tránh coi số chứng chỉ là toàn bộ năng lực |
| Người có nhiều đặc điểm giao nhau | Bị ảnh hưởng kết hợp mà từng phân tích riêng lẻ không thấy | Kiểm tra nhóm giao nhau khi đủ dữ liệu và có cơ sở xử lý phù hợp |
| Nhân viên và người xét duyệt | Tin quá mức vào điểm tự động | Theo dõi mức độ đồng ý mù quáng, đào tạo cách phát hiện sai |

Điều quan trọng là đặt câu hỏi **ai thiếu quyền xuất hiện và phản hồi trong dữ liệu**. Nhóm không nhận được đề xuất hoặc chưa từng đăng ký cũng có thể đang chịu tác động của thiết kế.

## 5. Đo lường công bằng bằng những chỉ số nào?

Chỉ số là công cụ quan sát một khía cạnh của hệ thống; không có chỉ số nào tự chứng minh mọi khía cạnh công bằng.

Xét một bộ phân loại giả định, dự đoán “nên chuyển hồ sơ sang vòng hỗ trợ ưu tiên” (dương tính) hay “không chuyển” (âm tính). Kết quả chuẩn để đánh giá được xác minh riêng theo một tiêu chí nghiệp vụ đáng tin cậy. Đây là ví dụ học thuật với số liệu giả định; chưa phải dữ liệu thật và không đề xuất dùng thuật toán để tự quyết định quyền lợi.

### 5.1. Ma trận nhầm lẫn

| Thực tế / Dự đoán | Dự đoán dương tính | Dự đoán âm tính |
|---|---|---|
| Thực tế dương tính | TP: dương tính đúng | FN: bỏ sót trường hợp cần hỗ trợ |
| Thực tế âm tính | FP: gợi ý nhầm cần hỗ trợ | TN: âm tính đúng |

Ý nghĩa của **FP** và **FN** phụ thuộc bài toán. Trong dịch vụ hỗ trợ, một FP có thể làm tăng công việc xét duyệt; một FN có thể khiến người thực sự cần hỗ trợ bị bỏ sót. Trong bài toán khác, chi phí của hai loại lỗi có thể đảo ngược. Không thể chọn ngưỡng phân loại chỉ từ độ chính xác mà không xét hậu quả.

### 5.2. Ví dụ số học cho hai nhóm

Giả sử có 200 hồ sơ được đánh giá; mỗi nhóm A và B có 100 hồ sơ. Các nhóm được đặt tên trung tính để trình bày cách tính, không đại diện cho bất kỳ cộng đồng thật nào.

| Nhóm | TP | FN | FP | TN | Tổng | Thực tế cần hỗ trợ |
|---|---:|---:|---:|---:|---:|---:|
| A | 32 | 8 | 12 | 48 | 100 | 40 |
| B | 12 | 8 | 8 | 72 | 100 | 20 |
| **Tổng** | **44** | **16** | **20** | **120** | **200** | **60** |

Các chỉ số:

- **Tỷ lệ được chọn (selection rate):** (TP + FP) / tổng hồ sơ.
- **Độ nhạy (true positive rate, TPR hoặc recall):** TP / (TP + FN), là tỷ lệ trường hợp thật sự cần hỗ trợ được phát hiện.
- **Tỷ lệ dương tính giả (false positive rate, FPR):** FP / (FP + TN), là tỷ lệ trường hợp không thuộc diện cần hỗ trợ nhưng bị chọn nhầm.
- **Độ chính xác của dự đoán dương tính (precision, PPV):** TP / (TP + FP), là tỷ lệ trường hợp thật sự cần hỗ trợ trong những hồ sơ được chọn.
- **Accuracy:** (TP + TN) / tổng hồ sơ.

Tính từ bảng:

| Chỉ số | Nhóm A | Nhóm B | Diễn giải |
|---|---:|---:|---|
| Tỷ lệ được chọn | 44% | 20% | Người nhóm A được đưa vào danh sách thường xuyên hơn |
| TPR | 80% | 60% | Nhóm B bị bỏ sót nhiều hơn trong số người thực sự cần hỗ trợ |
| FPR | 20% | 10% | Nhóm A được chọn nhầm với tỷ lệ cao hơn |
| Precision | 72,7% | 60% | Một phần hồ sơ được chọn ở cả hai nhóm không thực sự thuộc diện ưu tiên |
| Accuracy | 80% | 84% | Accuracy nhóm B cao hơn, dù TPR của B thấp hơn |

Trên toàn bộ 200 hồ sơ, accuracy là (44 + 120) / 200 = **82%**. Chỉ nhìn con số 82% sẽ che khuất chênh lệch TPR là **20 điểm phần trăm** giữa hai nhóm.

### 5.3. Tự tính chỉ số bằng Python

Đoạn mã dưới đây minh họa cách tính từ các số đếm đã tổng hợp. Nếu mẫu số bằng 0, hàm trả về **None** để báo chỉ số không xác định; không thay mặc định bằng 0%.

~~~python
def ti_le(tu_so, mau_so):
    return None if mau_so == 0 else tu_so / mau_so


def danh_gia(tp, fn, fp, tn):
    tong = tp + fn + fp + tn
    return {
        "selection_rate": ti_le(tp + fp, tong),
        "tpr": ti_le(tp, tp + fn),
        "fpr": ti_le(fp, fp + tn),
        "precision": ti_le(tp, tp + fp),
        "accuracy": ti_le(tp + tn, tong),
        "sample_size": tong,
    }


nhom_a = danh_gia(tp=32, fn=8, fp=12, tn=48)
nhom_b = danh_gia(tp=12, fn=8, fp=8, tn=72)

for ten, ket_qua in [("A", nhom_a), ("B", nhom_b)]:
    print(ten, ket_qua)
~~~

Một chương trình triển khai thật cần kiểm tra tính đúng của nhãn chuẩn, nguồn số đếm, cách chọn nhóm, mẫu dữ liệu, thời gian đo và quyền truy cập thông tin; mã tính chỉ số không tự bảo đảm rằng kết luận là đúng.

### 5.4. Một số tiêu chí công bằng thường gặp

| Tiêu chí | Điều muốn so sánh | Khi nào có thể hữu ích | Giới hạn |
|---|---|---|---|
| **Demographic parity** (ngang bằng tỷ lệ chọn) | Tỷ lệ nhận kết quả dương tính giữa các nhóm | Sàng lọc chênh lệch về phân bổ cơ hội | Không xét ai thực sự đáp ứng tiêu chí |
| **Equal opportunity** (cơ hội bình đẳng theo TPR) | TPR giữa các nhóm | Cần tránh bỏ sót một nhóm người đủ điều kiện | Không trực tiếp kiểm soát FP |
| **Equalized odds** | Cả TPR và FPR giữa các nhóm | Muốn so sánh hai loại lỗi theo nhóm | Có thể xung đột với mục tiêu khác và bị ảnh hưởng bởi kích thước mẫu |
| **Predictive parity** | Precision hoặc PPV giữa các nhóm | Quan tâm độ tin cậy của kết quả dương tính | Không bảo đảm TPR hoặc FPR bằng nhau |
| **Calibration** | Với người được gán cùng một mức điểm, tần suất kết quả thực có tương ứng không? | Điểm xác suất dùng làm thông tin hỗ trợ quyết định | Không có nghĩa hai nhóm được chọn với tỷ lệ bằng nhau |
| **Individual fairness** | Người giống nhau về đặc điểm liên quan được đối xử tương tự | Kiểm tra tính nhất quán theo trường hợp | Rất khó xác định thế nào là “giống nhau” một cách hợp lý |

Trong ví dụ trên, nhóm A và B **không thỏa ngang bằng tỷ lệ chọn, equal opportunity hay equalized odds** theo các số liệu quan sát. Kết luận đó chỉ nói về các chỉ số đã định nghĩa cho mẫu giả định; chưa đủ để xác định nguyên nhân hoặc cách sửa.

### 5.5. Vì sao không có một thước đo vạn năng?

Nếu tỷ lệ trường hợp thực sự cần hỗ trợ khác nhau giữa các nhóm và dự đoán chưa hoàn hảo, một số yêu cầu như cân bằng các tỷ lệ lỗi và duy trì cùng độ tin cậy dự đoán có thể không đồng thời đạt được. Việc dùng nhiều tiêu chí có thể tạo ra đánh đổi; từng bài toán phải xác định mục tiêu, hậu quả của FP/FN và ràng buộc hợp pháp trước khi chọn chỉ số.

Không nên áp dụng máy móc mục tiêu “mọi nhóm phải có tỷ lệ kết quả giống nhau”. Chẳng hạn, một hệ thống phân bổ theo **nhu cầu thực sự** có thể hợp lý khi tỷ lệ được chọn khác nhau nếu có cơ sở đầy đủ, phù hợp và không phản ánh việc đo lường thiếu công bằng. Ngược lại, tỷ lệ tổng thể tương đương có thể che giấu việc một nhóm cần hỗ trợ nhiều hơn nhưng bị bỏ sót.

Các chỉ số liên quan đến quyết định có ngưỡng (như TPR, FPR, precision) phải được tính tại **ngưỡng đang dùng trong vận hành**. Thay ngưỡng làm các chỉ số thay đổi, dù thuật toán chấm điểm không đổi.

## 6. Những giới hạn thống kê dễ dẫn đến kết luận sai

### 6.1. Kích thước mẫu nhỏ

Nếu một nhóm chỉ có 5 trường hợp thực sự dương tính, việc phát hiện đúng 4 trường hợp tạo TPR = 80%; chỉ cần một trường hợp thay đổi, TPR có thể trở thành 60% hoặc 100%. Khi nhóm nhỏ, chỉ số dao động mạnh. Cần báo số mẫu ở mẫu số, xem khoảng không chắc chắn phù hợp và tránh công bố tỷ lệ như kết luận chắc chắn.

Đối với nhóm rất nhỏ hoặc đặc điểm nhạy cảm, công bố bảng chi tiết còn có nguy cơ tiết lộ cá nhân. Cần kết hợp đánh giá trong môi trường bảo mật, ngưỡng công bố thích hợp, tổng hợp ở mức phù hợp và xem xét định tính; không mặc định “càng chia nhóm nhỏ càng tốt”.

### 6.2. Kết luận tổng hợp có thể che khuất bất lợi

Giả sử hệ thống được đánh giá bằng accuracy chung. Nếu 90% hồ sơ thuộc nhóm đông và mô hình làm tốt nhóm đó, accuracy tổng thể có thể cao dù nhóm còn lại bị bỏ sót nhiều. Đây là lý do cần báo cáo **theo nhóm và theo bối cảnh** thay vì chỉ báo cáo trung bình.

Ngoài ra, tỷ lệ của các nhóm có thể thay đổi khi so sánh trong từng loại hồ sơ với khi gộp tất cả loại hồ sơ. Hiện tượng thay đổi hoặc đảo chiều khi tổng hợp, thường được gọi là **nghịch lý Simpson**, nhắc chúng ta kiểm tra biến gây nhiễu như mức độ khó, thời điểm, khu vực hoặc kênh tiếp nhận trước khi kết luận nguyên nhân.

### 6.3. Nhãn chuẩn có thể sai hoặc chịu thiên lệch

“Thực tế cần hỗ trợ” không phải lúc nào cũng có thể quan sát trực tiếp. Nếu nhãn chuẩn được tạo từ quyết định lịch sử của người xét duyệt, nó có thể mang theo hạn chế hoặc thành kiến trước đó. Đạt TPR cao theo nhãn sai không chứng minh hệ thống đối xử công bằng với nhu cầu thực tế.

Để cải thiện chất lượng đánh giá, cần mô tả rõ quy trình gán nhãn, kiểm tra mức thống nhất giữa người gán nhãn khi thích hợp, đánh giá hồ sơ tranh chấp và cung cấp cơ chế sửa nhãn.

### 6.4. Dữ liệu tương quan không cho biết nguyên nhân

Nếu nhóm ở khu vực A có tỷ lệ hoàn thành thấp hơn, không thể suy ra ngay nguyên nhân là năng lực thấp. Khác biệt có thể liên quan thời lượng làm việc, băng thông, số lần ngừng dịch vụ, mức hỗ trợ hoặc khả năng truy cập nội dung. Cần tránh suy luận quan hệ nhân quả từ một bảng so sánh đơn giản.

Việc thêm một đặc điểm vào mô hình vì nó tương quan với nhãn không đủ để chứng minh đặc điểm ấy **thích hợp về mặt nghiệp vụ hay công bằng**. Cần cân nhắc cơ chế tạo dữ liệu, mục tiêu sử dụng và hậu quả của quyết định.

## 7. Phân tích nhóm giao nhau và người dùng không điển hình

Kiểm tra từng nhóm riêng lẻ có thể bỏ sót người chịu nhiều rào cản đồng thời. Ví dụ, hệ thống có thể đạt kết quả tương đối tốt với người sử dụng kết nối chậm nói chung và người dùng công nghệ hỗ trợ nói chung, nhưng thất bại thường xuyên với người dùng **vừa kết nối chậm vừa cần công nghệ hỗ trợ**.

Đây là phân tích **giao nhau** (intersectional analysis): quan sát một tổ hợp điều kiện khi chúng có cơ chế tác động chung. Khi áp dụng cần:

1. Xác định các nhóm có liên quan đến nguy cơ cụ thể, thay vì thu thập mọi đặc điểm có thể có.
2. Xem đủ số quan sát để tránh suy diễn từ vài trường hợp.
3. Bảo vệ dữ liệu cá nhân và không công bố chi tiết dẫn đến nhận diện.
4. Kết hợp kiểm thử thao tác, phỏng vấn và tiếp nhận phản hồi khi dữ liệu định lượng ít.
5. Không coi người thuộc cùng một nhóm là có nhu cầu hoặc hành vi đồng nhất.

Ngoài các nhóm được phân tích, trường hợp ít gặp như người dùng mới, biểu mẫu gửi lại sau khi mất mạng, ngày mở đăng ký cao điểm hoặc cấu hình trình duyệt khác thường cũng cần được kiểm tra. Một hệ thống đúng ở trường hợp trung bình có thể vẫn không phù hợp với những người dễ chịu hậu quả nhất.

## 8. Kỹ thuật giảm thiểu thiên lệch trong vòng đời hệ thống

Không có kỹ thuật đơn lẻ nào xóa được mọi thiên lệch. Cách làm hiệu quả là kết hợp thiết kế nghiệp vụ, chất lượng dữ liệu, lựa chọn thuật toán, đánh giá thực tế và kênh xử lý khiếu nại.

### 8.1. Trước khi thu thập dữ liệu

- **Xác định mục tiêu sử dụng:** Điểm số dùng để gợi ý hỗ trợ hay quyết định phân bổ nguồn lực? Ai có quyền quyết định cuối cùng?
- **Lập bản đồ bên liên quan:** Ai được phục vụ, ai có thể bị từ chối và ai không xuất hiện trong dữ liệu?
- **Kiểm tra điều kiện tham gia:** Có người sử dụng ngoại tuyến, người cần hỗ trợ hay người ở khu vực mạng yếu không?
- **Chọn biến đo phù hợp:** Nếu muốn đo tiến bộ học tập, có nên dùng kết quả bài đánh giá và hoạt động ngoại tuyến thay vì chỉ dùng thời lượng đăng nhập?
- **Giới hạn dữ liệu:** Chỉ thu thập dữ liệu cần thiết; thông tin nhạy cảm dành cho kiểm tra công bằng cần có cơ sở và biện pháp quản lý rõ ràng.

Một **bảng mô tả dữ liệu** có thể ghi nguồn gốc, thời kỳ thu thập, đối tượng bao phủ, tỷ lệ thiếu, cách định nghĩa trường, các thay đổi trong quy trình và mục đích sử dụng được phép. Bảng này giúp phát hiện tập dữ liệu thích hợp cho nghiên cứu nhưng không thích hợp cho quyết định về quyền lợi.

### 8.2. Khi chuẩn bị dữ liệu

Kiểm tra số hồ sơ tại mỗi bước xử lý, lý do loại bản ghi, khác biệt tỷ lệ thiếu theo nhóm phù hợp và chất lượng gán nhãn. Những thao tác “làm sạch” tưởng vô hại có thể xóa đi nhóm quan trọng:

- Xóa toàn bộ dòng có NULL sẽ loại nhiều hồ sơ của người ít có điều kiện cung cấp thông tin.
- Chuyển toàn bộ trạng thái thiếu thành số 0 tạo ra thông tin giả.
- Chỉ giữ người có đủ lịch sử sẽ loại phần lớn người mới.
- Ghép nhiều nguồn bằng khóa không ổn định có thể tạo hồ sơ trùng hoặc gán nhầm hoạt động.

Giải pháp tùy nguyên nhân: cải thiện quy trình ghi nhận, định nghĩa trạng thái thiếu, hỗ trợ kênh ngoại tuyến, hiệu chỉnh bản ghi, cân nhắc phương pháp xử lý thiếu phù hợp và **ghi lại số lượng bị loại**. Các phương pháp như cân bằng mẫu hoặc gán trọng số có thể hữu ích khi có lý do thống kê vững chắc, nhưng không tự giải quyết nhãn sai, mục tiêu sai hoặc sự loại trừ ngoài tập dữ liệu.

### 8.3. Khi xây thuật toán

Có thể cân nhắc chọn biến có ý nghĩa nghiệp vụ, loại biến không phù hợp, cải thiện tính nhất quán của quy tắc, hiệu chỉnh ngưỡng hoặc áp dụng ràng buộc công bằng phù hợp. Nếu dùng mô hình học máy, phải kiểm tra dữ liệu huấn luyện có đại diện cho người dùng tương lai không.

**Xóa một trường đặc điểm nhạy cảm không bảo đảm loại bỏ thiên lệch.** Các biến khác có thể đóng vai trò đại diện, chẳng hạn mã khu vực, loại thiết bị hoặc khung giờ truy cập. Ngược lại, việc sử dụng đặc điểm nhạy cảm để đo tác động hoặc hiệu chỉnh quyết định cũng phải có cơ sở pháp lý, đạo đức và bảo mật phù hợp. Đây là lựa chọn cần đánh giá bối cảnh chứ không thể giải quyết bằng một câu lệnh xóa cột.

Đối với quyết định có hậu quả lớn, nên xác định khi nào nhân viên phải xem xét thay vì chấp nhận máy móc điểm số. Tuy nhiên, chỉ thêm bước “có người phê duyệt” cũng chưa đủ: người phê duyệt cần dữ liệu, năng lực, thời gian và quyền thực sự để phản biện kết quả.

### 8.4. Khi đánh giá

Ngoài chỉ số tổng thể, kiểm tra theo các nhóm và hoàn cảnh thích hợp; đặc biệt theo tình huống dễ bị lỗi:

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| Chất lượng dữ liệu | Có nhóm nào thiếu nhãn hoặc bị loại nhiều hơn? |
| Hiệu năng theo nhóm | TPR, FPR, precision, tỷ lệ chọn và số mẫu khác nhau thế nào? |
| Hiệu năng theo bối cảnh | Kết quả trên thiết bị cũ, mạng chậm, trường hợp ngoại tuyến ra sao? |
| Độ ổn định | Chỉ số có đổi khi dữ liệu đến từ thời kỳ mới hoặc phân bố người dùng khác không? |
| Tính giải thích | Có thể nêu rõ mục tiêu, quy tắc và lý do liên quan đến một quyết định không? |
| Quyền sửa sai | Người bị ảnh hưởng có kênh bổ sung, điều chỉnh và khiếu nại không? |
| Tác động thực tế | Hệ thống có giúp đỡ người cần hỗ trợ hay làm tăng số trường hợp bị bỏ sót? |

Khi chia dữ liệu huấn luyện và kiểm thử, cần tránh **rò rỉ dữ liệu**: ví dụ, bản ghi gần như giống nhau của cùng một người xuất hiện ở cả hai tập có thể khiến kết quả thử nghiệm tốt hơn thực tế. Với dữ liệu theo thời gian, đánh giá trên giai đoạn tương lai phù hợp có thể phản ánh triển khai tốt hơn phép chia ngẫu nhiên đơn giản. Không công bố số phần trăm với độ chính xác giả tạo khi kích thước mẫu không đủ.

### 8.5. Khi vận hành

Sau triển khai, phân bố người dùng và cách sử dụng thay đổi; một hệ thống từng ổn định có thể dần gây bất lợi cho nhóm mới. Quy trình vận hành nên gồm giám sát lỗi, khiếu nại, thay đổi nguồn dữ liệu, kiểm thử hồi quy sau cập nhật và mốc đánh giá lại chính sách.

Nếu người dùng chỉ thấy những khóa học đã được hệ thống chọn để gợi ý, dữ liệu lượt nhấp tiếp theo sẽ phản ánh **những gì từng được hiển thị**, không phải sở thích đầy đủ của mọi người. Cần phân biệt ảnh hưởng của thuật toán phân phối với hành vi thật, cân nhắc thử nghiệm có kiểm soát phù hợp và tránh tự động củng cố sự thiếu đa dạng.

## 9. Tình huống thực hành: cải thiện hệ thống gợi ý khóa học

Một nền tảng học tập cung cấp các khóa cơ bản, trung cấp và nâng cao. Hệ thống hiện gợi ý khóa nâng cao cho người có ít nhất 20 phiên đăng nhập trong tháng. Một phản hồi cho biết người học ngoại tuyến ít được gợi ý dù vẫn hoàn thành bài tập tốt.

### 9.1. Phân tích quy tắc hiện tại

~~~python
def de_xuat_khoa_nang_cao(so_lan_dang_nhap):
    return so_lan_dang_nhap >= 20
~~~

Đoạn mã **đúng logic** theo quy tắc đã viết, nhưng quy tắc giả định số lần đăng nhập phản ánh năng lực học. Nếu người học tải bài về và học ngoại tuyến, giả định này có thể sai. Tăng độ phức tạp thuật toán hoặc thay đổi cấu trúc dữ liệu không tự sửa được sai lầm trong cách định nghĩa mục tiêu.

### 9.2. Làm rõ mục tiêu và dữ liệu

Nếu mục tiêu thật là “gợi ý nội dung phù hợp năng lực và nhu cầu”, thông tin liên quan hơn có thể gồm kết quả bài đánh giá có giá trị, kỹ năng tiên quyết, lựa chọn của người học và tiến độ đã được xác minh cả trực tuyến lẫn ngoại tuyến.

Với người chưa có đủ dữ liệu, hệ thống nên có lựa chọn tự đánh giá, làm bài kiểm tra đầu vào hoặc yêu cầu tư vấn, thay vì tự động xếp vào nhóm năng lực thấp. Mỗi lựa chọn đều cần kiểm tra xem có tạo thêm rào cản về thời gian, thiết bị hoặc khả năng tiếp cận không.

### 9.3. So sánh hai cách thiết kế

| Thành phần | Quy tắc ban đầu | Hướng cải tiến |
|---|---|---|
| Mục tiêu được đo | Số phiên đăng nhập | Năng lực, nhu cầu và điều kiện học được xác định rõ |
| Người học ngoại tuyến | Ít tín hiệu, dễ bị xếp thấp | Có cách ghi nhận kết quả học ngoại tuyến |
| Dữ liệu thiếu | Mặc định không đạt điều kiện | Trạng thái “chưa đủ thông tin”, có cách bổ sung |
| Quyền lựa chọn | Chỉ nhận gợi ý tự động | Có thể tìm kiếm khóa khác và yêu cầu tư vấn |
| Đánh giá | Tỷ lệ nhấp tổng thể | Mức phù hợp, kết quả học, lỗi theo hoàn cảnh và phản hồi |
| Vận hành | Ít kiểm tra thay đổi | Theo dõi chênh lệch, tiếp nhận khiếu nại và đánh giá lại |

Đây là hướng thiết kế có điều kiện, chưa chứng minh cải tiến cụ thể sẽ công bằng hơn. Nhóm cần thu thập phản hồi, kiểm thử với người dùng phù hợp, đánh giá tác động và chọn giải pháp khả thi theo quy định bảo vệ dữ liệu.

### 9.4. Một quy trình xử lý phản hồi minh bạch

~~~mermaid
flowchart TD
    A["Nhận phản hồi: người học bị gợi ý không phù hợp"] --> B["Xác minh tình huống và xin thông tin cần thiết"]
    B --> C["Kiểm tra dữ liệu, quy tắc và đường đi quyết định"]
    C --> D{"Sai dữ liệu hay mục tiêu đánh giá?"}
    D -->|Dữ liệu| E["Sửa nguồn dữ liệu, bổ sung kênh ghi nhận"]
    D -->|Mục tiêu hoặc quy tắc| F["Rà soát cách đo năng lực và thiết kế gợi ý"]
    E --> G["Kiểm thử theo nhóm, hoàn cảnh và thời gian"]
    F --> G
    G --> H["Triển khai có giám sát, thông báo và kênh sửa sai"]
~~~

Mục tiêu của quy trình không phải chứng minh người báo lỗi đã sai, mà là xác định vì sao kết quả xảy ra, ai còn có thể bị ảnh hưởng và cách sửa vừa hiệu quả vừa có thể giải trình.

## 10. Trách nhiệm nghề nghiệp và quản trị

Phát hiện chênh lệch là bước đầu, không phải kết thúc. Nhóm phát triển và đơn vị sử dụng phải xác định người có thẩm quyền quyết định khi nhiều mục tiêu xung đột, cách lưu bằng chứng và cách phục hồi quyền lợi khi hệ thống sai.

| Vai trò | Trách nhiệm cần làm rõ |
|---|---|
| Đơn vị sở hữu nghiệp vụ | Mục tiêu chính đáng, đối tượng phục vụ, điều kiện ra quyết định và phương án khiếu nại |
| Người thu thập hoặc quản trị dữ liệu | Nguồn dữ liệu, quyền sử dụng, chất lượng, thời hạn lưu, kiểm soát truy cập |
| Kỹ sư phần mềm và dữ liệu | Quy trình biến đổi, lựa chọn biến và thuật toán, tính đúng của mã, kiểm soát lỗi |
| Người kiểm thử hoặc đánh giá | Chỉ số tổng thể và theo nhóm, trường hợp biên, sai lệch giữa môi trường thử và thật |
| Người vận hành | Theo dõi thay đổi, nhận phản hồi, ghi nhận và xử lý sự cố |
| Người ra quyết định cuối cùng | Hiểu giới hạn của điểm số, có khả năng bác bỏ và sửa quyết định |
| Người hoặc nhóm bị ảnh hưởng | Có cách hiểu thông tin phù hợp, đưa phản hồi và yêu cầu xem xét lại |

Một **hồ sơ quyết định** ngắn gọn có thể ghi: mục tiêu, phạm vi sử dụng, nguồn dữ liệu, nhóm dễ bị ảnh hưởng, chỉ số đã kiểm tra, ngưỡng chấp nhận, rủi ro còn lại, người phê duyệt và lịch xem xét tiếp theo. Đối với hệ thống rủi ro cao, quá trình thẩm định có thể cần thêm chuyên gia bảo mật, pháp lý, lĩnh vực sử dụng và đại diện người chịu ảnh hưởng.

Những nguyên tắc quan trọng:

1. **Không hứa hẹn công bằng tuyệt đối.** Nêu rõ công bằng theo tiêu chí nào, đối với nhóm nào, trong bối cảnh nào và dữ liệu nào chưa đủ.
2. **Không che giấu kết quả bất lợi sau tỷ lệ trung bình.** Công bố hoặc báo cáo các chênh lệch liên quan cùng số mẫu, mức không chắc chắn và giải thích giới hạn.
3. **Không nhầm tương quan với nguyên nhân.** Kiểm tra cơ chế nghiệp vụ và nguyên nhân hình thành dữ liệu trước khi sửa quy tắc.
4. **Không tự động hóa việc thiếu trách nhiệm.** Có người chịu trách nhiệm, kênh xử lý ngoại lệ và quyền sửa sai thực tế.
5. **Bảo vệ cả người được đánh giá.** Phân tích công bằng không trao quyền thu thập hay công khai vô hạn thông tin nhạy cảm.
6. **Kiểm tra liên tục theo vòng đời.** Điều kiện xã hội, thiết bị, mạng, nguồn dữ liệu và mục tiêu tổ chức có thể thay đổi.

## 11. Phương pháp phân tích một trường hợp mới

Khi gặp hệ thống có dấu hiệu thiên lệch, có thể sử dụng khung câu hỏi theo thứ tự sau:

**Bước 1 — Xác định tác động.** Hệ thống đưa ra điểm, gợi ý hay quyết định gì? Ai nhận lợi ích, ai chịu thiệt hại? Hậu quả xảy ra ngay hay tích lũy lâu dài?

**Bước 2 — Kiểm tra mục tiêu.** Biến nào được dùng để biểu diễn mục tiêu? Biến đó có hợp lý với người sử dụng và hoàn cảnh thực tế không?

**Bước 3 — Lần theo dữ liệu.** Ai được đưa vào tập dữ liệu? Ai không thể tạo bản ghi? Có thiếu dữ liệu, lỗi nối bảng, gán nhãn hoặc khác biệt thời kỳ không?

**Bước 4 — Xem thuật toán và điều kiện vận hành.** Quy tắc, ngưỡng, sắp xếp, thời điểm gửi yêu cầu, thiết bị, hệ điều hành, mạng và cơ sở dữ liệu có gây bất lợi có hệ thống không?

**Bước 5 — So sánh nhóm phù hợp.** Báo số mẫu, chỉ số liên quan đến hậu quả, điều kiện phân nhóm và mức không chắc chắn. Kiểm tra giao nhau khi có cơ sở.

**Bước 6 — Đối chiếu với người thật.** Tìm phản hồi từ người bị bỏ sót, nhân viên hỗ trợ và người chịu hậu quả gián tiếp. Không mặc định dữ liệu hiện có bao phủ hết vấn đề.

**Bước 7 — Đề xuất biện pháp và người chịu trách nhiệm.** Sửa tiêu chí, dữ liệu, cách triển khai, cơ chế giải thích hoặc kênh hỗ trợ tùy nguyên nhân; đánh giá lại sau sửa và theo dõi tác động thực tế.

Có thể tóm tắt kết quả trong bảng sau:

| Câu hỏi | Mẫu câu trả lời cần cung cấp |
|---|---|
| Quyết định và hậu quả là gì? | Hệ thống xếp hồ sơ ưu tiên; hồ sơ bị xếp thấp có thể chậm nhận hỗ trợ |
| Ai bị ảnh hưởng? | Người có ít dữ liệu trực tuyến, nhân viên xét duyệt, người cần hỗ trợ |
| Dấu hiệu thiên lệch? | TPR nhóm ít kết nối thấp hơn; cần kiểm tra số mẫu và chất lượng nhãn |
| Cơ chế nghi ngờ? | Lịch sử đăng nhập được dùng thay cho bằng chứng về nhu cầu |
| Việc cần kiểm tra? | Dữ liệu ngoại tuyến, tỷ lệ thiếu, cách gán nhãn, đường truyền và quy tắc |
| Giảm thiểu và giải trình? | Điều chỉnh biến đo, cho phép bổ sung thông tin, có người xét lại, theo dõi kết quả sau sửa |

## 12. Bài tập vận dụng

### Bài 1 — Thiên lệch chọn mẫu

Một ứng dụng khảo sát 500 người đã hoàn tất đăng ký và báo rằng 96% hài lòng. Tất cả những người bỏ dở biểu mẫu đều không được khảo sát. Hãy nêu hai lý do không thể dùng kết quả này để suy ra chất lượng trải nghiệm của toàn bộ người cần đăng ký, rồi đề xuất hai nguồn thông tin bổ sung.

*Gợi ý:* Người không hoàn tất bị loại khỏi mẫu; người đã hoàn tất nhưng không phản hồi cũng có thể khác người trả lời. Có thể xem tỷ lệ bỏ dở theo bước và theo loại thiết bị, kết hợp phản hồi qua quầy hỗ trợ hoặc khảo sát những người không hoàn tất khi có thể tiếp cận phù hợp.

### Bài 2 — Tính chỉ số

Một nhóm C có TP = 18, FN = 2, FP = 12, TN = 68. Tính tỷ lệ được chọn, TPR, FPR, precision và accuracy. Nếu nhóm D có TPR = 70%, hãy nêu điều có thể kết luận và điều chưa thể kết luận.

*Đáp án tham khảo:* Nhóm C có 100 hồ sơ; tỷ lệ được chọn = 30%, TPR = 90%, FPR = 15%, precision = 60%, accuracy = 86%. TPR của C cao hơn D 20 điểm phần trăm trên số liệu quan sát; chưa biết nguyên nhân, độ tin cậy thống kê, chất lượng nhãn, hậu quả và các chỉ số khác của D.

### Bài 3 — Biến đại diện

Một hệ thống gợi ý hỗ trợ học tập muốn thêm “giá thiết bị truy cập” vào mô hình vì tương quan với số lần đăng nhập. Hãy giải thích vì sao đặc điểm này có thể gây bất lợi và nhóm phải kiểm tra điều gì trước khi sử dụng.

*Gợi ý:* Giá thiết bị có thể phản ánh điều kiện kinh tế hoặc khả năng kết nối hơn là năng lực hay nhu cầu học. Cần đánh giá mục tiêu, tính phù hợp của biến, chất lượng dữ liệu, hậu quả theo nhóm và khả năng dùng một tín hiệu thích hợp hơn.

### Bài 4 — Dữ liệu thiếu và JOIN

Bảng người học có 800 dòng, bảng hoạt động trực tuyến có dữ liệu của 520 người. Phép INNER JOIN theo mã người học tạo 520 dòng. Hãy giải thích vì sao đánh giá tiến độ dựa vào kết quả nối này có thể sai và đề xuất một cách kiểm tra.

*Gợi ý:* 280 người không có hoạt động trực tuyến bị loại, nhưng có thể vẫn học ngoại tuyến, mới tham gia hoặc gặp lỗi đồng bộ. Đối chiếu danh sách gốc với tập kết quả, phân loại nguyên nhân thiếu, xem xét phép LEFT JOIN và giữ trạng thái “chưa quan sát” thay vì gán tự động tiến độ bằng 0.

### Bài 5 — Chọn tiêu chí công bằng

Trong ứng dụng cảnh báo người học cần được nhân viên tư vấn, một trường hợp bị bỏ sót (FN) có thể khiến người đó không được giúp đỡ. Hãy đề xuất chỉ số nên theo dõi, một đánh đổi cần cân nhắc và cơ chế để hạn chế tác động của lỗi.

*Gợi ý:* TPR theo các nhóm thích hợp giúp nhận diện tình trạng bỏ sót không đồng đều; cần đồng thời xem FPR, số mẫu, tải công việc và chất lượng nhãn. Có thể bổ sung yêu cầu tư vấn chủ động, kênh tiếp cận không phụ thuộc điểm tự động và cơ chế xét lại.

### Bài 6 — Trách nhiệm khi triển khai

Một mô hình đạt accuracy chung 94% trên dữ liệu thử nghiệm, nhưng sau ba tháng người dùng phản ánh nhóm thiết bị cũ thường bị lỗi và chưa ai chịu trách nhiệm tiếp nhận phản hồi. Hãy viết đề xuất 5 bước xử lý.

*Gợi ý:* Ghi nhận và hỗ trợ trường hợp đang bị ảnh hưởng; xác minh tỷ lệ lỗi theo thiết bị và mạng; kiểm tra dữ liệu, mã và điều kiện vận hành; sửa và kiểm thử lại trên môi trường phù hợp; chỉ định đầu mối giải quyết và đo tác động sau sửa. Trường hợp rủi ro nghiêm trọng có thể cần tạm dừng quy trình tự động liên quan.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Giải thích ngắn |
|---|---|
| Bias (thiên lệch) | Sự lệch có hệ thống trong dữ liệu, cách đo, thuật toán hoặc kết quả |
| Selection bias | Mẫu được chọn không đại diện cho đối tượng cần đánh giá |
| Measurement bias | Đại lượng đo không phản ánh đúng khái niệm cần đo ở các hoàn cảnh |
| Label bias | Nhãn dùng làm chuẩn chứa sai sót hoặc đánh giá thiếu nhất quán |
| Proxy variable | Biến có thể gián tiếp biểu hiện một đặc điểm khác |
| Feedback loop | Đầu ra của hệ thống ảnh hưởng dữ liệu hoặc hành vi tương lai |
| Stakeholder (bên liên quan) | Người hoặc nhóm nhận lợi ích, chịu rủi ro, vận hành hay quyết định về hệ thống |
| TPR / Recall | Tỷ lệ trường hợp thật sự dương tính được phát hiện |
| FPR | Tỷ lệ trường hợp thật sự âm tính bị dự đoán nhầm là dương tính |
| Precision / PPV | Tỷ lệ dự đoán dương tính thực sự đúng |
| Calibration | Mức độ điểm xác suất tương ứng với tần suất kết quả thực tế |
| Intersectional analysis | Xem xét tác động tại giao điểm nhiều điều kiện hoặc đặc điểm |
| Accountability | Khả năng xác định trách nhiệm, giải thích và khắc phục quyết định |

## Kết luận

Thiên lệch không chỉ xuất hiện ở mô hình học máy phức tạp. Nó có thể bắt đầu từ một câu hỏi khảo sát, một trường dữ liệu, phép nối bảng, ngưỡng trong điều kiện logic, thiết kế biểu mẫu hoặc một đường truyền mạng thiếu ổn định. Đánh giá công bằng vì thế phải bao quát **mục tiêu, dữ liệu, thuật toán, hạ tầng, con người và hậu quả**. Người làm khoa học máy tính cần kiểm tra ai được ghi nhận, ai bị bỏ sót, chỉ số nào phù hợp, những đánh đổi nào được chấp nhận và ai có quyền yêu cầu sửa sai. Kết quả có trách nhiệm là hệ thống có thể được kiểm chứng, giải thích, điều chỉnh và phục vụ con người trong những điều kiện sử dụng thực tế.
