# Đánh giá ảnh hưởng đến chi phí, thời gian, rủi ro và lợi ích

## 1. Một thay đổi không chỉ có giá xây thêm

Nhóm đã chốt luồng duyệt qua web. Sau đó có đề nghị nhập nhiều phiếu bằng tệp để giảm công việc nhập lại. Phần bổ sung có thể đem lại lợi ích, nhưng còn ảnh hưởng đến kiểm tra số tiền, chứng từ, người nhận, lịch sử, quyền và báo cáo. Nếu ghép vào đợt đang làm, nó có thể làm chậm cả những lợi ích vốn đã được dự kiến cho phần web.

Đánh giá ảnh hưởng cần so cách tiếp tục theo phạm vi hiện hành với những cách xử lý đề nghị. BA không chỉ hỏi “thêm tính năng tốn bao nhiêu?”, mà còn hỏi công việc nào bị thay, quyết định nào đến muộn, rủi ro nào tăng hoặc giảm và lợi ích nào đổi về mức độ, phạm vi hoặc thời điểm.

Bốn mặt có liên hệ. Thêm kiểm tra có thể tăng công sức nhưng giảm rủi ro. Làm sớm một khả năng có thể đẩy ngày phát hành chung. Tiết kiệm thao tác chưa chắc là tiền chi giảm. Vì vậy, không cộng mọi ước lượng vào một số tổng mà không giữ nguồn và ý nghĩa.

Sau bài học, người học có thể:

- Chọn phương án nền, mốc đánh giá và phạm vi để so tác động tăng thêm.
- Truy vết từ thay đổi tới quy trình, dữ liệu, thiết kế, kiểm tra và vận hành.
- Phân biệt chi tiền tăng thêm, công sức nội bộ quy đổi và chi đã phát sinh.
- Tính ảnh hưởng lịch dựa trên phụ thuộc, nguồn lực và mốc hưởng lợi.
- Đánh giá rủi ro cùng biện pháp, chủ sở hữu và phần còn lại.
- So lợi ích mới với lợi ích bị trì hoãn, chi phí duy trì và các phương án triển khai.
- Viết kiến nghị có điều kiện và cập nhật khi bằng chứng thay đổi.

**Phạm vi học tập:** thay đổi bổ sung kênh nhập tệp vào luồng duyệt chi phí đang có phạm vi web. Mọi mã, kế hoạch, giờ công, mức giá, khoản giảm chi và rủi ro minh họa đều là giả định, không phải báo giá hoặc kết quả một dự án thật. Bài không dùng dữ liệu CRM, ba nhà cung cấp, hoàn tiền hoặc API giao hàng để cộng vào mô hình này.

## 2. Chọn đúng phương án nền và thời điểm đánh giá

Phương án nền là cách tổ chức dự kiến tiếp tục nếu chưa nhận thay đổi đang xét. Nó có thể đã có phạm vi, nguồn lực và lợi ích dự báo. Tác động tăng thêm phải so với nền đó, thay vì so với một thế giới không có bất kỳ chi phí hay công việc nào.

Trong ví dụ:

- **BASE-W:** hoàn thành phạm vi web theo yêu cầu đã chốt; chưa có nhập tệp.
- **CHG-F:** đề nghị bổ sung nhận phiếu qua tệp, vẫn giữ các kiểm soát duyệt.
- **T0:** mốc đánh giá đề nghị, không phải một ngày thực tế được cung cấp.
- **Kỳ lợi ích:** 24 tháng dịch vụ tính từ mốc bắt đầu hưởng lợi dự kiến của BASE-W. Kỳ kết thúc giữ cố định khi so các lựa chọn.

Phân tích cần nhìn từ T0: chi nào còn thay đổi được, nghĩa vụ nào đã có, công việc nào đã làm và lợi ích nào có thể đổi. Chi đã phát sinh cần báo trong lịch sử toàn dự án, nhưng không tự là lý do nhận một thay đổi làm phần tương lai bất lợi.

Một khoản giống nhau giữa các lựa chọn có thể được loại khỏi phép so tăng thêm nếu thực sự cùng số tiền, kỳ và điều kiện. Vẫn phải nói rõ điều đó. Khi thời điểm hoặc nghĩa vụ của nó đổi, cần đưa phần chênh lệch vào; không giấu dưới nhãn “chi chung”.

Ví dụ bài chưa cung cấp tổng chi của BASE-W nên không thể kết luận toàn dự án web có lãi, hoàn vốn hay đáng đầu tư nhất. Mô hình chỉ so tác động của CHG-F đối với nền đã chọn.

## 3. Xác nhận nội dung thay đổi trước khi ước lượng

Một đề nghị “hỗ trợ Excel” hoặc “nhập hàng loạt” còn quá rộng. Cần biết người dùng muốn làm gì, dữ liệu nào được nhận và điều gì xảy ra khi có lỗi.

| Góc cần làm rõ | Câu hỏi ảnh hưởng đến ước lượng |
|---|---|
| Mục tiêu và khối lượng | Ai đang nhập lại, bao nhiêu phiếu, mức lặp và lỗi nào cần giảm? |
| Dữ liệu | Một dòng là một phiếu hay một mục chi; có mã phiếu, số tiền, chứng từ và đơn vị nào? |
| Kiểm tra | Định dạng, số nguyên dương, chứng từ, ngưỡng và danh mục được kiểm tra ở đâu? |
| Tiếp nhận và phản hồi | Phản hồi theo dòng hay theo tệp; người dùng biết phần nào được nhận, phần nào cần sửa bằng cách nào? |
| Gửi lại | Làm sao nhận diện một lần gửi hoặc một phiếu để không tạo tác động ngoài thiết kế được xác nhận? |
| Quyền | Ai được nhập, xem kết quả, sửa hoặc thực hiện quyết định duyệt? |
| Vận hành | Ai quản trị mẫu, danh mục, lỗi dữ liệu và thay đổi phiên bản? |
| Đối chiếu | Cách giữ giao đầu, lịch sử và sự kiện bắt đầu cho báo cáo chung? |

Để có một mô hình tính được, bài **giả định phạm vi ứng viên**: một mẫu tệp cố định, mỗi dòng là một phiếu có mã nhận diện được quản lý; kiểm tra và phản hồi theo từng phiếu; phiếu chưa đủ điều kiện không được chọn cấp. Cách tiếp nhận độc lập theo phiếu là giả định thiết kế cần xác nhận, không phải yêu cầu người dùng đã cung cấp.

Cơ chế gửi lại, giới hạn khối lượng, quyền, liên kết chứng từ và phản hồi phải được làm rõ trước khi chốt phạm vi thật. Các con số sau có điều kiện theo mẫu ứng viên; nếu đổi cách tiếp nhận, số dòng hoặc điểm nối, phải xem lại ước lượng. Không thể dùng một tổng số minh họa để cam kết một khả năng nhập tệp không giới hạn.

## 4. Giữ các kiểm soát nghiệp vụ trong mọi lựa chọn

Dữ kiện của ca duyệt:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm hoặc phần thập phân không hợp lệ; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao phiếu vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Sự kiện giao, bắt đầu xử lý và hoàn tất phải được phân biệt.

Kênh tệp không được bỏ kiểm tra chỉ vì web đã kiểm tra ở màn hình. Dữ liệu có thể đi qua đường khác, bị chuyển kiểu hoặc được làm tròn trước khi tới phần xử lý. Cần kiểm tra điểm nhập và hành vi đầu-cuối của kênh mới.

Một mô hình BPMN có thể cho thấy trách nhiệm nhập, trả lỗi, bổ sung và giao đúng vai trò. Bảng quyết định có thể diễn đạt số tiền → chứng từ → ngưỡng. Thay đổi kênh nhập không tự cho phép đổi các điều kiện đó; thiết kế cần dẫn tới bằng chứng kiểm tra.

