# Dữ liệu tổng hợp và giới hạn nhận diện lại

> **Chương:** Dữ liệu cá nhân  
> **Phạm vi:** Hiểu cách tổng hợp dữ liệu hỗ trợ giảm thu thập và giảm lộ thông tin cá nhân; nhận diện rủi ro tái nhận diện khi công bố, truy vấn, chia sẻ và lưu giữ số liệu trong hệ thống phần mềm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dữ liệu gốc**, **dữ liệu tổng hợp**, **dữ liệu giả danh** và **dữ liệu được ẩn danh hóa**, đồng thời tránh suy luận sai rằng “không có tên” nghĩa là “không còn dữ liệu cá nhân”.
2. Giải thích vì sao kết quả thống kê có thể vẫn bộc lộ một cá nhân thông qua **nhóm quá nhỏ**, **thuộc tính hiếm**, **phép trừ giữa nhiều truy vấn** hoặc **liên kết với nguồn ngoài**.
3. Nhận biết các kỹ thuật giảm rủi ro như giới hạn độ chi tiết, ngưỡng nhóm, ẩn ô dữ liệu, kiểm soát bộ lọc, kiểm soát truy vấn, phân quyền và *differential privacy*, cùng giới hạn của từng kỹ thuật.
4. Đưa kiểm soát tái nhận diện vào **Privacy by Design**: thiết kế sản phẩm, pipeline phân tích, dashboard, API, chia sẻ dữ liệu, lưu giữ và xóa.
5. Đánh giá một tình huống thực tế, phân biệt **độ hữu ích phân tích** với **mức độ bảo vệ quyền riêng tư**, và xác định khi nào cần đánh giá tác động quyền riêng tư.

## 1. Dữ liệu tổng hợp là gì và vì sao được sử dụng?

**Dữ liệu tổng hợp (aggregated data)** là kết quả kết hợp nhiều bản ghi, người dùng hoặc sự kiện thành một giá trị chung như tổng số, tỷ lệ, trung bình, phân phối hoặc xu hướng theo thời gian. Thay vì cung cấp toàn bộ lịch sử học tập từng cá nhân, hệ thống có thể trả về:

- “Có **1.280 lượt hoàn thành bài học** trong tuần”.
- “**76%** học viên trong nhóm đủ điều kiện hoàn tất khóa học”.
- “Thời lượng học **trung vị 24 phút** mỗi phiên”.
- “Số người học đang hoạt động theo **tháng** và **nhóm khóa học**”.

Tổng hợp hữu ích vì giảm mức chi tiết trong báo cáo, hỗ trợ phân tích vận hành và có thể hạn chế việc chia sẻ dữ liệu ở mức cá nhân. Nó phù hợp với nguyên tắc **tối thiểu hóa dữ liệu**: một màn hình chỉ cần chỉ số tổng quan thì không nhất thiết nhận danh sách tất cả tài khoản.

Tuy nhiên, **“đã tổng hợp” không đồng nghĩa “đã ẩn danh hóa an toàn”**. Dữ liệu tổng hợp vẫn có thể phản ánh hành vi của một cá nhân nếu chỉ có một người trong nhóm, nhóm quá nhỏ hoặc các số liệu khác cho phép suy ra giá trị của người đó.

### Cùng một mục đích, ba mức dữ liệu

Giả sử Product hỏi: “Tuần này có bao nhiêu người hoàn tất khóa học A?”

| Mức dữ liệu | Ví dụ phản hồi | Đánh giá ban đầu |
| --- | --- | --- |
| Bản ghi cá nhân | `learner_id, completed_at, course_id` cho từng học viên | Chi tiết hơn nhu cầu đếm; tăng số người/hệ thống có thể liên kết với cá nhân. |
| Bảng thống kê | `course_id=A, week=47, completed_count=186` | Thường phù hợp hơn với câu hỏi tổng quan; vẫn cần đánh giá ngữ cảnh và các bộ lọc khác. |
| Số liệu công khai | “186 người hoàn thành khóa A trong tuần” | Có thể đủ cho công bố, nhưng mức an toàn phụ thuộc quy mô nhóm, khả năng liên kết và các truy vấn/bảng khác được công bố. |

**Bài học thiết kế:** chỉ số càng ít chi tiết thường càng giảm rủi ro, nhưng muốn kết luận dữ liệu không còn khả năng nhận diện cần đánh giá **toàn bộ bối cảnh**, không chỉ nhìn vào một dòng kết quả.

## 2. Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Thực hiện | Có tự động loại bỏ rủi ro nhận diện không? |
| --- | --- | --- |
| **Dữ liệu cá nhân gốc** | Lưu ID, email, tiến độ, điểm số, sự kiện hành vi | Không; trực tiếp hoặc gián tiếp gắn với cá nhân. |
| **Giả danh hóa (pseudonymization)** | Thay ID bằng mã; bảo vệ bảng ánh xạ và khóa riêng | Không. Nếu còn có thể liên kết tới một người, vẫn cần kiểm soát như dữ liệu cá nhân. |
| **Tổng hợp (aggregation)** | Gộp bản ghi thành tổng, tỷ lệ, trung bình, nhóm | Không. Có thể lộ thông tin về một người hoặc nhóm nhỏ qua nội dung, bộ lọc và phép so sánh. |
| **Ẩn danh hóa (anonymization)** | Biến đổi dữ liệu để cá nhân không còn có thể được xác định bằng những phương tiện có khả năng được sử dụng một cách hợp lý trong bối cảnh đánh giá | Cần đánh giá và duy trì theo bối cảnh; chỉ xóa tên hay tạo trung bình chưa đủ. |

**Dữ liệu tổng hợp** mô tả *cách biến đổi dữ liệu*. **Ẩn danh hóa** là *kết luận về khả năng nhận diện* sau khi xét kỹ thuật, môi trường, nguồn dữ liệu liên kết, bên nhận và nguy cơ mới theo thời gian.

Ví dụ, một báo cáo có cột `department=Executive` và `average_salary` dù chỉ hiển thị trung bình nhưng nếu bộ phận đó có một người, trung bình chính là lương của họ. Ngay cả khi có nhiều người, mức trung bình có thể làm lộ giá trị khi những người còn lại đã biết.

