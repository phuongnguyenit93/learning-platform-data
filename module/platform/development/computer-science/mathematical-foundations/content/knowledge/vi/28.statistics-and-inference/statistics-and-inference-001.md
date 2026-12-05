# Tổng thể, mẫu và cơ chế thu thập dữ liệu

Trong chương **Thống kê và suy luận**, bài học này xây dựng nền tảng để xác định dữ liệu nào đang được quan sát và dữ liệu đó đại diện cho ai hoặc cho điều gì. Ta phân biệt tổng thể mục tiêu, khung chọn mẫu, đơn vị lấy mẫu, mẫu quan sát và các tham số cần ước lượng. Tiếp đó, bài học so sánh điều tra toàn bộ với điều tra chọn mẫu, các phương pháp lấy mẫu xác suất và phi xác suất, cùng những sai lệch có thể xuất hiện trong quá trình thu thập. Một kết luận thống kê chỉ đáng tin khi cơ chế tạo ra dữ liệu phù hợp với câu hỏi cần trả lời.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Trong khoa học máy tính, dữ liệu có thể đến từ nhật ký hệ thống, phép đo hiệu năng, thử nghiệm người dùng, khảo sát hoặc mô phỏng. Hiểu tổng thể, mẫu và cơ chế thu thập giúp tránh suy rộng từ một tập dữ liệu không đại diện.

Sau bài học, người học có thể:

- Phân biệt tổng thể mục tiêu, tổng thể có thể tiếp cận, khung chọn mẫu và mẫu thực tế.
- Xác định đơn vị phân tích, đơn vị lấy mẫu, quan sát, biến và tham số đích.
- Phân biệt điều tra toàn bộ với điều tra chọn mẫu.
- Giải thích lấy mẫu xác suất và phi xác suất, cùng giới hạn suy luận của từng loại.
- Chọn giữa lấy mẫu ngẫu nhiên đơn, phân tầng, cụm, nhiều giai đoạn và hệ thống.
- Giải thích xác suất được chọn, trọng số mẫu và hiệu chỉnh tổng thể hữu hạn.
- Nhận diện sai lệch bao phủ, sai lệch chọn mẫu, không phản hồi, đo lường và xử lý dữ liệu.
- Phân biệt lấy mẫu ngẫu nhiên với phân nhóm ngẫu nhiên trong thí nghiệm.
- Đánh giá ảnh hưởng của thời điểm, kênh và quy trình thu thập đến dữ liệu.
- Thiết kế quy trình thu thập có thể kiểm tra, tái lập và phù hợp với câu hỏi nghiên cứu.

## 1. Vì sao phải hiểu dữ liệu được tạo ra như thế nào?

Thống kê mô tả những gì đã quan sát; thống kê suy luận dùng thông tin từ dữ liệu để đưa ra kết luận về một phạm vi rộng hơn. Bước suy rộng này cần một mô hình về cách các đơn vị được chọn và cách giá trị được ghi nhận.

Ví dụ, một nhóm phát triển muốn biết tỷ lệ người dùng gặp lỗi khi tải tệp. Nhóm có thể lấy dữ liệu từ:

- Nhật ký lỗi của toàn bộ yêu cầu tải tệp trong một tuần.
- Một mẫu người dùng được chọn ngẫu nhiên từ danh sách tài khoản.
- Những người tự nguyện trả lời biểu mẫu sau khi tải tệp.
- Một nhóm người dùng tham gia thử nghiệm có giám sát.

Các tập dữ liệu này không nhất thiết đại diện cho cùng một tổng thể. Nhật ký chỉ bao phủ các thao tác được hệ thống ghi lại; biểu mẫu tự nguyện có thể thu hút nhiều người gặp vấn đề; nhóm thử nghiệm có thể được tuyển theo tiêu chí riêng. Dù số dòng dữ liệu lớn, kết luận vẫn có thể sai nếu cơ chế thu thập loại bỏ hoặc ưu tiên một số nhóm.

Vì vậy, trước khi tính trung bình, tỷ lệ hoặc khoảng tin cậy, cần hỏi:

1. Câu hỏi đang nói về nhóm đối tượng nào?
2. Những đối tượng nào có cơ hội xuất hiện trong dữ liệu?
3. Một quan sát tương ứng với người, sự kiện, phiên làm việc hay thiết bị?
4. Việc chọn đối tượng và ghi nhận giá trị có phụ thuộc vào đặc điểm cần đo không?
5. Kết quả sẽ được suy rộng đến nhóm nào, trong khoảng thời gian nào?

## 2. Tổng thể, tổng thể mục tiêu và tổng thể có thể tiếp cận

**Tổng thể** (*population*) là tập hợp các đơn vị mà nghiên cứu muốn mô tả hoặc suy luận. Tổng thể có thể là hữu hạn, chẳng hạn toàn bộ yêu cầu gửi đến máy chủ trong ngày, hoặc được mô hình hóa như một quá trình rộng hơn, chẳng hạn các yêu cầu có thể phát sinh trong những ngày tương lai.

Trong thiết kế nghiên cứu, cần phân biệt hai phạm vi:

- **Tổng thể mục tiêu** (*target population*): nhóm mà câu hỏi nghiên cứu muốn đưa ra kết luận.
- **Tổng thể có thể tiếp cận** (*accessible population*): nhóm thực tế có thể tuyển chọn hoặc quan sát bằng quy trình hiện có.

Ví dụ, mục tiêu có thể là tất cả người dùng đang hoạt động tại một quốc gia trong tháng này, nhưng nhóm nghiên cứu chỉ có danh sách tài khoản đã đăng nhập trong 30 ngày gần nhất. Hai nhóm này khác nhau: người dùng chỉ truy cập ẩn danh hoặc không đăng nhập có thể bị bỏ sót.

Nếu tổng thể có thể tiếp cận không bao phủ đầy đủ tổng thể mục tiêu, cần nêu rõ giới hạn suy rộng hoặc thiết kế cách bổ sung để giảm thiếu hụt.