Không có lựa chọn nào trong bài cho phép đổi kiểm soát để giữ lịch. Nếu chưa có cách đáp ứng đủ bằng chứng, có thể giữ BASE-W, tiếp tục thử giới hạn hoặc điều chỉnh đề nghị theo thẩm quyền. Không nhận phương án rẻ hơn bằng cách chấp nhận phân cấp sai.

## 5. Truy vết thay đổi để tìm công việc bị ảnh hưởng

Có thể bắt đầu từ CHG-F và xem các quan hệ:

| Phần bị ảnh hưởng | Vì sao cần xem | Công việc có thể phát sinh |
|---|---|---|
| Quy tắc và phạm vi | Kênh mới phải dùng đúng kiểm soát chung | Xác nhận cách biểu diễn tiền, chứng từ, điều kiện nhận và phản hồi |
| Quy trình | Có tiếp nhận, sửa lỗi và gửi lại theo tệp | Mô hình hóa đường đi, vai trò, ngoại lệ và bàn giao |
| Danh mục và quyền | Phiếu phải gắn đúng đơn vị/người nhận | Ánh xạ, kiểm tra mã, quyền nhập và quyền xử lý |
| Thiết kế, phần thực hiện | Có đường dữ liệu và giao diện phản hồi mới | Tạo mẫu, xử lý, tích hợp và dữ liệu kết quả |
| Sự kiện và lịch sử | Không được lấy thời điểm nạp tệp thay mốc nghiệp vụ tùy ý | Giữ cấp đầu, giao đầu, sửa cấp, bắt đầu và trạng thái thiếu |
| Kiểm tra | Bằng chứng web không tự bao phủ tệp | Thử kênh mới, điểm nối, ca biên, quyền và phần cũ có nguy cơ bị ảnh hưởng |
| Hướng dẫn và hỗ trợ | Người dùng phải biết sửa đúng phiếu và phiên bản mẫu | Đào tạo, hướng dẫn, đầu mối hỗ trợ và quản trị thay đổi mẫu |
| Lịch và nguồn lực | Việc mới có thể dùng người đang làm BASE-W | Đánh giá phụ thuộc, khả năng song song, việc làm lại và mốc dùng |
| Lợi ích và dịch vụ cũ | Chỉ có giảm chi khi công việc cũ thực sự ngừng được | Xác nhận điều kiện, thời điểm, khoản chi và trách nhiệm hiện thực hóa |

Đây là danh sách ứng viên ảnh hưởng, không phải kết luận mọi phần đều phải xây lại. Cần đội và chủ sở hữu xác nhận nội dung thực tế. Truy vết giúp tìm nơi cần điều tra, không tự thay ước lượng hoặc bằng chứng.

Nếu một bộ kiểm tra dùng chung thay đổi, xem các bên đang dùng nó. Nếu mẫu tệp chỉ thêm một ánh xạ mới nhưng không đổi bộ kiểm tra, phạm vi thử lại có thể khác. Cần lý do cho lựa chọn, tránh cả hai cực: chỉ thử dòng vừa sửa hoặc chạy mọi thứ vô hạn không theo tác động.

## 6. Chi phí: giữ riêng tiền chi và công sức quy đổi

### 6.1. Ước lượng công việc tăng thêm

Giả định đội thực hiện đưa ước lượng CHG-F như sau. Đây là đầu vào học tập, không phải số giờ thực đã làm. Một giờ chỉ được tính một lần; kiểm tra/hướng dẫn không nằm ngầm trong các dòng phát triển rồi được cộng lại.

| Công việc tăng thêm | Giờ người dự kiến |
|---|---:|
| Làm rõ quy tắc áp dụng cho tệp, tiêu chí và tác động | 16 |
| Mẫu dữ liệu và ánh xạ danh mục | 24 |
| Xử lý nhận, kiểm tra và phản hồi lỗi | 48 |
| Lịch sử và ánh xạ sự kiện | 24 |
| Kiểm tra kênh mới và phần cũ liên quan | 32 |
| Hướng dẫn và chuẩn bị hỗ trợ | 16 |
| **Tổng** | **160** |

Giả định đơn giá nội bộ quy đổi là **300.000 đồng/giờ**, nên:

**160 × 300.000 = 48 triệu đồng công sức nội bộ quy đổi.**

Khoản 48 biểu diễn nguồn lực theo quy ước của mô hình. Nhân sự vẫn hưởng lương như cũ; chưa có giả định thuê thêm hay trả làm thêm. Vì vậy không tự đưa nó vào khoản chi tiền tăng thêm. Cần xem họ bị lấy khỏi công việc nào và mức định giá có phản ánh đúng sự đánh đổi nguồn lực không.

Một giờ phân tích hoặc kiểm tra không được miễn tính chỉ vì không tạo mã. Nếu nó cần để thay đổi được chấp nhận, cần nằm trong ước lượng hoặc được nêu rõ ở khoản khác. Ngược lại, không cộng lại thời gian đã nằm trong việc nền chung mà không xác định phần tăng thêm.

### 6.2. Khoản chi tiền tăng thêm

Bài giả định:

- Chi thiết lập bên ngoài trả một lần: **6 triệu đồng**.
- Chi vận hành tăng thêm: **2 triệu đồng cho mỗi tháng kênh tệp hoạt động**.
- Không có khoản tiền khác phát sinh trong phạm vi đã giả định; đây là điều kiện mô hình, không là bảo đảm về mọi triển khai thật.
- Chi vận hành chỉ bắt đầu khi kênh tệp hoạt động theo lựa chọn; không có phí trả trước hoặc phí ngừng trong ví dụ.

Nếu hoạt động 23 tháng, khoản chi tiền tăng thêm là **6 + 2 × 23 = 52 triệu đồng**. Cộng công sức quy đổi 48 để có góc nhìn nguồn lực rộng hơn thì phần chi tăng thêm tương ứng là **100 triệu đồng**, nhưng phải giữ hai thành phần riêng.

Không gọi cả 100 là tiền cần thanh toán thêm khi chỉ 52 thuộc mô hình chi tiền. Cũng không gọi 48 là không có giá trị vì lương không đổi; nó sử dụng năng lực và có thể làm chậm công việc khác.

### 6.3. Khoản chưa rõ và phần dự phòng

Khi áp dụng thật, cần xác nhận chi phí theo khối lượng, hỗ trợ, quyền sử dụng, môi trường, dữ liệu, lỗi tệp, bảo trì và phần trách nhiệm nội bộ. Khoản chưa biết không tự bằng 0. Nếu lập khoảng hoặc dự phòng, ghi nguồn, phạm vi và cách sử dụng; không cộng một tỷ lệ tùy ý rồi nhận mọi rủi ro đã được bao hết.

Chi xử lý rủi ro đã nằm trong 160 giờ không được cộng thêm lần nữa như một khoản chắc chắn. Phần rủi ro còn lại cần được ghi riêng. Nếu có mô hình tổn thất kỳ vọng được xác nhận, hãy tách nó với chi chắc phát sinh và kiểm tra đếm trùng trước tổng hợp.

## 7. Thời gian: tính từ phụ thuộc và người thực hiện

Giờ người không tự chia cho tám để thành ngày hoàn thành toàn dự án. Nhiều việc có thể song song; một chuyên gia cũng có thể bị chia cho nhiều việc. Cần lịch theo đầu vào, thời lượng trôi và năng lực theo vai trò.

### 7.1. Kế hoạch nền giả lập

Mốc 0 là bắt đầu kế hoạch từ T0; thời lượng dùng **ngày làm việc mô hình**, không phải ngày tháng thật. Giả định đầu vào đúng hạn, không có ngày nghỉ hoặc chờ quyết định ngoài những gì đã tính.