**Mã hóa** dữ liệu ở trạng thái lưu hoặc truyền cũng không biến dữ liệu thành vô danh: bên có khóa vẫn có thể giải mã. **Băm (hashing)** mã định danh không bảo đảm vô danh nếu có thể đoán, đối chiếu hoặc ghép dữ liệu qua nhiều nguồn.

## 3. “Nhận diện lại” thực sự diễn ra thế nào?

Tái nhận diện (*re-identification*) xảy ra khi thông tin tưởng như không xác định người được liên kết hoặc suy luận để nhận ra cá nhân, phân biệt người đó với những người khác hoặc biết thêm thuộc tính riêng tư về họ.

Cần phân biệt ba kiểu rủi ro:

1. **Nhận diện hoặc phân biệt một người (singling out):** suy ra một bản ghi/nhóm phản ánh đúng một cá nhân, ngay cả khi chưa biết tên.
2. **Liên kết (linkability):** nối nhiều lần xuất hiện của cùng một người giữa các bảng, báo cáo hoặc thời điểm.
3. **Suy luận thuộc tính (attribute inference):** suy ra trạng thái sức khỏe, hành vi, kết quả học hoặc một thông tin riêng tư từ số liệu, kể cả khi danh tính người đó đã biết từ bên ngoài.

Trong thực tế, đối tượng khai thác có thể là người xem dashboard, đối tác nhận báo cáo, nhân viên có quyền tải CSV hoặc bên thứ ba kết hợp số liệu công khai. Họ không nhất thiết phải là hacker; truy cập có thể được cấp hợp lệ về kỹ thuật nhưng cách phân tích hoặc tái sử dụng vẫn tạo rủi ro riêng tư.

### 3.1. Nhóm chỉ có một người

Báo cáo “điểm thi trung bình của học viên lớp C tại chi nhánh X trong ngày Y” có thể trả về `9,2`. Nếu chỉ có một người thỏa bộ lọc, báo cáo đã lộ điểm cá nhân mà không cần cột tên hay mã người học.

**Đổi tên cột hoặc ẩn ID không làm thay đổi thực tế nhóm chỉ có một người.**

### 3.2. Thuộc tính hiếm trong nhóm

Một nhóm gồm 20 người không có nghĩa mọi thuộc tính đều được bảo vệ. Nếu báo cáo cho biết “1 người trong nhóm có đặc điểm Z” và người xem có thông tin từ nguồn khác để xác định người đó, kết quả có thể tiết lộ Z.

Các tổ hợp hiếm như địa bàn nhỏ + nghề nghiệp hiếm + khung tuổi + thời gian có thể tạo “dấu vân tay” ngay cả khi từng trường riêng rẽ không độc nhất.

### 3.3. Phép trừ giữa hai báo cáo (*differencing attack*)

Ví dụ dashboard chỉ công bố số người hoàn tất bài học:

| Truy vấn | Kết quả |
| --- | ---: |
| Tổng người hoàn thành bài A trong toàn bộ nhóm | 48 |
| Tổng người hoàn thành bài A, **trừ học viên M** | 47 |

Nếu hai truy vấn chỉ khác ở việc có hay không có M, người xem suy ra M đã hoàn thành bài A, dù cả hai bảng đều hiển thị **số đếm tổng hợp lớn**.

Nguyên lý:

\[
\text{Giá trị đóng góp của M} = \text{Tổng nhóm có M} - \text{Tổng nhóm không có M}
\]

Tương tự, nếu chỉ số tháng trước bằng 103 và tháng này bằng 104, biết chắc chỉ một thành viên mới tham gia **và mọi yếu tố khác không thay đổi** có thể làm lộ đóng góp của thành viên đó. Tuy nhiên, chênh lệch 1 **không tự động** chứng minh một cá nhân cụ thể đã thực hiện sự kiện; suy luận phải dựa trên ngữ cảnh và các thông tin phụ.

### 3.4. Tấn công bằng truy vấn lặp và bộ lọc giao nhau

Một màn hình cho phép tự do lọc theo `city`, `age_band`, `course`, `job_title`, `time_range`. Mỗi truy vấn có thể trả về nhóm đủ lớn, nhưng người xem chạy nhiều tổ hợp:

- Kết quả nhóm có thuộc tính A;
- Kết quả nhóm có A và B;
- Kết quả nhóm có A nhưng không có B.

So sánh các kết quả có thể tách thông tin về nhóm rất nhỏ. Một quy tắc đơn giản như “không trả kết quả nếu ít hơn 5 người” **có thể thất bại nếu các kết quả được phép kết hợp theo phép trừ**.

### 3.5. Liên kết với thông tin công khai hoặc nguồn nội bộ khác

Giả sử bảng đã bỏ tên nhưng giữ “khóa học, chi nhánh, tuần học, nghề nghiệp”. Bên nhận biết danh sách nhân viên dự học và lịch làm việc; họ có thể ghép để suy ra hồ sơ từng người.

Mức độ bảo vệ của dữ liệu tổng hợp luôn phụ thuộc **ai được nhận, họ có gì khác và họ có thể hỏi thêm những truy vấn nào**. Số liệu an toàn với một nhóm báo cáo nội bộ giới hạn truy cập chưa chắc an toàn để công bố mở.

## 4. Ví dụ xuyên suốt: dashboard tiến độ học tập

Một nền tảng muốn công bố tỷ lệ hoàn tất khóa học theo chi nhánh, nhóm tuổi và tuần để giúp quản lý chất lượng đào tạo.

Dữ liệu nguồn giả định:

| Mã học viên | Chi nhánh | Nhóm tuổi | Khóa học | Hoàn tất |
| --- | --- | --- | --- | --- |
| L001 | Bắc | 18–24 | A | Có |
| L002 | Bắc | 18–24 | A | Không |
| L003 | Bắc | 25–34 | A | Có |
| L004 | Nam | 18–24 | A | Có |
| L005 | Nam | 25–34 | A | Không |
| L006 | Nam | 25–34 | A | Có |

Một báo cáo toàn hệ thống có thể trả “4/6 học viên hoàn tất khóa A”. Dữ liệu đủ chi tiết để phân tích nhưng nhóm rất nhỏ, nên cần giới hạn người xem và ngữ cảnh chia sẻ.