### Tổng thể hữu hạn và tổng thể khái niệm

Một **tổng thể hữu hạn** có số đơn vị xác định `N`. Ví dụ: 2.000 bản ghi của một lô dữ liệu đã khóa.

Một **tổng thể khái niệm** (*superpopulation*) mô tả cơ chế sinh ra các quan sát, ví dụ các giao dịch tương lai được giả định phát sinh theo cùng một quy trình xác suất. Trong trường hợp này, mẫu quan sát là một phần dữ liệu từ quá trình rộng hơn mà ta muốn mô hình hóa.

Hai cách nhìn có thể cùng xuất hiện. Ta có thể quan tâm đến tỷ lệ lỗi trong một tập phiên làm việc đã hoàn tất, đồng thời muốn dùng các phiên đó để dự báo tỷ lệ lỗi của những phiên tương lai.

## 3. Khung chọn mẫu và đơn vị nghiên cứu

**Khung chọn mẫu** (*sampling frame*) là danh sách hoặc cơ chế liệt kê các đơn vị có thể được chọn vào mẫu. Ví dụ:

- Danh sách mã tài khoản đủ điều kiện khảo sát.
- Danh sách thiết bị đã gửi dữ liệu đo trong thời gian nghiên cứu.
- Danh sách yêu cầu được hệ thống ghi nhận trong một khoảng thời gian.
- Danh sách trường học, sau đó danh sách lớp và học sinh bên trong từng trường.

Khung chọn mẫu cần gần với tổng thể mục tiêu. Một khung bị thiếu đơn vị, có bản ghi trùng hoặc chứa đơn vị ngoài phạm vi sẽ tạo sai lệch hoặc làm thay đổi xác suất được chọn.

Các đơn vị trong thiết kế cần được gọi tên chính xác:

- **Đơn vị phân tích** (*unit of analysis*): đối tượng mà kết luận thống kê nói đến, như người dùng, thiết bị, tổ chức hoặc phiên làm việc.
- **Đơn vị lấy mẫu** (*sampling unit*): đối tượng được chọn ở một giai đoạn của quy trình lấy mẫu, như hộ gia đình, máy chủ hoặc cụm trường học.
- **Đơn vị quan sát** (*observation unit*): đối tượng trực tiếp cung cấp giá trị được ghi nhận.
- **Bản ghi** (*record*): dòng hoặc cấu trúc lưu trữ dữ liệu; một đơn vị có thể tạo nhiều bản ghi.

Ví dụ, nghiên cứu hành vi người dùng có thể chọn tài khoản làm đơn vị lấy mẫu, ghi nhận từng phiên làm đơn vị quan sát và dùng người dùng làm đơn vị phân tích. Nếu coi 50 phiên của một người là 50 người độc lập, kích thước mẫu sẽ bị phóng đại và độ bất định bị đánh giá thấp.

## 4. Mẫu và các đại lượng cần ước lượng

**Mẫu** (*sample*) là tập con các đơn vị được chọn hoặc quan sát từ tổng thể theo một quy trình xác định. Gọi tổng thể hữu hạn có `N` đơn vị và mẫu có `n` đơn vị:

\[
U=\{1,2,\ldots,N\},\qquad
s\subseteq U,\qquad |s|=n.
\]

Một số đại lượng tổng thể thường được quan tâm:

- Trung bình tổng thể `μ`.
- Tỷ lệ tổng thể `p`.
- Tổng giá trị tổng thể `T`.
- Phương sai tổng thể `σ²`.
- Phân vị, xác suất xảy ra sự kiện hoặc mối quan hệ giữa các biến.

Các đại lượng cố định của tổng thể được gọi là **tham số** (*parameter*). Chúng thường chưa biết và là mục tiêu cần ước lượng.

Từ mẫu, ta tính **thống kê mẫu** (*statistic*), ví dụ:

\[
\bar X=\frac1n\sum_{i=1}^nX_i,
\]

\[
\hat p=\frac1n\sum_{i=1}^n I_i,
\]

trong đó `Iᵢ=1` nếu đơn vị thứ `i` có đặc điểm cần quan tâm và bằng 0 nếu không.

Thống kê mẫu thay đổi giữa các mẫu khác nhau. Tham số tổng thể được giữ cố định trong mô hình suy luận; sự biến thiên của thống kê mẫu là nguồn gốc của sai số lấy mẫu.

## 5. Điều tra toàn bộ và điều tra chọn mẫu

### Điều tra toàn bộ

**Điều tra toàn bộ** (*census*) thu thập dữ liệu từ mọi đơn vị trong tổng thể hữu hạn đã xác định.

Ưu điểm:

- Không có sai số lấy mẫu đối với tổng thể đã được bao phủ và đo đúng.
- Có thể mô tả các nhóm nhỏ mà mẫu chọn ngẫu nhiên có thể không đủ quan sát.
- Hữu ích khi quy mô tổng thể nhỏ hoặc dữ liệu được ghi nhận tự động với chi phí thấp.

Hạn chế:

- Tốn thời gian, chi phí và tài nguyên nếu tổng thể lớn.
- Vẫn có thể có sai số đo lường, bỏ sót, trùng lặp, không phản hồi hoặc lỗi xử lý.
- Tổng thể thay đổi liên tục có thể khiến việc thu thập toàn bộ không thể hoàn tất tại cùng một thời điểm.

Điều tra toàn bộ không đồng nghĩa với dữ liệu hoàn hảo. Nếu nhật ký hệ thống không ghi nhận yêu cầu bị rớt trước điểm thu thập, “toàn bộ nhật ký” vẫn không phải toàn bộ sự kiện thực tế.

### Điều tra chọn mẫu

**Điều tra chọn mẫu** (*sample survey* hoặc *sample study*) thu thập dữ liệu từ một phần tổng thể. Nếu thiết kế lấy mẫu và đo lường phù hợp, ta có thể ước lượng tham số với chi phí thấp hơn.