| Việc nền | Thời lượng | Phụ thuộc | Bắt đầu–hoàn thành sớm |
|---|---:|---|---|
| A. Chốt đặc tả và cách kiểm tra web | 3 | Không có trong phạm vi mô hình | 0–3 |
| B. Hoàn thiện luồng web | 7 | A | 3–10 |
| C. Tích hợp và kiểm tra | 5 | B | 10–15 |
| D. Chuẩn bị vận hành | 3 | C | 15–18 |
| E. Xem xét sẵn sàng | 2 | D | 18–20 |

Mốc sớm nền là **20**, còn phải có bằng chứng đạt để ra quyết định. Hai ngày xem xét không bảo đảm chấp thuận nếu kết quả còn sai.

### 7.2. Nếu ghép CHG-F vào cùng đợt

| Việc khi ghép thay đổi | Thời lượng | Phụ thuộc | Bắt đầu–hoàn thành sớm |
|---|---:|---|---|
| A′. Chốt đặc tả chung và tệp | 5 | Không có trong phạm vi mô hình | 0–5 |
| B′. Hoàn thiện luồng web | 7 | A′ | 5–12 |
| C′. Chuẩn bị mẫu và ánh xạ tệp | 3 | A′ | 5–8 |
| D′. Thực hiện xử lý tệp | 7 | C′ | 8–15 |
| E′. Ghép lịch sử và sự kiện | 3 | B′, D′ | 15–18 |
| F′. Tích hợp và kiểm tra chung | 5 | E′ | 18–23 |
| G′. Chuẩn bị vận hành | 3 | F′ | 23–26 |
| H′. Xem xét sẵn sàng | 2 | G′ | 26–28 |

Mốc sớm là **28**, chậm tám ngày làm việc mô hình so nền. Chuỗi A′–C′–D′–E′–F′–G′–H′ chi phối mốc này; B′ xong ở 12 nhưng E′ còn đợi D′ tới 15.

Bảng giả định các nhóm làm B′ và C′/D′ có thể hoạt động song song. Nếu dùng chung người, phải xếp nguồn lực lại và mốc có thể muộn hơn. Thời lượng của các việc cũng không bằng giờ tăng thêm chia tám: bảng giờ chỉ phần tăng thêm, còn lịch gồm cả việc nền, mức phân bổ và khoảng chờ theo mô hình.

Năm ngày kiểm tra F′ không có nghĩa công sức kiểm tra không tăng. Trong giả định, có thêm người kiểm tra để giữ thời lượng, và 32 giờ tăng thêm đã được tính. Nếu nguồn lực đó không có, lịch và chi phí phải được cập nhật.

Không ép các thời lượng giảm để giữ mốc 20 khi chưa có cách thực hiện và người xác nhận. Các lựa chọn có thể là làm sau, thu hẹp mẫu/tập người được hỗ trợ hợp lệ, bổ sung nguồn lực có căn cứ hoặc đổi mốc theo thẩm quyền.

## 8. Lợi ích: mức độ, phạm vi và thời điểm phải cùng rõ

Một thay đổi có thể làm tăng khả năng xử lý, giảm một khoản chi hoặc cải thiện chất lượng. Cần tách các loại, nguồn và điều kiện hiện thực hóa.

Giả định tài chính riêng để tiếp tục ví dụ:

| Đầu vào lợi ích | Giá trị | Điều kiện mô hình |
|---|---:|---|
| Giảm chi dịch vụ nhờ phạm vi web của nền | 18 triệu/tháng | Một khoản chi bên ngoài dự kiến ngừng được từ mốc hưởng lợi nền, đủ 24 tháng nếu giữ BASE-W |
| Giảm thêm chi nhập liệu bên ngoài nhờ tệp | 5 triệu/tháng hoạt động tệp | Khoản riêng, không nằm trong 18; chỉ phát sinh khi thay được phần dịch vụ và thực sự giảm thanh toán |
| Chi vận hành tăng thêm của tệp | 2 triệu/tháng hoạt động tệp | Đã nêu ở mục 6; không cộng lại một lần nữa ngoài công thức |
| Công sức nội bộ thay đổi | 48 triệu quy đổi một lần | Sử dụng nguồn lực theo quy ước; không làm khoản lương tiền mặt tự tăng |
| Chi thiết lập thêm bên ngoài | 6 triệu một lần | Không nằm trong khoản 48 hoặc phí vận hành tháng |

Khoản 18 và 5 là **dự báo có điều kiện**, không phải hóa đơn đã giảm hoặc lợi ích đã được đo. Cần chủ ngân sách và chủ quy trình xác nhận việc dừng dịch vụ, khối lượng, phạm vi cùng thời điểm. Không ghi lợi ích bắt đầu chỉ vì chức năng được bật.

Không lấy số tiền của một phiếu làm lợi ích tránh mất do giao đúng cấp. Cũng không lấy thời gian chờ nhân đơn giá nhân sự. Các kết quả chất lượng như đúng quy tắc, lịch sử rõ và ít thao tác lặp có thể quan trọng, nhưng bài chưa quy đổi chúng thành tiền hoặc đưa vào tổng.

### Giả định nối lịch với kỳ lợi ích

Tám ngày làm việc chậm ở mục 7 không tự bằng một tháng. Bài thêm một giả định riêng: tổ chức chỉ chuyển đổi và giảm phí dịch vụ ở đầu mỗi kỳ tháng; mốc 28 bị lỡ kỳ chuyển mà mốc 20 kịp. Vì vậy, ghép CHG-F làm **cả web và tệp bắt đầu muộn một kỳ tháng** trong mô hình lợi ích.

Giả định này cần lịch chuyển đổi và điều kiện thanh toán xác nhận khi làm thật. Nếu có thể chuyển giữa kỳ hoặc giảm phí theo ngày, phải tính lại. Không gắn hệ số một tháng vào tám ngày chỉ để công thức thuận tiện.

Kỳ xem xét vẫn có 24 tháng từ mốc hưởng lợi nền. Ghép cùng đợt chỉ còn **23 tháng hoạt động**. Lợi ích web bị trì hoãn một tháng là **18 triệu**, chưa được bù ở cuối vì mô hình giữ ngày kết thúc cố định. Nếu muốn kéo dài kỳ thêm một tháng, đó là phân tích khác và phải áp cùng cơ sở thời gian cho các lựa chọn.

## 9. So sánh ba cách xử lý đề nghị

Các lựa chọn cùng giữ các kiểm soát nghiệp vụ. Bỏ qua chiết khấu, thuế, lạm phát và giá trị thời gian của tiền để luyện phép tính; kết quả không phải NPV. Các chi phí nền không thay tổng hoặc nghĩa vụ theo giả định được loại khỏi phần so tăng thêm, không phải được coi toàn dự án không có chi.

- **O0 — Giữ BASE-W, chưa nhận tệp trong kỳ:** không có chi và lợi ích tăng thêm của CHG-F. Đây là mốc so, không có nghĩa toàn dự án web miễn phí hoặc không tạo giá trị.
- **O1 — Ghép tệp vào đợt đang làm:** chậm một kỳ lợi ích, web và tệp cùng hoạt động 23 tháng.
- **O2 — Giữ mốc web, triển khai tệp sau:** web hưởng lợi như nền; tệp bắt đầu sau ba kỳ tháng đầu của web, nên hoạt động 21 tháng trong cùng kỳ 24 tháng.

O2 có thêm giả định: 160 giờ, chi thiết lập 6 và phí tháng 2 vẫn đủ cho phần làm sau, gồm kiểm tra lại cùng chuẩn bị phát hành cần thiết; nguồn lực làm tệp không kéo chậm phạm vi web. Đây là giả định cần đội thực hiện xác nhận. Nếu tách đợt phát sinh thêm kiểm tra, công cụ, vận hành song song hoặc bàn giao, phải cộng phần tăng thêm và sửa lịch, không giữ số cũ cho đẹp.