Nếu lọc theo **chi nhánh Bắc + tuổi 25–34**, kết quả còn đúng **một học viên**, và tỷ lệ hoàn tất 100% trở thành thông tin về cá nhân đó.

Nếu công bố “Bắc: 2/3 hoàn tất” cùng “Bắc, 18–24: 1/2 hoàn tất”, người xem có thể lấy hiệu hai nhóm và suy ra rằng học viên duy nhất trong nhóm “Bắc, 25–34” đã hoàn tất.

**Điều cần kiểm soát không chỉ là từng ô riêng lẻ:** mối liên hệ giữa tổng, nhóm con, bộ lọc và thời điểm cập nhật cũng là kênh suy luận.

### Phương án tốt hơn cho dashboard

- Chỉ hiển thị mức tổng hợp thực sự phục vụ mục tiêu quản lý.
- Gộp nhóm tuổi hoặc khu vực khi phân tách quá chi tiết.
- Ẩn ô có ít người đóng góp **và** kiểm tra ô tổng hoặc ô bù có thể làm lộ giá trị đã ẩn.
- Giới hạn tổ hợp bộ lọc tùy ý; ưu tiên các chiều phân tích được đánh giá trước.
- Cân nhắc chỉ số ở tần suất tháng thay vì theo phút/ngày nếu đủ cho nghiệp vụ.
- Phân quyền mức xem, tải dữ liệu và truy vấn API; quản lý tác động của các báo cáo đã phát hành.
- Với số liệu công khai, xét thêm các phương pháp bảo vệ bằng xác suất và giới hạn ngân sách truy vấn khi phù hợp.

**Lưu ý:** không có con số “ít nhất N người là luôn an toàn” áp dụng cho mọi báo cáo. Ngưỡng nhỏ nhất là công cụ giảm rủi ro, phải đi kèm phân tích khả năng suy luận và môi trường công bố.

## 5. Đánh giá rủi ro dựa trên bối cảnh, không dựa trên tên gọi

Trước khi chia sẻ số liệu tổng hợp, trả lời những câu hỏi:

| Yếu tố | Câu hỏi kiểm tra | Dấu hiệu rủi ro |
| --- | --- | --- |
| **Quy mô nhóm** | Có bao nhiêu **người phân biệt**, không phải bao nhiêu sự kiện, góp vào mỗi ô? | Nhóm nhỏ hoặc cá nhân có rất nhiều sự kiện. |
| **Đặc điểm hiếm** | Có giá trị, tổ hợp hoặc ngoại lệ nào chỉ thuộc ít người? | Nhóm nghề/địa điểm/tuổi hiếm, giá trị cực trị. |
| **Độ chi tiết** | Bộ lọc thời gian, địa điểm, ngành, khóa học cụ thể tới đâu? | Ngày/giờ, địa điểm hẹp và nhiều chiều phân tách. |
| **Khả năng liên kết** | Người nhận có danh sách, dữ liệu công khai hoặc báo cáo khác không? | Có thể biết thành viên nhóm hoặc suy ra ai vừa tham gia. |
| **Truy vấn lặp** | Có thể gọi API thay bộ lọc không giới hạn hoặc xem nhiều kỳ liên tiếp không? | Phép trừ, giao và so sánh có thể tách một người. |
| **Độ nhạy cảm** | Chỉ số liên quan sức khỏe, tài chính, học lực, kỷ luật hoặc hồ sơ hành vi? | Hậu quả lớn dù chỉ biết “có/không” của một thuộc tính. |
| **Bên nhận/mục đích** | Dashboard nội bộ giới hạn truy cập hay dữ liệu mở? | Công bố rộng, chuyển đối tác, mục đích không xác định. |
| **Thời gian tồn tại** | Có thể ghép dữ liệu nhiều tháng/năm hay lưu lại bản xuất? | Tăng dữ liệu phụ trợ và phạm vi phân tích theo thời gian. |

Đánh giá không chỉ xem xác suất biết đúng tên. Việc phân loại, theo dõi hoặc suy luận về **một nhóm rất nhỏ** cũng có thể gây thiệt hại thực tế.

### Người đóng góp khác với số sự kiện

Một báo cáo có “10.000 lượt truy cập” nhưng chỉ đến từ **ba học viên** không có cùng mức bảo vệ như báo cáo có 10.000 người dùng riêng biệt. Khi thiết kế ngưỡng, cần biết **đơn vị bảo vệ** là tài khoản, cá nhân hay sự kiện; một người có thể có nhiều tài khoản hoặc tạo vô số lượt truy cập.

Nếu chỉ dùng `COUNT(*)` để quyết định nhóm an toàn, hệ thống có thể đánh giá nhầm quy mô nhóm khi nhiều dòng thuộc cùng một người.

## 6. Các kỹ thuật giảm rủi ro tái nhận diện

Không có một biện pháp đơn lẻ giải quyết được mọi tình huống. Cần chọn phương pháp theo mục đích, bên nhận và mức độ nhạy cảm.

### 6.1. Giảm độ chi tiết (*generalization/coarsening*)

Thay ngày bằng tháng, vị trí chính xác bằng khu vực, tuổi chính xác bằng khoảng tuổi, hoặc khóa học cụ thể bằng nhóm chủ đề.

Ví dụ:

| Trước | Sau khi gộp |
| --- | --- |
| 08:35 ngày 12/11 | Tháng 11 |
| 23 tuổi | Nhóm tuổi 18–24 |
| Một phòng học cụ thể | Cơ sở/chi nhánh |
| Một bài học có hai người dùng | Nhóm khóa học rộng hơn |

Gộp nhóm làm giảm khả năng tìm ra cá nhân duy nhất, nhưng cũng giảm độ chính xác phân tích. Nên bắt đầu bằng độ chi tiết ít nhất mà nghiệp vụ cần, sau đó đánh giá kỹ trước khi bổ sung chiều mới.

### 6.2. Ngưỡng số người đóng góp (*minimum contributor threshold*)

Một hệ thống có thể không công bố các nhóm có ít hơn `k` người đóng góp phân biệt. Nếu đặt ngưỡng minh họa `k = 10`, một ô chỉ có 7 người không được xuất nguyên.

**Giới hạn:** k là thông số thiết kế theo đánh giá rủi ro, không phải số luật định phổ quát hoặc đảm bảo vô danh. Nếu công bố tổng nhóm và các nhóm khác, giá trị ô nhỏ có thể bị suy ra bằng phép trừ.