Ưu điểm:

- Giảm chi phí và thời gian.
- Có thể đo sâu hơn trên mỗi đơn vị.
- Phù hợp khi phép đo tốn kém hoặc có tính phá hủy.

Hạn chế:

- Có sai số lấy mẫu.
- Kết quả phụ thuộc thiết kế và cơ chế chọn mẫu.
- Mẫu nhỏ hoặc thiếu đại diện có thể bỏ sót nhóm quan trọng.

Chọn mẫu không tự động tạo ra tính đại diện. Tính đại diện phụ thuộc cách chọn, mức bao phủ, tỷ lệ phản hồi, cách đo và mục tiêu suy luận.

## 6. Lấy mẫu xác suất và xác suất được chọn

Trong **lấy mẫu xác suất** (*probability sampling*), mỗi đơn vị trong tổng thể thuộc khung được gán một xác suất được chọn đã biết và dương theo thiết kế.

Với đơn vị `i`, ký hiệu xác suất bao gồm bậc một:

\[
\pi_i=P(i\in s).
\]

Điều kiện `πᵢ>0` bảo đảm đơn vị có cơ hội được đưa vào mẫu. Biết xác suất chọn giúp xây dựng ước lượng và đánh giá sai số lấy mẫu theo thiết kế.

Nếu mọi đơn vị có cùng xác suất chọn, thiết kế là tự trọng (*self-weighting*) ở cấp đơn vị. Nếu xác suất khác nhau, cần xem xét trọng số để phản ánh thiết kế.

Một thiết kế xác suất không bảo đảm mẫu thực tế luôn giống tổng thể ở mọi đặc điểm. Nó cho phép mô tả cơ chế chọn và lượng hóa biến thiên do lấy mẫu trong phạm vi các giả thiết của thiết kế.

## 7. Lấy mẫu ngẫu nhiên đơn

Trong **lấy mẫu ngẫu nhiên đơn** (*simple random sampling*, SRS), mọi mẫu có cùng kích thước `n` đều có xác suất được chọn như nhau.

Với lấy mẫu không hoàn lại từ tổng thể `N` đơn vị:

\[
P(s)=\frac1{\binom Nn}
\]

cho mỗi tập con `s` có `n` phần tử. Xác suất bao gồm của từng đơn vị là:

\[
\pi_i=\frac nN.
\]

### Ví dụ

Một nhóm có 1.000 tài khoản đủ điều kiện và muốn chọn 100 tài khoản khảo sát. Đánh số tài khoản từ 1 đến 1.000, sau đó dùng bộ sinh số ngẫu nhiên chọn 100 số khác nhau. Mỗi tài khoản có xác suất chọn `100/1000=0,1`.

Ưu điểm của SRS là đơn giản, dễ giải thích và cung cấp nền tảng cho nhiều công thức ước lượng. Hạn chế là cần khung chọn mẫu đầy đủ; các nhóm nhỏ có thể có quá ít đại diện do ngẫu nhiên.

### Có hoàn lại và không hoàn lại

- **Có hoàn lại:** sau khi chọn một đơn vị, đơn vị đó được đưa lại vào khung trước lần chọn tiếp theo. Một đơn vị có thể được chọn nhiều lần.
- **Không hoàn lại:** đơn vị đã chọn không được chọn lại trong cùng một mẫu.

Khảo sát người hoặc tài khoản thường chọn không hoàn lại để tránh ghi nhận trùng. Một số mô hình lý thuyết dùng lấy mẫu có hoàn lại vì thuận tiện khi phân tích.

## 8. Lấy mẫu phân tầng

Trong **lấy mẫu phân tầng** (*stratified sampling*), tổng thể được chia thành các tầng rời nhau, bao phủ toàn bộ tổng thể. Sau đó lấy mẫu riêng trong từng tầng.

Ví dụ, người dùng có thể được chia theo khu vực, gói dịch vụ hoặc nhóm thiết bị. Ta chọn một số tài khoản từ mỗi tầng để bảo đảm nhóm nhỏ vẫn có đại diện.

Nếu tầng `h` có `N_h` đơn vị và lấy `n_h` đơn vị bằng SRS không hoàn lại trong tầng đó, xác suất chọn của một đơn vị thuộc tầng là:

\[
\pi_{hi}=\frac{n_h}{N_h}.
\]

Trung bình tổng thể có thể được ước lượng bằng trung bình có trọng số theo kích thước tầng:

\[
\hat\mu_{st}=\sum_{h=1}^{H}
\frac{N_h}{N}\bar X_h,
\qquad N=\sum_{h=1}^{H}N_h.
\]

### Khi nào nên phân tầng?

- Các tầng khác nhau đáng kể về đặc điểm cần đo.
- Trong từng tầng, các đơn vị tương đối đồng nhất.
- Cần bảo đảm đủ quan sát cho các nhóm nhỏ.
- Muốn báo cáo kết quả riêng theo từng nhóm.

Phân tầng có thể tăng độ chính xác nếu chọn tầng hợp lý và dùng đúng trọng số. Nếu lấy cùng số đơn vị từ các tầng có kích thước rất khác nhau, không được lấy trung bình đơn giản của các tầng để đại diện tổng thể; phải tính trọng số phù hợp.

## 9. Lấy mẫu cụm

Trong **lấy mẫu cụm** (*cluster sampling*), tổng thể được chia thành các cụm tự nhiên, sau đó chọn một số cụm. Có thể quan sát mọi đơn vị trong cụm được chọn hoặc lấy thêm mẫu bên trong cụm.

Ví dụ:

- Chọn ngẫu nhiên một số trường học rồi khảo sát học sinh trong trường.
- Chọn một số máy chủ rồi thu thập các yêu cầu xử lý trên những máy chủ đó.
- Chọn một số ngày vận hành rồi phân tích toàn bộ phiên trong các ngày đó.