### 9.1. Hai góc nhìn trên cùng phạm vi

Đơn vị: triệu đồng. Dấu âm là tác động bất lợi so với giữ nền.

| Thành phần tăng thêm của CHG-F | O0 | O1: ghép cùng đợt | O2: làm sau |
|---|---:|---:|---:|
| Lợi ích tệp gộp | 0 | 23 × 5 = 115 | 21 × 5 = 105 |
| Lợi ích web bị trì hoãn | 0 | -18 | 0 |
| Chi vận hành tệp tăng thêm | 0 | -23 × 2 = -46 | -21 × 2 = -42 |
| Chi thiết lập trả thêm | 0 | -6 | -6 |
| **Chênh lệch tiền mặt dự báo** | **0** | **45** | **57** |
| Công sức nội bộ quy đổi thêm | 0 | -48 | -48 |
| **Chênh lệch theo mô hình có tính nguồn lực nội bộ** | **0** | **-3** | **9** |

O1: 115 − 18 − 46 − 6 = **45 triệu chênh lệch tiền mặt**; trừ thêm 48 quy đổi nguồn lực là **-3 triệu** theo quy ước mô hình.

O2: 105 − 42 − 6 = **57 triệu chênh lệch tiền mặt**; trừ thêm 48 quy đổi nguồn lực là **9 triệu**.

Không cộng hai hàng tổng với nhau. Hàng nguồn lực đã bao gồm hàng tiền mặt và phần quy đổi nội bộ; chúng là hai góc nhìn của cùng thay đổi. Đơn giá giờ là giả định định giá nguồn lực, không tự là chi tiền mới hoặc một đo lường hoàn chỉnh mọi chi phí cơ hội.

O1 có nhiều tháng lợi ích tệp hơn O2, nhưng làm mất 18 lợi ích web và phát sinh thêm hai tháng phí tệp. Bởi vậy, “làm sớm luôn tốt hơn” không đúng với bộ giả định này.

### 9.2. Đối chiếu bằng lợi ích tổng

Giữ nền có lợi ích web dự báo **24 × 18 = 432**. O1 có web **23 × 18 = 414** và tệp **115**, tổng lợi ích được mô hình hóa **529**. Chênh lợi ích gộp với nền là **97**. Trừ chi tiền tăng thêm 52 cho **45**; tính thêm nguồn lực 48 cho **-3**.

O2 giữ lợi ích web **432**, thêm tệp **105**, chênh gộp **105**. Trừ chi tiền tăng thêm 48, gồm 42 vận hành và 6 thiết lập, cho **57**; tính thêm nguồn lực 48 cho **9**.

Hai cách tính khớp nhau. Khoản 432 chỉ là lợi ích đã mô hình hóa của nền, không phải toàn bộ doanh thu hoặc dòng tiền của tổ chức. Không trừ thêm chi chung BASE-W lần nữa khi đang đọc bảng tăng thêm, cũng không bỏ phần chi thay đổi thực tế nếu giả định chi chung không còn đúng.

### 9.3. Kết luận có giới hạn

Theo số và quy ước hiện tại, O2 thuận lợi hơn O1 về hai góc nhìn. Nó chưa chắc là lựa chọn cuối cùng: còn phải xác nhận phạm vi, nguồn lực, lợi ích thực sự giảm chi, điều kiện phát hành, rủi ro cùng chi làm sau. O0 vẫn là lựa chọn tham chiếu hợp lệ nếu bằng chứng chưa đủ để nhận đề nghị.

Một tổng dương không tự cho phép đầu tư hoặc dùng hệ thống. Một tổng âm theo mô hình nguồn lực cũng không tự cấm mọi quyết định; tổ chức có thể có lợi ích chất lượng cần thiết, nhưng phải giải thích căn cứ và thẩm quyền, không tự bịa số tiền để đổi dấu tổng.

## 10. Kiểm tra độ nhạy của các giả định có ảnh hưởng

### 10.1. Lịch và số tháng bị mất

Giữ lợi ích tệp 5/tháng, chi vận hành 2/tháng và chi một lần theo mô hình nguồn lực 54, gồm 48 nội bộ và 6 chi tiền. Xét O1 với d kỳ tháng bị chậm, ảnh hưởng cả web và tệp:

**Chênh lệch nguồn lực = (24 − d) × (5 − 2) − 54 − 18d.**

| Chậm d kỳ tháng | Tháng tệp hoạt động | Lợi ích web mất | Chênh lệch nguồn lực |
|---:|---:|---:|---:|
| 0 | 24 | 0 | 24 × 3 − 54 = **18** |
| 1 | 23 | 18 | 23 × 3 − 54 − 18 = **-3** |
| 2 | 22 | 36 | 22 × 3 − 54 − 36 = **-24** |

Đây là độ nhạy theo kỳ lợi ích, không phải công thức tự đổi mọi ngày chậm thành tháng. Kết quả nhạy với điều kiện chuyển đổi dịch vụ. Cần kiểm tra lịch và điều kiện giảm phí trước khi tin vào một tổng dương.

### 10.2. Mức lợi ích mới đủ để bằng 0

Gọi b là khoản chi nhập liệu tránh được mỗi tháng tệp thực sự hoạt động. Các phần khác giữ như bảng chính.

- O1: **23 × (b − 2) − 54 − 18 = 0**, nên b = 118/23, xấp xỉ **5,13 triệu/tháng**.
- O2: **21 × (b − 2) − 54 = 0**, nên b = 96/21, xấp xỉ **4,57 triệu/tháng**.

Các mức là ngưỡng số học theo góc nhìn có tính nguồn lực, không phải mức lợi ích doanh nghiệp đã cam kết hoặc ngưỡng phê duyệt tự động. Dùng giá trị đầy đủ khi tính; số làm tròn chỉ để trình bày.

Mức b = 5 của mô hình nằm dưới ngưỡng O1 và trên ngưỡng O2. Nếu không có xác nhận ngừng khoản chi tương ứng, một đầu vào “tiết kiệm 5” có thể không hiện thực hóa. Không dùng chỉ số số phiếu nhập để thay trực tiếp cho tiền chi đã giảm.

### 10.3. Công sức lớn hơn

Xét riêng tổng tăng thêm là 200 giờ thay vì 160, đơn giá vẫn 300.000 đồng/giờ. Công sức quy đổi thành **60 triệu**, tăng 12. Nếu mọi phần khác giữ nguyên:

- O1 theo góc nhìn nguồn lực: -3 − 12 = **-15 triệu**.
- O2 theo góc nhìn nguồn lực: 9 − 12 = **-3 triệu**.

Chênh lệch tiền mặt vẫn 45 và 57 nếu lương/chi tiền không đổi theo giả định. Trong thực tế 40 giờ thêm có thể làm lùi lịch hoặc cần thuê thêm; khi đó phải đổi cả mô hình. Đây chỉ là kiểm tra một đầu vào, chưa là kịch bản đầy đủ về việc tăng công sức.

Không đặt xác suất mặc định cho các hàng hoặc lấy trung bình làm lợi ích kỳ vọng chắc chắn. Nếu có dữ liệu đủ cho mô hình xác suất, cần nêu nguồn và cách các giả định liên hệ. Các kịch bản tự chọn chỉ giúp hiểu phạm vi tác động và câu hỏi cần kiểm chứng.

## 11. Rủi ro: xem cả điều thay đổi tạo ra và điều nó giảm được