### 6.3. Ẩn ô thứ cấp (*complementary/secondary suppression*)

Giả sử báo cáo ghi:

| Nhóm | Số người |
| --- | ---: |
| A | 21 |
| B | 14 |
| C | *Ẩn vì nhóm nhỏ* |
| **Tổng** | **38** |

Người xem lập tức biết C có `38 - 21 - 14 = 3` người. Việc ẩn ô C là **chưa đủ**. Có thể cần ẩn thêm ô khác, ẩn tổng hoặc gộp các nhóm để ngăn suy ra giá trị bị che.

Quyết định che phải xét toàn bộ các ô và các báo cáo có thể liên kết; che một ô trong một trang không ngăn suy luận từ một trang khác.

### 6.4. Làm tròn, phân nhóm giá trị và hạn chế giá trị cực trị

Có thể hiển thị “khoảng 1.200” thay vì “1.203”, dùng khoảng thay vì điểm số chính xác hoặc nhóm nhỏ thành “Khác”. Tuy nhiên:

- Làm tròn có thể vẫn bộc lộ thông tin ở nhóm nhỏ.
- Giá trị cực trị có thể khiến trung bình dễ suy ra dữ liệu của một người.
- Việc gộp “Khác” không an toàn nếu nhóm mới chỉ có một cá nhân.
- Nhiều số liệu làm tròn theo các bộ lọc vẫn có thể hỗ trợ suy luận.

Vì vậy, làm tròn là biện pháp bổ sung, không phải bằng chứng ẩn danh độc lập.

### 6.5. Giới hạn truy vấn, bộ lọc và quyền truy cập

Đặt ràng buộc cho độ chi tiết của bộ lọc, số lần truy vấn, xuất hàng loạt, cửa sổ thời gian và việc tạo nhiều kết quả gần giống nhau. Với dashboard nội bộ, phân quyền theo vai trò và nhu cầu sử dụng, ghi nhật ký truy cập **vừa đủ** và kiểm tra sử dụng sai mục đích.

**Rate limit đơn thuần** chỉ làm chậm truy vấn, không ngăn được phép trừ nếu vài truy vấn đã đủ. Cần xem xét cấu trúc truy vấn, quan hệ giữa báo cáo và toàn bộ khả năng truy cập dữ liệu.

### 6.6. Tách dữ liệu nguồn và bản tổng hợp

Cung cấp dashboard từ bảng tổng hợp riêng, với quyền hạn chế. Người dùng báo cáo không cần quyền truy cập bảng sự kiện thô. Cần quản lý cả pipeline tạo bảng tổng hợp, khu vực trung gian, snapshot, bản xuất CSV và log truy vấn.

Dù bảng tổng hợp giảm chi tiết, dữ liệu gốc và dữ liệu trung gian vẫn có thể là dữ liệu cá nhân và phải được bảo vệ trong suốt thời gian lưu giữ.

## 7. K-anonymity, l-diversity, t-closeness: hiểu đúng phạm vi

Một số phương pháp kinh điển được dùng khi xuất bảng dữ liệu mức bản ghi đã khử định danh.

### 7.1. K-anonymity

Một bảng có tính chất **k-anonymity** đối với bộ thuộc tính định danh gián tiếp (*quasi-identifiers*) đã chọn nếu mỗi tổ hợp các thuộc tính này xuất hiện ít nhất `k` lần. Ví dụ, bộ `{khu_vực, nhóm_tuổi, nghề_nghiệp}` phải có ít nhất 5 bản ghi cho mỗi tổ hợp khi đặt `k=5`.

Ưu điểm: giảm tình huống một tổ hợp quasi-identifier chỉ trỏ vào một bản ghi. Hạn chế:

- Phụ thuộc **bộ quasi-identifier** được chọn và nguồn dữ liệu ngoài mà kẻ phân tích có thể biết.
- Nếu mọi bản ghi trong nhóm đều có cùng một thuộc tính nhạy cảm, người xem vẫn có thể suy ra thuộc tính đó dù không phân biệt được bản ghi nào là của ai.
- Không tự bảo vệ các kết quả thống kê động, truy vấn liên tiếp hoặc dữ liệu mới được công bố theo thời gian.

### 7.2. L-diversity

**L-diversity** bổ sung yêu cầu đa dạng nhất định của thuộc tính nhạy cảm trong từng nhóm tương đương, nhằm giảm nguy cơ một nhóm có cùng một giá trị nhạy cảm. Việc triển khai có nhiều biến thể; “có `l` giá trị khác nhau” không đủ trong mọi tình huống nếu phân phối lệch mạnh hoặc các giá trị có cùng ý nghĩa nhạy cảm.

### 7.3. T-closeness

**T-closeness** xem khoảng cách giữa phân phối thuộc tính nhạy cảm trong nhóm và phân phối trên toàn bộ tập dữ liệu, nhằm hạn chế việc học được quá nhiều thông tin từ việc biết một cá nhân thuộc nhóm.

Đây là các kỹ thuật hỗ trợ cho một số mô hình phát hành dữ liệu, **không phải giấy chứng nhận an toàn**. Chúng có thể khó đáp ứng khi dữ liệu nhiều chiều, thưa hoặc thay đổi liên tục. Nhóm cần đánh giá khả năng liên kết và kênh suy luận cụ thể thay vì chỉ ghi “đã đạt k-anonymity”.

> **Phân biệt:** quy tắc “mỗi ô báo cáo phải có ít nhất k người” và tiêu chuẩn k-anonymity cho bảng dữ liệu mức bản ghi có liên quan về trực giác nhóm tối thiểu, nhưng không phải cùng một định nghĩa kỹ thuật.

## 8. Differential Privacy: giới hạn ảnh hưởng của một cá nhân lên kết quả

**Differential privacy (DP)** là khung bảo vệ có định nghĩa toán học: kết quả của cơ chế phân tích được thiết kế sao cho khó phân biệt việc một cá nhân có hay không có trong tập dữ liệu, theo các tham số bảo vệ cụ thể.