Khác với phân tầng, phân tầng lấy mẫu từ mọi tầng, còn lấy mẫu cụm thường chỉ chọn một phần cụm. Lý tưởng trong thiết kế cụm đơn giản, các cụm nên phản ánh được sự đa dạng của tổng thể; các đơn vị trong cùng cụm có thể tương quan với nhau.

Nếu các quan sát trong cùng cụm giống nhau, số quan sát hiệu dụng thường nhỏ hơn tổng số dòng dữ liệu. Bỏ qua tương quan nội cụm có thể làm sai số chuẩn bị đánh giá thấp.

## 10. Lấy mẫu nhiều giai đoạn và xác suất tỷ lệ kích thước

Trong **lấy mẫu nhiều giai đoạn** (*multistage sampling*), việc chọn diễn ra theo nhiều cấp. Ví dụ:

1. Chọn tỉnh hoặc khu vực.
2. Chọn trường trong khu vực.
3. Chọn lớp trong trường.
4. Chọn học sinh trong lớp.

Xác suất một đơn vị cuối cùng được chọn bằng tích các xác suất có điều kiện ở các giai đoạn (khi thiết kế có cấu trúc chọn tuần tự tương ứng). Cần lưu lại xác suất ở từng cấp để tính trọng số cuối cùng.

Trong một số thiết kế, cụm có kích thước lớn được chọn với xác suất cao hơn. Cách này gọi là **xác suất tỷ lệ kích thước** (*probability proportional to size*, PPS). Nếu không điều chỉnh xác suất ở các giai đoạn tiếp theo, một số đơn vị cuối cùng có thể có xác suất bao gồm khác nhau.

Thiết kế nhiều giai đoạn giảm chi phí khi tổng thể phân tán, nhưng phân tích phải phản ánh đúng các cấp chọn mẫu.

## 11. Lấy mẫu hệ thống

Trong **lấy mẫu hệ thống** (*systematic sampling*), ta sắp xếp khung theo một thứ tự, chọn ngẫu nhiên điểm bắt đầu rồi lấy mỗi `k` đơn vị.

Nếu có `N` đơn vị và cần khoảng `n` đơn vị, khoảng cách chọn gần bằng:

\[
k\approx\frac Nn.
\]

Ví dụ, với 1.200 bản ghi và cần chọn 120 bản ghi, chọn ngẫu nhiên một điểm bắt đầu từ 1 đến 10, rồi lấy các vị trí cách nhau 10.

Ưu điểm là dễ triển khai và phân bố mẫu đều trên danh sách. Tuy nhiên, nếu thứ tự danh sách có chu kỳ trùng với khoảng chọn, mẫu có thể bị lệch. Ví dụ danh sách luân phiên các ca làm việc theo chu kỳ 10 dòng; lấy mỗi dòng thứ 10 có thể chỉ chọn một loại ca.

Vì vậy cần kiểm tra thứ tự khung và tính chu kỳ trước khi dùng lấy mẫu hệ thống.

## 12. Lấy mẫu phi xác suất

Trong **lấy mẫu phi xác suất** (*non-probability sampling*), xác suất một đơn vị được đưa vào mẫu không được biết đầy đủ theo thiết kế. Một số cách thường gặp:

- **Thuận tiện:** chọn những người hoặc bản ghi dễ tiếp cận.
- **Tự nguyện:** người tham gia tự quyết định có phản hồi hay không.
- **Hạn ngạch:** tuyển đến khi đủ số lượng trong các nhóm đã định, nhưng không chọn ngẫu nhiên trong từng nhóm.
- **Quả cầu tuyết:** người tham gia giới thiệu thêm người khác.
- **Chủ đích:** nhà nghiên cứu chọn các trường hợp đáp ứng tiêu chí cụ thể.

Các phương pháp này có thể hữu ích khi nghiên cứu khám phá, thử nghiệm bảng hỏi, tìm nhóm hiếm hoặc khi chưa có khung chọn mẫu. Tuy nhiên, không thể tự động dùng công thức sai số lấy mẫu của SRS để suy luận cho mẫu phi xác suất.

Ví dụ, khảo sát bật lên trên ứng dụng chỉ thu thập câu trả lời từ người dùng nhìn thấy lời mời và muốn phản hồi. Người có trải nghiệm rất tốt hoặc rất xấu có thể có động lực phản hồi khác người còn lại. Tăng số câu trả lời không tự loại bỏ cơ chế tự chọn này.

## 13. Trọng số mẫu và điều chỉnh xác suất chọn

Trong thiết kế xác suất, nếu đơn vị `i` có xác suất bao gồm `πᵢ`, trọng số thiết kế cơ bản là:

\[
w_i=\frac1{\pi_i}.
\]

Đơn vị có xác suất chọn thấp hơn đại diện cho nhiều đơn vị hơn trong tổng thể. Một ước lượng tổng theo Horvitz–Thompson là:

\[
\hat T_{HT}=\sum_{i\in s}\frac{y_i}{\pi_i}.
\]

Nếu xác suất chọn giống nhau, trọng số bằng nhau và trung bình mẫu thông thường phù hợp với thiết kế SRS. Nếu xác suất khác nhau, bỏ qua trọng số có thể làm ước lượng bị lệch theo thiết kế.

Trong thực tế, trọng số có thể được điều chỉnh thêm để bù không phản hồi hoặc hiệu chỉnh theo tổng đã biết của các nhóm. Việc điều chỉnh cần có giả thiết: ví dụ, trong từng nhóm hiệu chỉnh, người phản hồi và không phản hồi có hành vi đủ tương tự đối với đại lượng cần ước lượng.

Trọng số không phải phép sửa tự động cho mọi sai lệch. Nếu một nhóm hoàn toàn không có cơ hội xuất hiện trong dữ liệu, không thể chỉ nhân trọng số của các nhóm còn lại để khôi phục thông tin chưa từng được quan sát mà không có giả thiết bổ sung.

## 14. Sai số lấy mẫu và sai số phi lấy mẫu