Đánh giá rủi ro cần nêu nguyên nhân/điều kiện, sự kiện có thể xảy ra, hệ quả, chủ sở hữu, biện pháp và bằng chứng. Một câu “rủi ro kỹ thuật cao” chưa giúp chọn hành động.

Bảng sau là các **rủi ro giả định cần xem xét**, không phải sự cố đã quan sát hoặc xác suất đã đo:

| Mã | Sự kiện và tác động | Biện pháp/việc kiểm chứng đề xuất | Vai trò cần nhận trách nhiệm |
|---|---|---|---|
| RK1 | Đọc tệp chuyển số thập phân thành số nguyên, khiến đầu vào không hợp lệ đi tiếp | Giữ giá trị đầu vào, thử phần thập phân, không dùng làm tròn để hợp lệ; đối chiếu đường web/tệp | Chủ quy tắc, đội xử lý dữ liệu và kiểm tra |
| RK2 | Phiếu thiếu chứng từ được tạo cấp trước khi phản hồi lỗi | Kiểm tra trình tự và dấu vết trên kênh mới, không chỉ trạng thái cuối | Chủ quy trình, đội thực hiện và kiểm tra |
| RK3 | Mã đơn vị/người nhận không khớp danh mục hoặc quyền nhập chưa đúng | Làm rõ nguồn, quyền, ánh xạ, trường hợp không tìm thấy và trách nhiệm cập nhật | Chủ danh mục, chủ quyền và vận hành theo phân công |
| RK4 | Gửi lại một tệp hoặc một phiếu tạo thêm bản ghi/tác động ngoài thiết kế | Xác nhận khóa, định danh lần nhận, trạng thái và cách gửi lại; kiểm tra cả phản hồi lẫn dữ liệu | Chủ dữ liệu, chủ quy trình và đội thực hiện |
| RK5 | Báo cáo lấy lúc nạp tệp hoặc giao gần nhất thay giao đầu; thiếu bắt đầu thực tế | Hợp đồng sự kiện và phép đối chiếu theo mã, lịch sử cùng các trạng thái thiếu dữ liệu | Chủ dữ liệu và người phụ trách báo cáo |
| RK6 | Việc thêm dùng người của web hoặc làm lại điểm nối, khiến mốc hưởng lợi trễ | Xác nhận năng lực, phụ thuộc và mốc chuyển; đánh giá cách làm sau như O2 | Người quản lý phạm vi, đội và chủ lợi ích |
| RK7 | Tệp có hoạt động nhưng dịch vụ nhập liệu cũ chưa giảm được thanh toán | Xác nhận điều kiện ngừng, phạm vi thay thế và bằng chứng chi theo kỳ | Chủ ngân sách/chủ khoản chi |
| RK8 | Phát hành tách đợt làm phát sinh công sức hỗ trợ/kiểm tra chưa tính | Kiểm tra 160 giờ có đủ cho O2 không; cập nhật chi phí, lịch và trách nhiệm | Đội thực hiện, kiểm tra và vận hành |

CHG-F cũng có thể giảm rủi ro nhập lại thủ công nếu thiết kế và sử dụng đúng. Nhưng chưa có số liệu lỗi nhập lại nền hoặc kết quả sau để lượng hóa. Ghi là lợi ích/rủi ro cần kiểm chứng, không tự cộng một khoản tiền tránh tổn thất vào bảng.

Một phép kiểm tra đạt giảm phần chưa biết trong phạm vi, không làm rủi ro tương lai bằng không. Một danh mục đúng ngày thử vẫn cần người duy trì sau khi cơ cấu đổi. Bảng rủi ro phải theo được biện pháp còn lại và người chịu trách nhiệm, không chỉ ghi “đã kiểm tra” rồi đóng mọi rủi ro.

Nếu dùng mức khả năng và tác động định tính, cần thống nhất thang và bằng chứng. Điểm tổng rủi ro không phải xác suất hoặc tiền tổn thất. Không lấy một mức “thấp” do nhóm ước đoán làm lý do bỏ kiểm tra số tiền/chứng từ bắt buộc.

Nếu đã quan sát hệ thống tạo cấp trước khi trả lại, đó là vấn đề không đáp ứng hiện tại, không chỉ là rủi ro có thể xảy ra. Cần ghi phát hiện và xử lý theo bằng chứng. Rủi ro và lỗi hiện hữu không nên bị trộn để làm nhẹ một vi phạm đã biết.

## 12. Tổng hợp bốn mặt thành đề nghị quyết định

Một bản ghi tác động có thể tóm tắt:

| Mặt | Điều đã được mô hình hóa | Phần cần xác nhận trước quyết định |
|---|---|---|
| Chi phí | 160 giờ/48 triệu quy đổi; 6 triệu chi tiền một lần; 2 triệu/tháng hoạt động | Phạm vi tệp, nguồn lực, khoản ngoài phạm vi, công sức O2 và nghĩa vụ giá |
| Thời gian | Web nền mốc 20, ghép thay đổi mốc 28 theo lịch giả lập | Nguồn lực song song, đầu vào, kết quả kiểm tra và điều kiện mốc chuyển dịch vụ |
| Rủi ro | Kiểm soát đầu vào, nhận lại, danh mục, quyền, lịch sử, lịch và lợi ích | Biện pháp, người nhận, bằng chứng và phần còn lại được xem theo thẩm quyền |
| Lợi ích | Khoản tệp 5/tháng; O1 mất một kỳ lợi ích web 18; kết quả tăng thêm O1/O2 khác nhau | Khả năng thực sự giảm dịch vụ, số tháng, mức áp dụng và không đếm trùng |

Một **kiến nghị minh họa**, chưa phải quyết định đã được phê duyệt:

> Đề nghị ưu tiên làm rõ và xem xét O2, giữ mốc phạm vi web rồi triển khai tệp trong một đợt sau, nếu đội xác nhận không làm chậm web và ước lượng đã gồm đầy đủ phát hành tách đợt. O2 cho chênh lệch dự báo 57 triệu tiền mặt và 9 triệu theo mô hình có tính công sức nội bộ; O1 tương ứng 45 và -3 triệu. Trước cam kết, cần xác nhận phạm vi tệp, điều kiện giảm chi, nguồn lực, khóa gửi lại, quyền, sự kiện và bộ nghiệm thu. Các kiểm soát duyệt phải đạt trước sử dụng; nếu bằng chứng hoặc giả định thay đổi, cập nhật mô hình và trình lại đúng thẩm quyền.

Không nói “O2 chắc chắn tốt nhất” từ bảng đơn giản. Nó đang dựa giả định không trễ web và không phát sinh thêm chi chưa tính khi làm sau. O0 có thể vẫn phù hợp để chờ dữ liệu hoặc giải quyết điều chưa biết trước khi nhận phần mới.

Quyết định phải nêu phương án, phạm vi, ngân sách/nguồn lực được phép, điều kiện, người phụ trách và mốc xem lại. Phân tích tác động không tự tạo quyền triển khai, thay chính sách, chi thêm hoặc thông báo cam kết cho người khác.

## 13. Kế hoạch kiểm chứng ảnh hưởng trước và sau khi thực hiện

Mỗi đầu vào quan trọng cần có cách xác nhận. Không đợi triển khai hết mới phát hiện khoản chi cũ không ngừng được, hoặc nguồn không có sự kiện cần đo.