Trực giác: nếu thêm hoặc bớt dữ liệu của một người làm thay đổi đáng kể kết quả công bố, người quan sát có thể suy luận về người đó. DP nhằm **giới hạn mức thay đổi phân phối kết quả** giữa hai tập dữ liệu chỉ khác đóng góp của một đơn vị riêng tư.

Một cách diễn đạt phổ biến của `(\varepsilon,\delta)`-DP là:

\[
\Pr[M(D)\in S] \le e^{\varepsilon}\Pr[M(D')\in S] + \delta
\]

trong đó:

- `M` là cơ chế phân tích có ngẫu nhiên;
- `D` và `D'` là hai tập dữ liệu “lân cận” theo định nghĩa đóng góp riêng tư đã chọn;
- `S` là một tập kết quả quan sát;
- `\varepsilon` và `\delta` quy định mức giới hạn khác biệt được cho phép.

Nói đơn giản, `\varepsilon` nhỏ hơn thường tương ứng với bảo vệ mạnh hơn **trong cùng mô hình**, nhưng thường cần thêm nhiễu hoặc đánh đổi độ chính xác. Không có một giá trị `\varepsilon` “đủ tốt” cho mọi trường hợp; phải xét tập dữ liệu, loại truy vấn, nguy cơ, công bố lặp, mô hình lân cận và các tham số khác.

### 8.1. Ví dụ đếm có nhiễu

Thay vì trả chính xác “47 học viên hoàn tất”, cơ chế có thể trả một giá trị ngẫu nhiên gần 47. Mức nhiễu phải được tính dựa trên **độ nhạy truy vấn**, định nghĩa “một người đóng góp” và ngân sách quyền riêng tư.

Nếu một người có thể tạo hàng nghìn sự kiện, không thể giả định độ nhạy của `COUNT(*)` bằng 1 ở cấp **cá nhân**. Cần giới hạn đóng góp của mỗi cá nhân hoặc thay đổi định nghĩa chỉ số trước khi tính nhiễu.

Ví dụ công thức khái niệm cho một thống kê đếm có độ nhạy `\Delta f` dưới cơ chế Laplace thuần DP:

\[
\text{Kết quả công bố} = f(D) + \operatorname{Laplace}(0,\Delta f/\varepsilon)
\]

Công thức này minh họa cơ chế; **không phải mã triển khai production**. Phải xác định dữ liệu lân cận, giới hạn đóng góp, tham số, xử lý truy vấn lặp và kiểm định đúng thư viện/cơ chế trước khi sử dụng.

### 8.2. Những điều DP không tự giải quyết

- **Dữ liệu đầu vào vẫn cần bảo vệ:** DP ở đầu ra không mã hóa hoặc xóa dữ liệu gốc.
- **Không bảo vệ tuyệt đối:** DP cung cấp bảo đảm định lượng theo mô hình và ngân sách đã chọn, không bảo đảm mọi thuộc tính của một cá nhân đều không thể suy ra.
- **Lặp truy vấn tiêu hao bảo vệ:** công bố nhiều kết quả có thể cộng dồn tổn thất riêng tư (*composition*). Chỉ “thêm nhiễu” vào từng báo cáo mà không quản lý ngân sách là chưa đủ.
- **Không thay thế mục đích/căn cứ xử lý:** sử dụng DP không miễn nghĩa vụ thông báo, giới hạn mục đích, chia sẻ hoặc lưu giữ.
- **Không tự xóa rủi ro nhóm:** chỉ số tổng hợp có thể vẫn dẫn đến kết luận về một nhóm, dù đóng góp của từng cá nhân được giới hạn theo DP.

DP phù hợp khi cần công bố/thực hiện nhiều phân tích thống kê và có khả năng vận hành quy trình định nghĩa đơn vị bảo vệ, kiểm soát đóng góp, quản lý ngân sách, đánh giá độ chính xác và giám sát.

## 9. Thiết kế API và pipeline tổng hợp an toàn hơn

### 9.1. Phân tách đường dữ liệu

~~~mermaid
flowchart LR
    A["Ứng dụng học tập"] --> B["Sự kiện cần thiết<br/>đã giới hạn thu thập"]
    B --> C[("Kho dữ liệu gốc<br/>quyền truy cập hạn chế")]
    C --> D["Pipeline tổng hợp<br/>theo mục đích đã duyệt"]
    D --> E["Đánh giá ngưỡng, lọc và<br/>rủi ro suy luận"]
    E --> F[("Bảng chỉ số<br/>được kiểm soát")]
    F --> G["Dashboard / API<br/>phân quyền theo nhu cầu"]
    G --> H["Người dùng nội bộ<br/>hoặc bên nhận được phép"]
    C --> I["Lưu giữ / xóa nguồn"]
    F --> J["Hạn lưu và thu hồi<br/>bảng/bản xuất"]
~~~

Trong thiết kế này, dashboard không gọi trực tiếp bảng sự kiện cá nhân. Pipeline chỉ tạo các chiều và chỉ số cần thiết, có quy tắc công bố, bên nhận được xác định, thời hạn giữ và khả năng xử lý khi cần thay đổi hoặc rút dữ liệu.

### 9.2. Mẫu SQL minh họa: đếm người phân biệt

Giả sử có bảng `learning_events` gồm `learner_id`, `course_id`, `completed_at`. Nếu mục đích là đếm người đã hoàn tất theo khóa và tháng, có thể bắt đầu bằng:

~~~sql
SELECT
    course_id,
    DATE_TRUNC('month', completed_at) AS month_bucket,
    COUNT(DISTINCT learner_id) AS distinct_learners
FROM learning_events
WHERE event_type = 'course_completed'
GROUP BY course_id, DATE_TRUNC('month', completed_at);
~~~

Cú pháp `DATE_TRUNC` phụ thuộc hệ quản trị CSDL; đoạn SQL chỉ minh họa ý tưởng, chưa tự bảo vệ privacy. Các vấn đề còn phải giải quyết:

1. Một người có thể có nhiều ID hoặc tài khoản; cần xác định đúng đơn vị đóng góp.
2. Kết quả nhóm nhỏ hoặc thuộc tính hiếm có thể lộ thông tin.
3. Tổng, nhóm con và các thời kỳ khác nhau có thể cho phép phép trừ.
4. Việc một người hoàn tất nhiều khóa có thể khiến báo cáo liên kết được hành vi.
5. Quyền xem dashboard, xuất CSV và chạy truy vấn tùy chỉnh vẫn cần được kiểm soát.

### 9.3. Ngưỡng nhóm là điều kiện cần kiểm tra, chưa phải kết luận

Ví dụ có thể thêm `HAVING COUNT(DISTINCT learner_id) >= 10` để loại bỏ các nhóm dưới ngưỡng minh họa:

~~~sql
SELECT
    course_id,
    DATE_TRUNC('month', completed_at) AS month_bucket,
    COUNT(DISTINCT learner_id) AS distinct_learners
FROM learning_events
WHERE event_type = 'course_completed'
GROUP BY course_id, DATE_TRUNC('month', completed_at)
HAVING COUNT(DISTINCT learner_id) >= 10;
~~~

**Cảnh báo thiết kế:** truy vấn này **không tự bảo đảm chống tái nhận diện**. Nếu ứng dụng đồng thời cho xem tổng, nhóm con chồng lấn hoặc các truy vấn nhiều bộ lọc, kết quả có thể tiết lộ nhóm đã bị ẩn. Hãy dùng ngưỡng như **một bước** trong quy trình đánh giá, kèm kiểm tra ô bù, giới hạn chiều báo cáo, phân quyền và phương pháp bổ sung phù hợp.

### 9.4. Sự kiện nào cần đi vào log và phân tích?

Ngay cả một sản phẩm chỉ hiển thị số tổng cũng có thể thu mọi thông tin người dùng ở tầng telemetry, sau đó tổng hợp. Cách làm này chưa tuân thủ nguyên tắc giảm thu thập nếu dữ liệu thô không cần thiết.

Một đặc tả sự kiện nên mô tả rõ: mục đích, các trường cần thiết, đối tượng dữ liệu, thời gian giữ, nơi nhận, rủi ro liên kết và cách xử lý yêu cầu của chủ thể dữ liệu. Có thể chọn **đếm ngay tại nguồn**, gửi thống kê theo lô hoặc dùng dữ liệu tổng hợp trong hệ thống riêng nếu vẫn đáp ứng yêu cầu kinh doanh và rủi ro được quản trị.

## 10. Tập dữ liệu công bố khác báo cáo nội bộ như thế nào?

Các kết quả có thể có cùng hình dạng bảng nhưng mức rủi ro khác nhau:

| Ngữ cảnh | Điểm cần lưu ý |
| --- | --- |
| Dashboard nội bộ cho nhóm vận hành | Người xem có thể có kiến thức chi tiết về học viên; cần quản trị quyền và giám sát việc ghép dữ liệu. |
| Báo cáo đối tác theo hợp đồng | Đối tác có thể có dữ liệu khách hàng của chính họ; cần kiểm soát mục đích, độ chi tiết, hợp đồng và việc dùng lại. |
| Công bố mở trên website | Nguồn dữ liệu phụ trợ không thể kiểm soát; kết quả có thể được lưu và kết hợp lâu dài. |
| API cho phép truy vấn linh hoạt | Một người có thể tạo nhiều truy vấn gần giống nhau, kể cả nhóm nhỏ bị che trực tiếp. |
| Bản tải xuống định kỳ | Bản tháng này có thể ghép với tháng trước, làm lộ sự thay đổi của một cá nhân hoặc nhóm. |

Trước khi phát hành số liệu ra ngoài, cần xem **ai có thể tiếp cận kết quả trong tương lai**, liệu có thể thu hồi bản sao đã chia sẻ và các loại dữ liệu phụ trợ sẽ xuất hiện sau đó hay không. Một đánh giá “không nhận diện được hôm nay” có thể không giữ nguyên khi nguồn dữ liệu và kỹ thuật liên kết thay đổi.

## 11. Tích hợp vòng đời dữ liệu và Privacy by Design

Tổng hợp là một biện pháp giảm rủi ro, nhưng không thay thế các câu hỏi pháp lý và quản trị trong vòng đời dữ liệu cá nhân.

### 11.1. Mục đích và căn cứ xử lý

Đặt câu hỏi trước khi thu thập: quản lý cần thống kê nào để vận hành hoặc cải thiện khóa học? Có thể dùng số tổng thay vì lưu lịch sử mức cá nhân? Hoạt động thu thập và xử lý có căn cứ nào phù hợp theo pháp luật áp dụng?

Không coi “chỉ dùng cho số liệu tổng hợp” là căn cứ tự động để thu thập bất kỳ dữ liệu nào. Nếu chuyển sang mục đích mới, phải đánh giá lại tính cần thiết, căn cứ xử lý và thông báo phù hợp.

### 11.2. Minh bạch với người dùng

Thông báo nên giải thích các loại dữ liệu được thu thập, mục đích phân tích, chia sẻ, lưu giữ và quyền có thể thực hiện. Không tuyên bố dữ liệu “hoàn toàn ẩn danh” khi thực tế chỉ xóa tên hoặc có nguy cơ tái nhận diện đáng kể.

Việc số liệu hiển thị là tổng hợp không xóa đi trách nhiệm đối với dữ liệu cá nhân **ở các bước trước khi tạo ra tổng hợp**.

### 11.3. Quyền của chủ thể dữ liệu

Dữ liệu gốc và dữ liệu giả danh còn liên kết được với cá nhân có thể thuộc phạm vi quyền truy cập, sửa, xóa, hạn chế/phản đối hoặc các quyền khác tùy bối cảnh pháp lý. Quy trình cần xác định từng nguồn và bên nhận liên quan.

Đối với số liệu đã được ẩn danh hóa thực sự, khả năng thực hiện một yêu cầu trên bản tổng hợp có thể khác với bản gốc vì không còn liên kết với cá nhân. Không được tự động kết luận rằng mọi bảng có nhãn “aggregate” đều nằm ngoài phạm vi quyền cá nhân; cần đánh giá tính nhận diện được theo thực tế.

### 11.4. Thời hạn lưu giữ và xóa

Cần có quy tắc riêng cho:

- **Dữ liệu gốc:** thông tin cá nhân, event stream, log, bản sao trong queue, backup.
- **Dữ liệu trung gian:** bảng tạm, kết quả join, tập dữ liệu huấn luyện, snapshot.
- **Kết quả tổng hợp:** dashboard, API cache, báo cáo định kỳ, bản xuất nội bộ/đối tác.

Dữ liệu tổng hợp có thể có thời hạn giữ khác nếu được đánh giá phù hợp, nhưng không có nghĩa giữ vô thời hạn là mặc nhiên chính đáng. Đặc biệt, các bảng nhóm nhỏ hoặc có khả năng nhận diện lại có thể vẫn cần kiểm soát như dữ liệu cá nhân.

Nếu một yêu cầu xóa hợp lệ được thực hiện tại nguồn, quy trình cần đánh giá kết quả đã chia sẻ: bản nào còn khả năng liên kết, có cần tính lại thống kê hay chặn tiếp tục sử dụng không, và nghĩa vụ nào áp dụng với bên nhận.

### 11.5. Chia sẻ và trách nhiệm

Trước khi chia sẻ cho đối tác, xác định mục đích, độ chi tiết, quyền tái sử dụng, khả năng kết hợp với dữ liệu riêng của đối tác, thời hạn giữ, nhà xử lý phụ và yêu cầu xử lý sự cố. Dùng TLS và API key bảo vệ đường truyền nhưng **không chứng minh bên nhận không thể suy luận lại cá nhân**.

### 11.6. Đánh giá tác động quyền riêng tư

Cân nhắc thực hiện Privacy Impact Assessment (PIA) hoặc Data Protection Impact Assessment (DPIA), theo tiêu chí pháp luật và quy trình tổ chức áp dụng, nếu công bố dữ liệu rất chi tiết, nhóm nhỏ, dữ liệu nhạy cảm, theo dõi quy mô lớn hoặc cung cấp API phân tích tự do nhiều chiều.

Đánh giá nên mô tả dữ liệu và bên nhận, mô hình đối tượng có thể khai thác, nguồn thông tin phụ trợ, khả năng suy luận, mức độ tác hại, các biện pháp giảm rủi ro và rủi ro còn lại.

## 12. Tình huống nghiên cứu: có nên chia sẻ số liệu “sức khỏe học tập” với doanh nghiệp?

Một nền tảng cung cấp khóa học nâng cao năng lực cho nhân viên. Đối tác doanh nghiệp muốn nhận dashboard về “nguy cơ không hoàn tất” theo **đơn vị, chi nhánh, vai trò và tuần**.

Nhóm Data đề xuất chỉ gửi tỷ lệ phần trăm để “đã là dữ liệu tổng hợp”. Tuy nhiên, nhiều phòng ban chỉ có 2–3 nhân viên; quản lý có sẵn danh sách người tham dự và lịch nghỉ. Kết quả 0%, 50% hay 100% theo tuần có thể làm lộ tình trạng từng người.

### Đánh giá bước đầu

| Câu hỏi | Rủi ro nhận diện và riêng tư |
| --- | --- |
| Bên nhận biết thành viên từng phòng không? | Có; nhóm nhỏ làm tỷ lệ có thể gắn với từng người. |
| Có thể so sánh các tuần không? | Có; thay đổi tỷ lệ có thể tiết lộ hành vi một người. |
| Có thể tự lọc theo vai trò/chi nhánh không? | Có; giao các điều kiện tạo nhóm rất nhỏ. |
| Chỉ số có thể gây ảnh hưởng bất lợi không? | Có; “nguy cơ không hoàn tất” có thể ảnh hưởng đánh giá nhân sự. |
| Dữ liệu có cần mức cá nhân để hỗ trợ học tập không? | Chưa chứng minh; có thể đánh giá ở cấp chương trình hoặc nhóm lớn hơn. |

### Thiết kế đề xuất để giảm rủi ro

1. **Xem lại mục đích:** đối tác cần đánh giá chất lượng chương trình hay giám sát từng nhân viên? Chỉ giữ mục đích cụ thể đã được xác định hợp lệ.
2. **Gộp nhóm phù hợp:** cung cấp số liệu ở cấp đủ rộng, giảm chiều kết hợp, ưu tiên xu hướng theo tháng nếu đáp ứng nghiệp vụ.
3. **Bảo vệ ô nhỏ và ô bù:** xem cả tổng, các nhóm con và các báo cáo khác có thể cộng/trừ.
4. **Hạn chế API truy vấn:** định nghĩa bộ chiều đã duyệt; không mặc định cho phép lọc từng người qua nhiều điều kiện.
5. **Kiểm soát bên nhận:** phân quyền, giới hạn sử dụng, thỏa thuận xử lý khi phù hợp và không tái chia sẻ ngoài mục đích.
6. **Xem xét hệ quả:** tránh dùng điểm dự đoán để xử lý bất lợi với cá nhân khi chưa đánh giá tính đúng đắn, minh bạch, quyền và các điều kiện pháp lý.
7. **Tài liệu hóa quyết định:** lưu thông tin rủi ro, mức tổng hợp đã chọn, phương án thay thế và lý do chấp nhận rủi ro còn lại.

**Kết luận tình huống:** tỷ lệ phần trăm không tự bảo đảm quyền riêng tư. Khi bên nhận biết những ai thuộc nhóm, một ô “100%” có thể đủ tiết lộ trạng thái từng người.

## 13. Sai lầm thường gặp và cách sửa

| Nhận định sai | Vì sao sai | Cách tiếp cận phù hợp |
| --- | --- | --- |
| “Đã bỏ tên và email nên đã ẩn danh.” | Tổ hợp thuộc tính, ID giả danh hoặc nguồn ngoài vẫn có thể nhận diện. | Đánh giá khả năng phân biệt, liên kết và suy luận theo bối cảnh. |
| “Chỉ hiển thị tổng hoặc trung bình nên không lộ ai.” | Nhóm một người, nhóm nhỏ hoặc phép trừ có thể tiết lộ giá trị cá nhân. | Xem quy mô người đóng góp, ô bù và toàn bộ kết quả có thể liên kết. |
| “Ngưỡng k=5/10/20 đảm bảo an toàn.” | Ngưỡng không chống mọi kiểu suy luận, truy vấn lặp hay thông tin phụ trợ. | Dùng ngưỡng cùng kiểm soát khác và đánh giá rủi ro thực tế. |
| “Có 100.000 event nên là nhóm rất lớn.” | Có thể chỉ từ vài người dùng. | Đo số cá nhân đóng góp và giới hạn đóng góp mỗi người. |
| “Làm tròn số là đủ.” | Vẫn có thể suy luận giá trị từ nhiều số liệu hoặc nhóm hiếm. | Đánh giá các báo cáo cùng nhau; giảm chiều và dùng biện pháp bổ sung. |
| “Đã thêm nhiễu là differential privacy.” | Cần định nghĩa lân cận, độ nhạy, tham số và quản lý công bố lặp. | Thiết kế cơ chế DP có kiểm chứng và quản lý ngân sách. |
| “Chỉ công bố tổng hợp nên không cần quan tâm dữ liệu gốc.” | Pipeline có thể vẫn thu, lưu và chia sẻ bản ghi cá nhân. | Giảm dữ liệu ngay lúc thu thập và kiểm soát toàn bộ vòng đời. |
| “Không có hacker nên không có rủi ro.” | Suy luận từ truy vấn hợp lệ vẫn có thể gây lộ hoặc dùng sai mục đích. | Kết hợp kiểm soát security với đánh giá privacy và mục đích xử lý. |

## 14. Bài tập thực hành: thiết kế một dashboard hạn chế suy luận

Một doanh nghiệp có 36 học viên trong ba phòng. Dashboard hiện cung cấp:

| Phòng | Số học viên | Số hoàn tất |
| --- | ---: | ---: |
| A | 19 | 13 |
| B | 15 | 10 |
| C | 2 | 1 |
| Tổng | 36 | 24 |

Người quản lý đã biết hai người thuộc phòng C. Nhóm kỹ thuật muốn ẩn duy nhất cột “Số hoàn tất” ở phòng C nhưng vẫn hiển thị các số còn lại.

**Câu hỏi**

1. Vì sao ẩn một ô phòng C chưa giải quyết được nguy cơ?
2. Có thể suy ra giá trị ô phòng C từ số liệu hiện tại không? Hãy nêu phép tính.
3. Nếu chỉ che kết quả của phòng C, nhưng API cho truy vấn “toàn bộ ngoại trừ phòng C”, rủi ro nào còn tồn tại?
4. Nêu ít nhất ba cách thay đổi báo cáo để phục vụ mục đích đánh giá chương trình mà giảm nguy cơ suy luận.
5. Nếu tổ chức muốn công bố dashboard trên Internet, cần đánh giá thêm điều gì so với chia sẻ nội bộ có giới hạn?

**Gợi ý tự kiểm tra**

1. Giá trị phòng C có thể suy từ tổng và hai nhóm còn lại; người nhận còn biết danh sách hai người.
2. `24 - 13 - 10 = 1`. Vì thế che một ô mà để ô tổng và các ô khác không che là chưa đủ.
3. Chỉ số của nhóm bị ẩn có thể được khôi phục bằng phép trừ giữa các truy vấn chồng lấn.
4. Có thể gộp phòng C vào nhóm lớn hơn; ẩn thêm các ô/tổng đủ để không suy ra giá trị; giới hạn bộ lọc; tổng hợp theo kỳ dài hơn; chỉ dùng thống kê cấp toàn doanh nghiệp nếu phù hợp mục đích.
5. Xem khả năng liên kết với nguồn công khai, truy vấn/bản tải không giới hạn, nguy cơ tái sử dụng về sau và khả năng không thu hồi được số liệu đã phát hành.

**Điều kiện đánh giá:** không có một kỹ thuật “che ô” áp dụng cơ học cho mọi trường hợp. Phương án phải được kiểm tra trên **tất cả bảng, tổng, API, khoảng thời gian và dữ liệu phụ trợ** mà người nhận có thể sử dụng.

## 15. Danh sách kiểm tra trước khi công bố hoặc chia sẻ dữ liệu tổng hợp

- [ ] Đã xác định rõ **mục đích** và lý do số liệu cần được tạo/chia sẻ.
- [ ] Đã giảm thu thập và giảm mức chi tiết từ nguồn; dữ liệu gốc không cần thiết không được lưu “phòng khi dùng sau”.
- [ ] Đã xác định **đơn vị đóng góp là cá nhân**, tránh nhầm số event với số người.
- [ ] Đã kiểm tra nhóm nhỏ, thuộc tính hiếm, giá trị cực trị và khả năng một ô phản ánh một cá nhân.
- [ ] Đã kiểm tra tính liên kết giữa tổng, nhóm con, các kỳ công bố và các bộ lọc khác nhau.
- [ ] Đã đánh giá dữ liệu phụ trợ mà bên nhận có thể có hoặc thu thập hợp lý.
- [ ] Đã chọn biện pháp phù hợp: gộp nhóm, ẩn ô và ô bù, giới hạn bộ lọc, phân quyền, DP khi cần.
- [ ] Đã đánh giá đánh đổi độ chính xác và khả năng sử dụng, ghi rõ giới hạn của số liệu.
- [ ] Đã có quyền truy cập, chính sách chia sẻ, thời hạn lưu, kiểm soát bản xuất và xử lý yêu cầu dữ liệu khi áp dụng.
- [ ] Đã cân nhắc PIA/DPIA và có người phê duyệt rủi ro còn lại cho ngữ cảnh chia sẻ.
- [ ] Đã có cơ chế đánh giá lại khi nguồn dữ liệu, quy mô, bộ lọc, bên nhận hoặc mục đích thay đổi.

## Ghi nhớ

**Tổng hợp dữ liệu là cách hữu ích để giảm lượng thông tin cá nhân cần xử lý, nhưng không tự động loại bỏ khả năng nhận diện lại.** Một chỉ số không có tên vẫn có thể tiết lộ thông tin về người thuộc nhóm nhỏ, bị phân biệt bởi thuộc tính hiếm, hoặc được suy ra qua phép trừ và liên kết nhiều kết quả. Bảo vệ quyền riêng tư đòi hỏi đánh giá **mục đích, người đóng góp, độ chi tiết, bên nhận, khả năng kết hợp dữ liệu và toàn bộ vòng đời**. Privacy by Design giúp đưa những kiểm soát đó vào ngay từ thiết kế dashboard, API và pipeline phân tích, đồng thời duy trì minh bạch, quyền của chủ thể dữ liệu, kiểm soát chia sẻ, lưu giữ và xóa.