**Sai số lấy mẫu** (*sampling error*) phát sinh vì chỉ quan sát một mẫu thay vì toàn bộ tổng thể. Nếu dùng thiết kế xác suất và mô hình phù hợp, ta có thể ước lượng độ biến thiên này.

**Sai số phi lấy mẫu** (*non-sampling error*) phát sinh từ các nguyên nhân khác, ví dụ:

- Thiếu đơn vị trong khung chọn mẫu.
- Không phản hồi hoặc từ chối tham gia.
- Câu hỏi gây hiểu nhầm hoặc thiết bị đo không chính xác.
- Bản ghi trùng, sai định dạng hoặc mất dữ liệu.
- Mã hóa, nhập liệu, ghép bảng hoặc xử lý sai.
- Người tham gia thay đổi hành vi vì biết mình đang được quan sát.

Sai số phi lấy mẫu có thể xuất hiện cả trong điều tra toàn bộ. Một mẫu rất lớn có thể có sai số lấy mẫu nhỏ nhưng vẫn cho kết luận sai nếu bị sai lệch đo lường hoặc chọn mẫu.

Có thể phân biệt:

| Khía cạnh | Sai số lấy mẫu | Sai số phi lấy mẫu |
|---|---|---|
| Nguồn gốc | Chọn một phần tổng thể | Bao phủ, phản hồi, đo lường, xử lý hoặc mô hình |
| Có thể giảm bằng tăng cỡ mẫu? | Thường có, nếu thiết kế giữ nguyên | Không nhất thiết; đôi khi tăng mẫu làm tăng tổng sai số |
| Có thể ước lượng từ thiết kế? | Có với thiết kế xác suất phù hợp | Thường khó lượng hóa đầy đủ |
| Có trong điều tra toàn bộ? | Không đối với tổng thể hữu hạn được bao phủ đầy đủ | Có |

## 15. Các dạng sai lệch trong thu thập dữ liệu

### 15.1. Sai lệch bao phủ

**Sai lệch bao phủ** (*coverage bias*) xảy ra khi khung chọn mẫu bỏ sót một số nhóm hoặc chứa đơn vị ngoài tổng thể mục tiêu. Ví dụ, khảo sát chỉ qua ứng dụng di động sẽ bỏ sót người dùng chỉ truy cập qua giao diện web nếu nhóm đó không nằm trong khung.

### 15.2. Sai lệch chọn mẫu

**Sai lệch chọn mẫu** (*selection bias*) xảy ra khi cơ chế đưa đơn vị vào mẫu liên quan đến đặc điểm cần nghiên cứu theo cách không được xử lý. Ví dụ, chỉ phân tích các phiên đăng nhập thành công để ước lượng tỷ lệ lỗi đăng nhập sẽ loại bỏ chính những phiên thất bại.

### 15.3. Sai lệch không phản hồi

**Sai lệch không phản hồi** (*nonresponse bias*) xảy ra khi người không phản hồi khác người phản hồi về đại lượng quan tâm. Tỷ lệ phản hồi thấp là tín hiệu cần kiểm tra, nhưng tỷ lệ thấp tự nó không chứng minh có sai lệch; điều quan trọng là sự khác biệt giữa hai nhóm.

### 15.4. Sai lệch đo lường và phản hồi

Sai lệch đo lường xảy ra khi giá trị ghi nhận khác giá trị thực cần đo. Nguyên nhân có thể là đồng hồ hệ thống lệch, bộ đếm bị mất sự kiện, câu hỏi mơ hồ, thang đo không phù hợp hoặc người trả lời nhớ sai.

Trong khảo sát, câu hỏi dẫn dắt, thứ tự câu hỏi, ngôn ngữ, kênh trả lời và cách giải thích khái niệm có thể làm thay đổi câu trả lời.

### 15.5. Sai lệch sống sót và sai lệch do điều kiện hóa

**Sai lệch sống sót** (*survivorship bias*) xuất hiện khi chỉ phân tích các đơn vị còn tồn tại hoặc còn xuất hiện ở cuối giai đoạn. Ví dụ, chỉ đánh giá độ ổn định của các máy chủ chưa từng bị loại khỏi cụm sẽ bỏ qua máy chủ đã hỏng và bị thay thế.

Một sai lệch liên quan xuất hiện khi chỉ giữ những trường hợp thỏa một điều kiện chịu ảnh hưởng của nhiều biến. Việc điều kiện hóa như vậy có thể tạo ra mối liên hệ giả giữa các biến vốn không liên hệ trong tổng thể.

### 15.6. Sai lệch thời gian

Dữ liệu thu thập trong một khoảng không đại diện cho mọi thời điểm nếu hành vi hoặc hệ thống thay đổi theo mùa, giờ trong ngày, phiên bản phần mềm hoặc sự kiện bên ngoài. Cần xác định cửa sổ thời gian và kiểm tra tính ổn định trước khi gộp dữ liệu.

## 16. Không phản hồi và dữ liệu thiếu

Không phải mọi đơn vị được chọn đều cung cấp đầy đủ dữ liệu. Cần phân biệt:

- Không phản hồi toàn phần: đơn vị được chọn nhưng không cung cấp quan sát.
- Thiếu một phần: đơn vị có tham gia nhưng một số biến không được ghi nhận.
- Mất theo dõi: đơn vị tham gia ban đầu nhưng biến mất ở các lần đo tiếp theo.

Trong thống kê, ba cơ chế thiếu dữ liệu thường được mô tả như sau:

- **MCAR** (*Missing Completely At Random*): khả năng thiếu không liên quan đến dữ liệu quan sát được hoặc chưa quan sát được.
- **MAR** (*Missing At Random*): sau khi điều kiện hóa theo các biến đã quan sát, khả năng thiếu không còn phụ thuộc vào giá trị bị thiếu.
- **MNAR** (*Missing Not At Random*): khả năng thiếu vẫn phụ thuộc vào giá trị chưa quan sát hoặc cơ chế thiếu cụ thể.