| Điều cần biết | Cách kiểm chứng đề xuất | Hiện vật và giới hạn cần ghi |
|---|---|---|
| Phạm vi tệp có được người dùng hiểu và chấp nhận không? | Đi qua mẫu cùng tình huống đúng, sai và gửi lại | Mẫu có phiên bản, vai trò, phản hồi và câu hỏi còn mở; chưa chứng minh vận hành thật |
| 160 giờ có đủ công việc cần làm không? | Đội xem cấu phần, phụ thuộc, kiểm tra và công việc nền | Ước lượng có nguồn, giả định, năng lực và khoảng chưa chắc chắn |
| Mốc 28 và khả năng không trễ web của O2 có căn cứ không? | Lập lịch theo người, đầu vào, điểm ghép và quyết định | Lịch có phiên bản; chưa bảo đảm không làm lại hoặc không có trở ngại mới |
| Một kỳ lợi ích có thật sự bị lỡ không? | Xác nhận mốc chuyển và cách thanh toán dịch vụ | Điều kiện của khoản chi, người xác nhận và các ngày cần có trong dự án thật |
| Khoản 5/tháng có ngừng được không? | Đối chiếu phần công việc thay thế và điều kiện giảm phí | Kế hoạch/điều kiện giảm chi; sau dùng cần đối chiếu khoản chi thực |
| Kiểm soát dùng chung có đúng ở kênh mới không? | Chạy ca theo đường nhập tệp cùng các ca liên quan của web | Bản sản phẩm, đầu vào, kết quả, quyền và dấu vết, không chỉ kết quả thành phần |
| Báo cáo có giữ nghĩa khi thêm nguồn không? | Đối chiếu dữ liệu và công thức trên bộ đủ trạng thái | Mã phiếu, giao đầu, bắt đầu, lịch sử, mốc chốt và phần thiếu |

Bộ thử quy tắc đề xuất cho kênh mới:

| Ca | Số tiền, đồng | Chứng từ | Kết quả cần giữ |
|---|---:|---|---|
| T01 | 0 | Thiếu | Dừng ở số tiền, không chọn cấp |
| T02 | -100.000 | Đủ | Từ chối số tiền không hợp lệ, không chọn cấp |
| T03 | 12.000.000,5 | Đủ | Từ chối số không nguyên, không làm tròn, không chọn cấp |
| T04 | 12.000.000 | Thiếu | Trả lại để bổ sung trước chọn/tạo cấp |
| T05 | 20.000.000 | Thiếu | Trả lại để bổ sung trước chọn/tạo cấp |
| T06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| T07 | 20.000.000 | Đủ | Chọn giám đốc |
| T08 | 20.000.001 | Đủ | Chọn giám đốc |

Phải giữ đầu vào thực trong phép thử. Nếu người chuẩn bị đã đổi T03 thành số nguyên trước khi nạp, ca đó chưa kiểm tra hành vi từ chối thập phân. Với T04–T05, cần dấu vết chưa tạo cấp; ảnh cuối trống không đủ nếu hệ thống có thể tạo rồi xóa.

Bộ tám ca chưa kiểm tra đầy đủ nhận lại, quyền, khối lượng, liên kết chứng từ và cơ chế phản hồi. Các phần thuộc phạm vi đã chọn cần ca riêng. Không đặt một dấu xanh “kênh tệp đạt” chỉ từ việc bộ quy tắc dùng chung chạy đúng riêng lẻ.

Sau sửa hoặc thêm kênh, kiểm tra lại phần cũ theo tác động. Lưu kết quả bản trước và bản mới, không xóa lịch sử để tổng luôn xanh. Một thay đổi đã viết mã xong còn có thể chờ tích hợp, kiểm chứng, hướng dẫn hoặc quyết định dùng thật.

## 14. Đo tác động vận hành mà không làm sai định nghĩa

### 14.1. Chờ, sai cấp và đầu vào

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Sửa cấp không đặt lại mốc giao đầu. Nếu đo từng chặng, đặt tên và công thức khác. Không dùng thời điểm hoàn tất thay bắt đầu. Phiếu chưa bắt đầu cần số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán hai trường hợp bằng 0.

Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng khi xét toàn trình. Thời gian chờ của hồ sơ không tự là công sức nhân sự.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Phiếu chưa hợp lệ hoặc thiếu chứng từ vẫn bị giao là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số này. Mẫu số 0 thì tỷ lệ chưa xác định, không báo 0%.

### 14.2. Nhật ký CHECK độc lập với mô hình chi phí

Bảng này chỉ để luyện phép đối chiếu, **không phải kết quả CHG-F, BASE-W hoặc một pilot thật**. Mọi mốc cùng ngày, dùng phút lịch, chốt quan sát 10:00. Dấu “—” có ý nghĩa theo trạng thái.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái |
|---|---:|---|---|---|---|---|
| K01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| K02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc lúc 09:15 rồi bắt đầu |
| K03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| K04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| K05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |

Kỳ vọng:

- K01–K04 là bốn phiếu đủ điều kiện đã giao. K02 sai cấp lần đầu, nên **1/4 = 25%**.
- K01 chờ 10 phút; K02 chờ 25 phút từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- K03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút** tại 10:00.
- K04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc, không coi chưa bắt đầu và không gán 0.
- K05 là một lỗi giao thiếu chứng từ báo riêng, không thuộc mẫu số sai cấp hoặc nhóm chờ đủ điều kiện.

Nếu báo cáo lấy giao gần nhất 09:15 cho K02, chờ của nó thành 15 phút và trung bình hai phiếu thành 12,5 phút. Số thấp hơn do thay nghĩa, không phải quy trình nhanh hơn. Nếu lấy cấp hiện tại là giám đốc, lỗi đầu tiên cũng có thể bị che.

Mẫu này không chứng minh khoản giảm chi 5 triệu hoặc chênh lệch tiền mặt của bất kỳ lựa chọn nào. Cần dữ liệu dịch vụ và thanh toán để xác nhận tiền chi giảm. Nó cũng không chứng minh giảm chờ trước/sau hoặc năng lực năm. Không nhân 17,5 với đơn giá giờ để đưa thêm lợi ích vào bảng.

Đối soát bằng SQL có thể hỗ trợ khi có lược đồ, khóa và dữ liệu nguồn thực tế. Bài không cung cấp hệ thống thật để tuyên bố đã chạy truy vấn. Cần hiểu nguồn sinh sự kiện trước khi tin một phép tính từ các trường cùng tên.

## 15. Khi nào cần cập nhật lại đánh giá ảnh hưởng?

Một bản tác động có phiên bản cần được xem lại khi đầu vào quan trọng đổi, không chỉ khi tổng tiền vượt một con số.

| Tín hiệu | Vì sao ảnh hưởng | Hành động cần xem xét |
|---|---|---|
| Mẫu hoặc chính sách tiếp nhận tệp đổi | Có thể đổi dữ liệu, ngoại lệ, số giờ và rủi ro | Cập nhật phạm vi, thiết kế, ước lượng và bộ kiểm tra |
| Nguồn lực song song chưa có | Mốc 28 hoặc khả năng bảo vệ lịch web của O2 không còn đúng | Xếp lại theo người và phụ thuộc; sửa số tháng hưởng lợi nếu liên quan |
| Mốc chuyển dịch vụ thay | Tám ngày chậm có thể không còn là một kỳ, hoặc thành nhiều kỳ | Xác nhận lịch/điều kiện thực và tính lại, không giữ hệ số cũ |
| Khoản giảm chi chưa được chủ ngân sách xác nhận | b = 5 có thể chỉ là kỳ vọng năng suất, chưa là tiền mặt | Tách loại lợi ích, thu bằng chứng và xem O0 hoặc thử giới hạn |
| Công sức tăng hoặc phát hành sau tốn thêm | O2 có biên nguồn lực chỉ 9 trong mô hình gốc | Cập nhật chi, nguồn lực, lịch và lựa chọn; không gọi biên là dự phòng đã được duyệt |
| Có ca số tiền/chứng từ/ngưỡng không đạt | Điều kiện nghiệp vụ chưa được chứng minh | Giữ Gap, sửa và chạy lại trước chấp nhận phần liên quan |
| Chi thực hoặc nghĩa vụ khác giả định | Mô hình tăng thêm có thể bỏ sót khoản không tránh được | Đối chiếu chi đã phát sinh, cam kết và phần còn quyết định được |