Các tên gọi này mô tả giả thiết thống kê, không thể kết luận chỉ bằng cách nhìn tỷ lệ ô trống. Cần hiểu quy trình thu thập, so sánh nhóm phản hồi và không phản hồi, đồng thời thực hiện phân tích độ nhạy khi giả thiết khó kiểm chứng.

Không nên mặc định thay mọi giá trị thiếu bằng 0. Giá trị 0 có thể là một quan sát hợp lệ, khác với việc không biết giá trị.

## 17. Lấy mẫu ngẫu nhiên khác phân nhóm ngẫu nhiên

Hai thao tác thường bị nhầm:

- **Lấy mẫu ngẫu nhiên** (*random sampling*): chọn đơn vị từ tổng thể để tạo mẫu. Mục tiêu chính là hỗ trợ suy rộng từ mẫu đến tổng thể.
- **Phân nhóm ngẫu nhiên** (*random assignment*): phân bổ đơn vị tham gia vào các nhóm can thiệp hoặc đối chứng. Mục tiêu chính là cân bằng các yếu tố gây nhiễu kỳ vọng giữa các nhóm để ước lượng tác động nhân quả.

Một nghiên cứu có thể dùng một thao tác, cả hai hoặc không dùng thao tác nào. Ví dụ, thử nghiệm A/B trên người dùng đang hoạt động có thể phân nhóm ngẫu nhiên các tài khoản vào giao diện A hoặc B, nhưng tập người dùng hoạt động không phải mẫu ngẫu nhiên của tất cả người có thể sử dụng sản phẩm.

Phân nhóm ngẫu nhiên giúp lập luận về tác động của can thiệp trong nhóm tham gia, nhưng không tự bảo đảm khả năng khái quát sang mọi người dùng. Khả năng khái quát còn phụ thuộc cách tuyển người và bối cảnh thử nghiệm.

## 18. Thiết kế thời điểm và quy trình thu thập

### Nghiên cứu cắt ngang

Thu thập dữ liệu tại một thời điểm hoặc trong một cửa sổ ngắn để mô tả trạng thái của tổng thể. Ví dụ, đo mức sử dụng bộ nhớ của các tiến trình tại thời điểm lấy mẫu.

### Nghiên cứu dọc

Thu thập lặp lại trên cùng đơn vị hoặc cùng cấu trúc mẫu qua nhiều thời điểm. Ví dụ, theo dõi độ trễ của cùng một nhóm máy chủ mỗi ngày trong ba tháng.

Nghiên cứu dọc có thể phát hiện thay đổi theo thời gian, nhưng cần xử lý mất theo dõi, thay đổi thành phần mẫu và phụ thuộc giữa các lần đo trên cùng đơn vị.

### Lấy mẫu theo thời gian

Nếu dữ liệu được lấy theo khoảng thời gian, cần xác định:

- Độ dài cửa sổ đo.
- Múi giờ và quy tắc xử lý thời điểm chuyển ngày.
- Cách xử lý thời gian ngừng hệ thống hoặc mất kết nối.
- Sự kiện nào được tính là một lần xuất hiện.
- Có lấy mẫu đều theo thời gian hay chỉ lấy khi phát sinh sự kiện.

Ví dụ, lấy một ảnh chụp số kết nối đang mở mỗi phút khác với ghi nhận mọi sự kiện mở/đóng kết nối. Hai quy trình tạo ra hai loại dữ liệu khác nhau và không thể thay thế trực tiếp cho nhau.

## 19. Ví dụ: thu thập dữ liệu hiệu năng máy chủ

Một nhóm muốn ước lượng độ trễ trung vị của tất cả yêu cầu API trong một tuần.

**Bước 1 — Xác định tổng thể mục tiêu:** mọi yêu cầu API hợp lệ trong tuần, gồm cả yêu cầu thành công và thất bại nếu câu hỏi nghiên cứu bao gồm cả hai.

**Bước 2 — Xác định đơn vị:** một yêu cầu API là đơn vị phân tích. Mỗi bản ghi cần có thời điểm, mã tuyến, trạng thái và độ trễ nếu đo được.

**Bước 3 — Xây dựng khung:** nhật ký phải bao phủ tất cả cụm máy chủ, vùng triển khai và loại yêu cầu. Cần kiểm tra các yêu cầu bị mất trước khi ghi log.

**Bước 4 — Chọn thiết kế:** nếu toàn bộ log có thể được thu thập và lưu trữ, điều tra toàn bộ sự kiện được ghi nhận có thể phù hợp. Nếu dữ liệu quá lớn, có thể lấy mẫu xác suất theo tuyến API hoặc theo khung thời gian, với xác suất chọn được lưu lại.

**Bước 5 — Kiểm tra sai lệch:** yêu cầu lỗi có thể không có trường độ trễ; yêu cầu chậm có thể timeout trước khi log hoàn tất; một số vùng có thể mất log khi quá tải. Chỉ tính trung vị từ các bản ghi có độ trễ có thể đánh giá thấp vấn đề nếu các bản ghi thiếu tập trung ở những yêu cầu chậm.

**Bước 6 — Báo cáo phạm vi:** nêu rõ kết quả áp dụng cho các yêu cầu đã được ghi nhận, các tuyến API nào được bao phủ và thời gian nào bị thiếu dữ liệu.

Ví dụ này cho thấy việc có hàng triệu dòng log không tự bảo đảm dữ liệu bao phủ đúng tổng thể mục tiêu.

## 20. Ví dụ: thiết kế khảo sát người dùng

Một nhóm muốn ước lượng tỷ lệ người dùng gặp khó khăn khi hoàn thành một tác vụ.