Các ngưỡng 5,13 hoặc 4,57 ở mục 10 là điểm bằng 0 của một mô hình, không phải quyền tự chi hoặc thay phạm vi. Giới hạn ngân sách, quyền nhận rủi ro và quyết định phát hành phải được xác nhận riêng.

Nếu sau T0 đã chi một phần công sức hoặc tiền, giữ nó trong báo cáo toàn thay đổi. Khi so tiếp tục với dừng, xem cả hệ quả tương lai, nghĩa vụ chưa hủy được và chi dừng nếu có. Không tiếp tục chỉ vì đã chi, cũng không xóa chi lịch sử để kết quả trông tốt hơn. Bài chưa cung cấp những khoản mới đó nên không tự cộng số vào bảng chính.

BA điều phối việc cập nhật và giải thích tác động. Chủ quy trình, chủ dữ liệu, người quản lý nguồn lực và chủ ngân sách xác nhận phần thuộc trách nhiệm; người được giao thẩm quyền quyết định bước tiếp. Vai trò cụ thể phải được tổ chức chỉ định, không tự bịa tên người hoặc một biên bản phê duyệt đã tồn tại.

## 16. Bài tập thực hành

Hãy làm phần đề trước khi xem tự đối chiếu ở mục 17. Dùng các giả định đã nêu, không tra cứu báo giá hoặc sản phẩm thật. Các kịch bản được xét độc lập trừ khi đề yêu cầu kết hợp.

### Bài tập 1 — Xác định nền và phạm vi tăng thêm

Viết bản tóm tắt BASE-W, CHG-F, T0 và kỳ 24 tháng. Nêu ít nhất sáu phần bị ảnh hưởng ngoài việc đọc tệp, cùng loại bằng chứng cần có.

Vì sao phân tích này chưa cho phép kết luận toàn dự án web hoàn vốn? Nếu một khoản chi nền thay đổi do chậm lịch, có được tiếp tục loại nó khỏi phần tăng thêm không?

### Bài tập 2 — Chi tiền và công sức

Tính tổng giờ từ sáu cấu phần ở mục 6, quy đổi với 300.000 đồng/giờ. Tính khoản chi tiền tăng thêm nếu tệp hoạt động 23 tháng.

Viết hai dòng báo cáo phân biệt 52 và 100 triệu. Một người cộng 160 giờ thành 20 ngày rồi kết luận dự án lùi đúng 20 ngày; hãy nêu vì sao chưa đủ căn cứ.

### Bài tập 3 — Tác động lịch

Tính lại bắt đầu/hoàn thành của kế hoạch ghép ở mục 7. Xác định đầu vào nào làm E′ phải chờ và chuỗi chi phối mốc 28.

Nếu B′ và D′ dùng cùng một chuyên gia thì có thể giữ nguyên kết luận song song không? Tám ngày làm việc chậm có tự bằng một tháng lợi ích mất không? Nêu giả định bổ sung của bài và bằng chứng cần xác nhận.

### Bài tập 4 — So O1 và O2

Tính chênh lệch tiền mặt và góc nhìn có tính nguồn lực cho O1/O2. Đối chiếu bằng lợi ích tổng của web/tệp và chi tăng thêm.

Tại sao không cộng 45 với -3 của O1 hoặc cộng 57 với 9 của O2? Tại sao hai tháng tệp hoạt động thêm ở O1 chưa làm O1 tốt hơn O2?

### Bài tập 5 — Kiểm tra giả định

Xét độc lập:

1. O1 không mất kỳ lợi ích nào, các phần khác như mô hình.
2. O1 chậm hai kỳ tháng thay vì một.
3. Công sức tăng từ 160 lên 200 giờ, đơn giá giữ nguyên; mọi yếu tố khác của O1/O2 giữ nguyên.

Tính kết quả theo góc nhìn nguồn lực. Nêu giới hạn của giả định rằng công sức tăng nhưng lịch/chi tiền không đổi. Có được gọi trung bình các kịch bản là kết quả kỳ vọng chắc chắn không?

### Bài tập 6 — Rủi ro hay vấn đề hiện tại?

Một báo cáo nói “tệp có thể làm tròn số”; chưa có phép thử. Một phép thử sau đó thực sự nhận 12.000.000,5, đổi thành số nguyên và chọn cấp. Hãy phân biệt cách ghi trước/sau, căn cứ, tác động, bằng chứng và điều kiện trước dùng.

Viết thêm một bản rủi ro về khoản giảm chi cũ không ngừng được. Nêu người cần xác nhận, tín hiệu và hành động; không tự gán xác suất hoặc tiền tổn thất chưa có dữ kiện.

### Bài tập 7 — Đọc CHECK và kiểm tra lợi ích

Tính lại sai cấp, trung bình chờ đúng nhóm, số/tuổi chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Nêu yêu cầu dữ liệu cần có.

Có được dùng mẫu này xác nhận b = 5 triệu/tháng, khẳng định CHG-F giảm chờ hoặc cộng thêm giá trị giờ nhân sự không? Nêu những loại dữ liệu khác còn cần.

### Bài tập 8 — Viết bản đánh giá trình quyết định

Viết đoạn không quá 150 từ đề xuất bước tiếp cho CHG-F. Có chi phí tiền/công sức, tác động lịch/lợi ích, một rủi ro quan trọng, phương án ứng viên và điều kiện trước cam kết. Không ghi như đã được phê duyệt hoặc đã thực hiện thành công.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

BASE-W là phạm vi web sẽ tiếp tục nếu chưa nhận CHG-F; T0 là lúc xem tác động; kỳ lợi ích cố định 24 tháng từ mốc nền. Các phần gồm quy tắc, quy trình, dữ liệu, danh mục/quyền, lịch sử/sự kiện, tích hợp, kiểm tra, hướng dẫn/hỗ trợ, nguồn lực và điều kiện giảm chi. Mỗi phần cần nguồn, phạm vi và bằng chứng tương ứng, không chỉ một ước lượng xây tệp.

Chưa có tổng chi nền hoặc toàn bộ lợi ích để kết luận toàn dự án hoàn vốn. Chỉ đang so phần tăng thêm. Nếu một khoản vốn được coi chung đổi tổng, kỳ hoặc nghĩa vụ vì thay đổi, cần đưa phần chênh vào và kiểm tra lại, không tiếp tục loại chỉ vì trước đây gọi chi chung.

### Bài tập 2

Giờ = 16 + 24 + 48 + 24 + 32 + 16 = **160**. Quy đổi **48 triệu**. Chi tiền cho 23 tháng = 6 + 2 × 23 = **52 triệu**. Theo mô hình rộng có nguồn lực: 52 + 48 = **100 triệu** chi tăng thêm được định giá, trong đó chỉ 52 là tiền trả thêm theo giả định.

Có thể báo “52 triệu chi tiền tăng thêm; 48 triệu công sức nội bộ quy đổi, chưa giả định quỹ lương đổi”. Không gọi cả 100 là tiền phải trả thêm. 160 giờ là tổng công sức, còn lịch cần phụ thuộc, phân bổ người và thời gian chờ; không tự lấy chia tám thành độ trễ của ngày kết thúc.

### Bài tập 3

A′ 0–5; B′ 5–12; C′ 5–8; D′ 8–15; E′ 15–18; F′ 18–23; G′ 23–26; H′ 26–28. E′ chờ D′ tới 15 dù B′ xong 12. Chuỗi A′–C′–D′–E′–F′–G′–H′ dài 28; so nền 20 là chậm tám ngày làm việc mô hình.