1. Định nghĩa “người dùng” là tài khoản, cá nhân hay tổ chức; tránh đếm một người thành nhiều đơn vị nếu có nhiều tài khoản.
2. Xác định thời gian mục tiêu, chẳng hạn người dùng hoạt động trong 30 ngày gần nhất.
3. Xây dựng khung tài khoản đủ điều kiện và loại bỏ bản ghi trùng theo quy tắc đã định.
4. Phân tầng theo loại thiết bị hoặc gói dịch vụ nếu cần bảo đảm nhóm nhỏ có đủ quan sát.
5. Chọn ngẫu nhiên trong từng tầng và lưu xác suất chọn.
6. Gửi lời mời theo một quy trình thống nhất; ghi nhận số lời mời, phản hồi, từ chối và không liên lạc được.
7. Đặt câu hỏi trung tính, định nghĩa rõ “khó khăn” và khoảng thời gian hồi tưởng.
8. So sánh đặc điểm đã biết của người phản hồi và không phản hồi; cân nhắc hiệu chỉnh trọng số nếu giả thiết phù hợp.
9. Báo cáo cỡ mẫu, tỷ lệ phản hồi, cách chọn, trọng số và giới hạn suy rộng.

Không nên diễn giải tỷ lệ trong nhóm tự nguyện trả lời như tỷ lệ của mọi người dùng nếu cơ chế tự chọn chưa được xử lý.

## 21. Cỡ mẫu và độ chính xác

Cỡ mẫu ảnh hưởng đến độ biến thiên của ước lượng, nhưng không thay thế thiết kế tốt.

Trong lấy mẫu ngẫu nhiên đơn không hoàn lại từ tổng thể hữu hạn, đặt phương sai tổng thể theo quy ước mẫu hữu hạn là:

\[
S_U^2=\frac1{N-1}\sum_{i=1}^{N}(X_i-\mu)^2.
\]

Sai số chuẩn của trung bình mẫu là:

\[
SE(\bar X)=\frac{S_U}{\sqrt n}
\sqrt{1-\frac nN},
\]


Với ước lượng tỷ lệ trong mô hình nhị thức độc lập, sai số chuẩn xấp xỉ:

\[
SE(\hat p)=\sqrt{\frac{p(1-p)}n}.
\]

Nếu muốn lập kế hoạch cỡ mẫu cho tỷ lệ với sai số biên `e` và hệ số chuẩn `z`, công thức xấp xỉ thường dùng là:

\[
n\approx\frac{z^2p(1-p)}{e^2}.
\]

Khi chưa biết `p`, chọn `p=0,5` tạo cỡ mẫu bảo thủ lớn nhất trong công thức này. Công thức dựa trên lấy mẫu xác suất đơn giản và xấp xỉ chuẩn; thiết kế phân tầng, cụm, trọng số, tỷ lệ phản hồi và mục tiêu phân tích có thể làm cỡ mẫu cần thiết thay đổi.

### Hiệu ứng thiết kế

**Hiệu ứng thiết kế** (*design effect*, `DEFF`) so sánh phương sai của một thiết kế phức tạp với phương sai của SRS cùng cỡ mẫu:

\[
DEFF=\frac{Var_{design}(\hat\theta)}
{Var_{SRS}(\hat\theta)}.
\]

Nếu `DEFF>1`, thiết kế có phương sai lớn hơn SRS tương ứng; điều này thường gặp khi lấy mẫu cụm với tương quan nội cụm dương. Một cỡ mẫu danh nghĩa lớn có thể có kích thước mẫu hiệu dụng nhỏ hơn do cấu trúc phụ thuộc và trọng số không đều.

Tăng cỡ mẫu giúp giảm sai số ngẫu nhiên khi các giả thiết phù hợp, nhưng không tự sửa sai lệch bao phủ, không phản hồi hoặc đo lường.

## 22. Chất lượng dữ liệu và khả năng tái lập

Một quy trình thu thập đáng tin cần ghi lại cách dữ liệu được tạo ra, không chỉ lưu các giá trị cuối cùng.

Thông tin nên được quản lý cùng dữ liệu gồm:

- Định nghĩa tổng thể mục tiêu và điều kiện đủ tiêu chuẩn.
- Phiên bản khung chọn mẫu và thời điểm tạo khung.
- Phương pháp chọn, hạt giống ngẫu nhiên nếu dùng thuật toán chọn có thể tái lập, cùng xác suất chọn.
- Thời gian thu thập, múi giờ, phiên bản ứng dụng và cấu hình đo.
- Định nghĩa biến, đơn vị đo, quy tắc làm tròn và mã hóa giá trị thiếu.
- Số đơn vị được mời, được chọn, phản hồi, loại bỏ và lý do loại bỏ.
- Các bước làm sạch, ghép nối, khử trùng lặp và biến đổi dữ liệu.

Các kiểm tra chất lượng cơ bản:

1. Kiểm tra số lượng bản ghi và khóa định danh trùng.
2. Kiểm tra miền giá trị, đơn vị đo và kiểu dữ liệu.
3. Kiểm tra thời gian bất khả thi, thứ tự sự kiện và múi giờ.
4. Kiểm tra tỷ lệ thiếu theo nhóm, thời gian và loại thiết bị.
5. Đối chiếu tổng số sự kiện với bộ đếm độc lập nếu có.
6. Lưu phiên bản dữ liệu và quy trình biến đổi để có thể tái lập.

Trong dữ liệu hệ thống, cần phân biệt “không xảy ra sự kiện”, “sự kiện không được ghi nhận” và “không biết giá trị”. Ba trạng thái này không nên mã hóa chung thành số 0.

## 23. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Gọi mọi dữ liệu thu được là mẫu đại diện | Cơ chế tự chọn hoặc thiếu bao phủ có thể làm mẫu khác tổng thể | Mô tả tổng thể mục tiêu, khung và cách chọn |
| Nhầm tổng thể mục tiêu với khung chọn mẫu | Khung có thể bỏ sót hoặc thêm đơn vị ngoài phạm vi | So sánh hai tập và nêu phần không bao phủ |
| Coi mỗi dòng dữ liệu là một đơn vị độc lập | Một người hoặc thiết bị có thể tạo nhiều bản ghi phụ thuộc | Xác định đơn vị phân tích và cấu trúc lặp |
| Nghĩ điều tra toàn bộ không có sai số | Vẫn có thể mất, trùng hoặc đo sai dữ liệu | Kiểm tra sai số phi lấy mẫu và chất lượng ghi nhận |
| Dùng công thức SRS cho mẫu thuận tiện | Xác suất chọn không được xác định theo SRS | Dùng mô hình phù hợp với thiết kế hoặc giới hạn suy luận |
| Nhầm phân tầng với lấy mẫu cụm | Phân tầng lấy mẫu từ mọi tầng; cụm thường chọn một số cụm | Xác định cấp nào được chọn và cấp nào được quan sát |
| Bỏ qua xác suất chọn không đều | Nhóm có xác suất cao có thể chiếm tỷ trọng quá lớn | Dùng trọng số thiết kế và phương pháp phân tích tương ứng |
| Nghĩ tăng cỡ mẫu luôn loại bỏ sai lệch | Sai lệch hệ thống có thể tồn tại dù mẫu rất lớn | Sửa khung, quy trình tuyển chọn và công cụ đo |
| Nhầm lấy mẫu ngẫu nhiên với phân nhóm ngẫu nhiên | Một thao tác hỗ trợ suy rộng, thao tác kia hỗ trợ suy luận nhân quả | Nêu rõ mục tiêu của từng thao tác |
| Coi giá trị thiếu là 0 | Không quan sát được khác với quan sát bằng 0 | Mã hóa riêng và mô hình hóa cơ chế thiếu |
| Chỉ phân tích các đơn vị còn tồn tại | Có thể tạo sai lệch sống sót | Theo dõi đơn vị bị loại và nguyên nhân rời mẫu |
| Không ghi lại thời gian và phiên bản quy trình | Khó giải thích thay đổi hoặc tái lập kết quả | Lưu metadata thu thập và phiên bản dữ liệu |

## 24. Quy trình thiết kế cơ chế thu thập dữ liệu

Khi bắt đầu một nghiên cứu hoặc pipeline dữ liệu, hãy thực hiện:

1. **Viết câu hỏi nghiên cứu:** xác định đại lượng và kết luận cần đưa ra.
2. **Định nghĩa tổng thể mục tiêu:** nêu đơn vị, phạm vi, thời gian và tiêu chí đủ điều kiện.
3. **Xác định đơn vị:** phân biệt đơn vị phân tích, lấy mẫu, quan sát và bản ghi.
4. **Đánh giá khung chọn mẫu:** kiểm tra bao phủ, bản ghi trùng và đơn vị ngoài phạm vi.
5. **Chọn phương pháp:** điều tra toàn bộ, SRS, phân tầng, cụm, nhiều giai đoạn, hệ thống hoặc phi xác suất.
6. **Ghi xác suất chọn:** lưu `πᵢ` và trọng số khi thiết kế yêu cầu.
7. **Chuẩn hóa phép đo:** định nghĩa biến, đơn vị, công cụ, cửa sổ thời gian và quy tắc xử lý.
8. **Lập kế hoạch không phản hồi:** theo dõi phản hồi, mất theo dõi và dữ liệu thiếu theo nhóm.
9. **Kiểm tra chất lượng:** kiểm tra trùng lặp, miền giá trị, thời gian, thiếu dữ liệu và đối chiếu nguồn.
10. **Xác định cách suy luận:** chọn ước lượng và sai số phù hợp với thiết kế thực tế.
11. **Báo cáo giới hạn:** nêu rõ nhóm nào được bao phủ, nhóm nào có thể bị bỏ sót và kết luận được phép suy rộng đến đâu.

Trước khi phân tích, hãy tự hỏi:

- Tổng thể mục tiêu có được định nghĩa đủ rõ không?
- Khung chọn mẫu có bao phủ tổng thể đó không?
- Một đơn vị có thể tạo nhiều bản ghi không?
- Xác suất chọn có biết và dương cho các đơn vị mục tiêu không?
- Có phụ thuộc do phân tầng, cụm, thời gian hoặc đo lặp không?
- Không phản hồi và giá trị thiếu có thể liên quan đến kết quả cần đo không?
- Công thức sai số và trọng số có phù hợp với thiết kế đã dùng không?

## 25. Ghi nhớ

- Tổng thể mục tiêu là nhóm cần suy luận; khung chọn mẫu là cơ chế thực tế dùng để chọn đơn vị; mẫu là phần được chọn hoặc quan sát.
- Đơn vị phân tích, đơn vị lấy mẫu, đơn vị quan sát và bản ghi có thể khác nhau.
- Tham số mô tả tổng thể; thống kê mẫu được tính từ dữ liệu và thay đổi giữa các mẫu.
- Điều tra toàn bộ không có sai số lấy mẫu đối với tổng thể được bao phủ đầy đủ, nhưng vẫn có sai số phi lấy mẫu.
- Lấy mẫu xác suất có xác suất bao gồm đã biết và dương; lấy mẫu phi xác suất không tự hỗ trợ suy luận theo thiết kế SRS.
- SRS chọn mẫu đồng xác suất; phân tầng lấy mẫu trong mọi tầng; lấy mẫu cụm chọn một số cụm; nhiều giai đoạn chọn qua nhiều cấp; lấy mẫu hệ thống chọn theo khoảng cách sau điểm bắt đầu ngẫu nhiên.
- Trọng số thiết kế cơ bản là `1/πᵢ`; trọng số không tự sửa được nhóm hoàn toàn bị bỏ sót.
- Sai lệch bao phủ, chọn mẫu, không phản hồi, đo lường, sống sót và thời gian có thể làm kết luận lệch dù cỡ mẫu lớn.
- Lấy mẫu ngẫu nhiên hỗ trợ suy rộng; phân nhóm ngẫu nhiên hỗ trợ đánh giá tác động can thiệp.
- Cỡ mẫu ảnh hưởng độ chính xác, nhưng chất lượng khung, đo lường và cơ chế thu thập quyết định kết luận có đáng tin hay không.