Nếu chung chuyên gia, phải xếp lại khả năng đồng thời và tính mốc mới; không giữ song song chỉ từ sơ đồ. Tám ngày không tự bằng một tháng. Bài thêm điều kiện chỉ chuyển/giảm phí ở đầu kỳ, mốc 28 lỡ kỳ mà mốc 20 kịp. Cần lịch chuyển, điều kiện dịch vụ và xác nhận chủ khoản chi trong dự án thật. Nếu điều kiện khác, tính lại số tháng và phần tiền.

### Bài tập 4

O1 tiền mặt = 115 − 18 − 46 − 6 = **45**; tính nguồn lực = 45 − 48 = **-3**. O2 tiền mặt = 105 − 42 − 6 = **57**; tính nguồn lực = 57 − 48 = **9**.

Nền có lợi ích web 432. O1 có 414 + 115 = 529, tăng gộp 97; trừ chi tiền 52 cho 45, rồi nguồn lực 48 cho -3. O2 có 432 + 105 = 537, tăng gộp 105; trừ chi tiền 48 cho 57, rồi nguồn lực 48 cho 9.

Hai hàng tổng là các góc nhìn lồng nhau, không là hai lợi ích độc lập. O1 thêm hai tháng tệp cho lợi ích 10 nhưng thêm phí 4, lợi tăng ròng 6; đồng thời mất 18 lợi ích web, nên kém O2 12 theo bộ giả định. Cần xác nhận O2 không làm trễ web và không phát sinh thêm chi khi tách đợt.

### Bài tập 5

1. Không chậm: 24 × 3 − 54 = **18 triệu**.
2. Chậm hai kỳ: 22 × 3 − 54 − 36 = **-24 triệu**.
3. 200 giờ quy đổi 60 triệu, tăng 12; O1 thành **-15**, O2 thành **-3** theo góc nhìn nguồn lực. Tiền mặt giữ 45/57 chỉ trong giả định không tăng khoản trả hoặc đổi lịch.

Thực tế công sức thêm có thể lấy người khỏi việc khác, cần thuê thêm hoặc làm lùi mốc; khi đó cập nhật nhiều biến, không nhận phép đổi một biến là kịch bản đầy đủ. Không có xác suất hay phạm vi tình huống đủ để lấy trung bình làm giá trị kỳ vọng chắc chắn. Các hàng chỉ kiểm tra tác động của giả định.

### Bài tập 6

Trước phép thử, ghi rủi ro cần kiểm chứng về chuyển kiểu/làm tròn và hậu quả đầu vào sai đi vào phân cấp. Khi đã quan sát hành vi đó, có vấn đề không đáp ứng hiện tại: số tiền phải nguyên dương, không làm tròn để hợp lệ. Giữ đầu vào nguyên, bản/môi trường, kết quả và dấu vết; sửa và chạy lại các ca liên quan trước chấp nhận kênh. Không giữ nhãn “có thể xảy ra” để làm nhẹ lỗi đã biết.

Rủi ro lợi ích cần nêu: nếu chưa giảm được hợp đồng/phạm vi dịch vụ cũ, kênh tệp có hoạt động nhưng b = 5 chưa thành tiền chi tránh được. Chủ ngân sách/chủ khoản chi xác nhận điều kiện và lịch; theo dõi quyết định, phạm vi thay thế và chi thực. Khi chưa rõ, làm rõ hoặc tính kịch bản khác, chưa gán xác suất/thiệt hại không có nguồn. Thông tin giả định học tập không phải xác nhận chủ ngân sách thật.

### Bài tập 7

K01–K04 là bốn phiếu đủ điều kiện đã giao. K02 sai cấp lần đầu nên **1/4 = 25%**. K01 chờ 10 phút, K02 25 phút từ 09:05; trung bình hai phiếu có đủ mốc **17,5 phút**. K03 chưa bắt đầu, tuổi **50 phút**. K04 đã bắt đầu nhưng thiếu mốc. K05 là một lỗi giao thiếu chứng từ báo riêng, không thuộc mẫu số hoặc nhóm chờ đủ điều kiện.

Cần mã phiếu, điều kiện đầu vào, cấp/giao đầu, lịch sử sửa, bắt đầu thực tế, trạng thái và mốc chốt. Không đổi cấp đầu sau sửa, không gán thiếu bằng 0, không dùng hoàn tất thay bắt đầu.

CHECK là mẫu kỳ vọng độc lập, không có bằng chứng b = 5, tác động trước/sau hay giờ thao tác. Tiền chi giảm cần dữ liệu dịch vụ/thanh toán; tác động vận hành cần thiết kế đo và điều kiện so; năng lực cần phút làm việc thực và cách bố trí dùng giờ. Không cộng một lợi ích mới từ thời gian chờ mẫu vào mô hình đã lập.

### Bài tập 8

Một đoạn phù hợp:

> Đề nghị làm rõ O2 để giữ mốc web rồi triển khai tệp sau, nếu đội xác nhận không ảnh hưởng web và 160 giờ đã gồm việc tách đợt. Ước lượng thêm 48 triệu công sức nội bộ, 6 triệu chi tiền một lần và 2 triệu/tháng hoạt động. O1 lỡ một kỳ lợi ích cho 45 triệu tiền mặt, -3 triệu theo mô hình nguồn lực; O2 tương ứng 57 và 9 triệu. Cần xác nhận khoản giảm chi, mẫu tệp, quyền, gửi lại và sự kiện. Kiểm soát số tiền, chứng từ trước cấp và ngưỡng phải vượt thử nghiệm trước dùng. Chưa có quyết định hoặc kết quả thực hiện thật từ mô hình này.

## 18. Hồ sơ tác động cần bàn giao

Một gói gọn có thể gồm:

| Thành phần | Nội dung cần giữ |
|---|---|
| Nền và đề nghị | Mã/phiên bản, mục tiêu, phạm vi, mốc đánh giá và lựa chọn so sánh |
| Truy vết ảnh hưởng | Quy trình, quy tắc, yêu cầu, thiết kế, dữ liệu, kiểm tra và vận hành liên quan |
| Chi phí | Công việc/giờ, đơn giá, tiền chi, khoản đã gồm, khoản chung và phần chưa biết |
| Lịch | Phụ thuộc, thời lượng, nguồn lực, mốc chuyển đổi, lợi ích đến muộn và giới hạn |
| Lợi ích | Loại, nguồn, điều kiện ngừng chi, kỳ, mức áp dụng, phần trì hoãn và chống đếm trùng |
| Rủi ro/vấn đề | Sự kiện, hậu quả, bằng chứng, biện pháp, chủ sở hữu và phần còn lại |
| Kiểm chứng | Ca, dữ liệu, phiên bản, kết quả, Gap và điều kiện trước chấp nhận |
| Quyết định/cập nhật | Kiến nghị, thẩm quyền, phạm vi được phép, giả định cần xác nhận và tín hiệu xem lại |

Giữ số liệu gốc, công thức, nguồn và giả định theo phiên bản để người khác kiểm tra lại. Một bản tóm tắt nên đưa ra kết quả và phần có thể đổi quyết định; bảng chi tiết ở sau giải thích con số đi từ đâu tới đâu.

Đánh giá ảnh hưởng không chỉ bảo vệ kế hoạch cũ hoặc hợp thức hóa một đề nghị mới. Nó giúp BA làm rõ sự đánh đổi giữa nguồn lực, thời gian, rủi ro và giá trị, đồng thời giữ đúng kiểm soát nghiệp vụ. Khi các giả định được kiểm chứng và cập nhật theo bằng chứng, tổ chức có thể quyết định tiếp tục, làm sau, điều chỉnh hoặc chưa nhận thay đổi trên một cơ sở kiểm tra được.
