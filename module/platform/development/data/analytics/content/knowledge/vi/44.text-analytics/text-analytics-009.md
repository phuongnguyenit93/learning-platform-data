# Kiểm tra mẫu thủ công để đánh giá chất lượng kết quả tự động

Một mô hình phân tích văn bản tự động đánh dấu một số phản hồi khách hàng là **“cần nhân viên hỗ trợ xử lý”**. Đội sản phẩm mở 60 phản hồi bị gắn nhãn dương và 80 phản hồi bị gắn nhãn âm, rồi so với đánh giá của người đọc. Nếu chỉ cộng số đúng trên 140 phản hồi để tuyên bố “mô hình đạt 85,71% recall” thì kết luận ấy có thể **sai đáng kể**: hai nhóm được **lấy mẫu với tỷ lệ khác nhau**. Tương tự, nếu nhân viên chỉ xác nhận những phản hồi đã được mô hình chuyển vào hàng chờ, ta khó biết bao nhiêu yêu cầu quan trọng đã bị bỏ sót.

**Kiểm tra mẫu thủ công (human audit)** không chỉ là “mở vài câu đọc thử”. Đó là một **quy trình đo lường**: chốt đơn vị văn bản và nhiệm vụ, thiết kế hướng dẫn gán nhãn, tạo mẫu có khả năng đại diện, đánh giá độc lập/ẩn dự đoán khi phù hợp, giải quyết bất đồng, dùng trọng số đúng thiết kế, báo cáo sai số và độ bất định, phân tích nhóm lỗi, rồi quyết định sửa dữ liệu, mô hình hay quy trình. Bài thuộc chương **Phân tích văn bản** của module **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm tra giả thuyết và đưa ra khuyến nghị có căn cứ.

Ví dụ xuyên suốt **được tạo riêng cho bài học, không phải dữ liệu thực**: dịch vụ S có **1.200 phản hồi tiếng Việt** của tháng 11/2026 sau loại trùng, mỗi `feedback_id` là một đơn vị đánh giá. Model v1 dự đoán **240 phản hồi cần xử lý** và **960 phản hồi không cần xử lý** với ngưỡng score **0,65**. Đội kiểm tra rút ngẫu nhiên theo hai tầng dự đoán: **60/240** phản hồi predicted-positive và **80/960** predicted-negative, tổng **140**. Sau đánh giá thủ công và phân xử, trong 60 predicted-positive có **48 thực sự cần xử lý, 12 không cần**; trong 80 predicted-negative có **8 thực sự cần xử lý bị bỏ sót, 72 không cần**. Từ đó, trọng số mở rộng theo tầng là **4** và **12**: ước lượng cho tổng thể **TP 192, FP 48, FN 96, TN 864**, precision **80%**, recall **66,67%**, accuracy **88%**. Đây là **ước lượng dựa trên thiết kế lấy mẫu**, không phải số đếm chính xác của 1.200 phản hồi chưa được duyệt hết.

> **Nguyên tắc trọng tâm:** muốn biết mô hình văn bản tốt đến đâu, phải có **mẫu và nhãn phù hợp với câu hỏi**. Nhãn thủ công chỉ là tham chiếu đáng tin khi có **rubric, người rà soát, bằng chứng, quản trị bất đồng và chất lượng mẫu**. Mẫu cố ý chọn câu khó giúp tìm lỗi nhưng không tự cho accuracy của tổng thể; mẫu xác suất giúp ước lượng tỷ lệ sai nhưng không thay thế phân tích rủi ro hiếm gặp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kiểm tra chất lượng đầu ra tự động** với tự động hóa quyết định và chứng minh tác động nhân quả.
2. Xác định **đơn vị phân tích, nhãn đích, nhóm người dùng, phạm vi văn bản, thời điểm chốt dữ liệu**.
3. Soạn **rubric gán nhãn** cho phản hồi cần hỗ trợ, với trường hợp ngoại lệ và chính sách không chắc chắn.
4. Phân biệt **prediction, confidence score, human judgment, adjudicated reference và ground truth**.
5. Thiết kế **lấy mẫu ngẫu nhiên đơn giản, phân tầng, chọn chủ đích các ca khó và kiểm tra liên tục** theo mục tiêu.
6. Giải thích **selection/verification bias** khi chỉ rà soát các phản hồi đã bị mô hình báo dương.
7. Xây **bảng mẫu 60 predicted-positive và 80 predicted-negative** có đủ confusion matrix.
8. Tính **trọng số mở rộng 4 và 12** từ xác suất chọn mẫu.
9. Tính và giải thích **precision 80%, recall 66,67%, accuracy 88%** ở mức ước lượng tổng thể.
10. Phát hiện sai lầm khi dùng **recall trên mẫu chưa trọng số 85,71%** để quảng bá hệ thống.
11. Ước lượng **tỷ lệ nhãn dương 24% trong tổng thể** và so với tỷ lệ 40% trong mẫu.
12. Đánh giá **độ đồng thuận giữa hai người gán nhãn** và vai trò của trọng tài phân xử.
13. Phân loại các lỗi do **phủ định, đa ý định, ngữ cảnh, tiếng địa phương, text ngắn, label policy và dữ liệu thiếu**.
14. Tính đến **không chắc chắn của ước lượng**, khoảng tin cậy và tác động của cỡ mẫu.
15. Phân biệt chất lượng **nhãn cảm xúc, chủ đề, thực thể, phân cụm, tóm tắt và câu trả lời sinh ngôn ngữ**.
16. Viết Python/pandas tái lập mẫu phân tầng, trọng số, confusion matrix và kiểm tra QA.
17. Viết SQL tổng hợp tầng, lưu phiếu đánh giá, chọn **revision nhãn FINAL** đúng `as_of`.
18. Phát hiện sai số do **duplicate, leakage, non-response, reviewer bias và segment shift**.
19. Thiết kế **quy trình cải tiến có version, ngưỡng chấp nhận, kiểm thử hồi quy và theo dõi sau triển khai**.
20. Soạn báo cáo ra quyết định ngắn gọn, nêu đúng **độ chắc chắn, đơn vị, sai sót quan trọng và hành động**.

## 2. Tại sao bắt buộc phải đọc thủ công một phần kết quả?

Mô hình có thể trả về bảng rất đầy đủ: hàng triệu phản hồi, nhãn, điểm số, biểu đồ sentiment hoặc topic. **Đủ dữ liệu đầu ra không đồng nghĩa kết quả đúng.** Những sai lầm thường thấy:

- **Câu phủ định:** “Không hề bị trừ tiền hai lần” có từ “trừ tiền” nhưng không phải khiếu nại bị trừ trùng.
- **Đa ý định:** “Dịch vụ tốt, nhưng hóa đơn tháng này sai” vừa có khen ngợi vừa có vấn đề cần xử lý.
- **Ngữ cảnh hội thoại:** “Vẫn chưa được giải quyết” phụ thuộc tin nhắn trước đó.
- **Ngôn ngữ biến thể:** không dấu, viết tắt, tiếng địa phương, code-switching Việt–Anh.
- **Lỗi mô hình có hệ thống:** nhầm thông tin chung với yêu cầu phải mở ticket.
- **Trôi định nghĩa:** chính sách hỗ trợ thay đổi nhưng dữ liệu gán nhãn cũ chưa đổi.
- **Lỗi dữ liệu:** OCR sai, cắt câu, duplicate, đồng bộ thiếu cuộc hội thoại.
- **Rủi ro bảo mật:** văn bản có số điện thoại, thông tin tài khoản, dữ liệu trẻ em hoặc nhân sự.

Kiểm tra thủ công giúp **ước lượng sai số**, **phát hiện loại lỗi** và **phân biệt vấn đề cần sửa ở tầng nào**: dữ liệu đầu vào, rubric, threshold, mô hình hay workflow xử lý.

## 3. Ba câu hỏi khác nhau cần ba phép kiểm tra khác nhau

| Câu hỏi của doanh nghiệp | Mẫu và thước đo phù hợp | Điều không được suy diễn |
| --- | --- | --- |
| **“Trong phản hồi chuyển cho nhân viên, bao nhiêu phản hồi thực sự cần xử lý?”** | Mẫu ngẫu nhiên trong predicted-positive; **precision/PPV**. | Không suy recall nếu chưa xem nhóm dự đoán âm. |
| **“Trong tất cả phản hồi cần xử lý, mô hình bỏ sót bao nhiêu?”** | Mẫu ở **cả hai tầng dự đoán**, có trọng số; **recall/FNR**. | Không gán mọi phản hồi chưa mở là đúng. |
| **“Mô hình thường sai ở kiểu câu nào?”** | Mẫu chủ đích ca khó, phân tích lỗi theo taxonomy, review câu gốc. | Không dùng tỷ lệ đúng của challenge set như tỷ lệ đúng tổng thể. |

Một yêu cầu khác, như **“tự động trả lời có an toàn không?”**, còn cần rubric riêng về **độ trung thực với tài liệu nguồn, thông tin riêng tư, hành động sai**; accuracy của phân loại binary không đủ để kết luận.

## 4. Hợp đồng dữ liệu của bài tập xuyên suốt

| Thuộc tính | Quy ước trong fixture |
| --- | --- |
| **Đơn vị đánh giá** | Một `feedback_id` duy nhất của dịch vụ S, văn bản tiếng Việt. |
| **Tổng thể mục tiêu** | **1.200 feedback hợp lệ** phát sinh trong `[01/11/2026, 01/12/2026)` giờ Việt Nam. |
| **Múi giờ** | `Asia/Ho_Chi_Minh`; dùng timestamp đã quy đổi trước khi lấy ngày. |
| **Population freeze** | Giả định đến **01/12/2026 08:00+07**, dữ liệu đã qua dedup và đạt độ đầy đủ yêu cầu. |
| **Model issue** | `model_v1`, phát hành dự đoán cho 1.200 records tại snapshot cố định. |
| **Score/threshold** | Score trong [0,1], `predicted_actionable = score >= 0.65`; **không mặc định score là xác suất đã calibration**. |
| **Nhãn đích** | Có cần **người hỗ trợ xử lý vấn đề** theo rubric mục 5 hay không; một feedback tối đa một nhãn nhị phân. |
| **Lấy mẫu** | Random **không hoàn lại** trong hai predicted strata. |
| **Mẫu được duyệt** | **60/240** predicted positive và **80/960** predicted negative; toàn bộ **140 nhãn FINAL**. |
| **Human review** | Hai người xem độc lập, có thể ẩn dự đoán; bất đồng được adjudicate. |
| **Thời gian đánh giá** | Giả định mẫu được rà soát **02–09/12/2026**, đóng báo cáo **10/12/2026 12:00+07**. |
| **Phạm vi kết luận** | Chất lượng **đầu ra nhị phân model_v1** trên tổng thể snapshot này, không tự đại diện mọi tháng/kênh. |

Trong fixture, mọi feedback đều đủ điều kiện sampling, xác suất chọn trong mỗi tầng là như nhau, và **không có bản ghi bị loại do reviewer từ chối/thiếu nhãn**. Dữ liệu thật cần báo tỷ lệ thiếu, duplicates, khả năng chặn review vì quyền riêng tư và các sai số ngoài sampling.

## 5. Rubric: “cần xử lý” là hành động nào?

Một rubric tốt phải cho hai người đọc cùng tài liệu **gần nhau về quyết định**. Định nghĩa cho bài:

**`ACTIONABLE=1`** khi phản hồi thể hiện một vấn đề **chưa được xử lý hoặc chưa thể xác nhận đã giải quyết**, mà đội hỗ trợ cần kiểm tra, hoàn tiền, sửa dịch vụ, điều tra truy cập, khắc phục lỗi hoặc làm rõ một giao dịch cụ thể. Không yêu cầu câu phải có từ “lỗi” hay “khiếu nại”.

**`ACTIONABLE=0`** khi nội dung chỉ khen/chê chung, hỏi thông tin công khai không cần mở vụ việc, spam không liên quan, hoặc nhắc một vấn đề **đã được xác nhận giải quyết** mà không có yêu cầu tiếp theo.

**`UNCERTAIN / NEED_CONTEXT`** khi không đủ thông tin để áp hai định nghĩa, chẳng hạn “vẫn vậy” mà thiếu cuộc hội thoại, hoặc nội dung bị cắt mất mệnh đề. **Không ép `UNCERTAIN=0`**. Reviewer yêu cầu thêm ngữ cảnh hoặc escalate; nếu chưa giải quyết thì giữ nhãn NULL và báo coverage.

Rubric phải kèm ít nhất:

1. Định nghĩa **phạm vi công việc** đội hỗ trợ, loại vấn đề có SLA riêng.
2. Quy tắc **nếu văn bản có nhiều ý**: nhãn dương nếu *ít nhất một* vấn đề cần xử lý còn tồn tại.
3. Quy tắc **phủ định, giả định, trích dẫn, nhắc lại vấn đề đã giải quyết**.
4. Quy tắc xem **thread context** khi câu không đủ ý.
5. Ví dụ **ranh giới** giữa phàn nàn chung và sự cố cụ thể.
6. Trường hợp **khẩn cấp về an toàn hoặc riêng tư** được chuyển luồng riêng theo policy, không phải mô hình tùy ý định nghĩa.
7. Phiên bản rubric, ngày hiệu lực, reviewer/trọng tài, kênh phản hồi và quyền truy cập dữ liệu.

## 6. Ví dụ văn bản và lý do gán nhãn

Các dòng sau **độc lập với các số đếm 1.200/140 trong fixture**, chỉ nhằm kiểm tra rubric; không cộng vào thống kê mẫu.

| ID minh họa | Câu gốc đã được giả lập | Nhãn tham chiếu | Lý do |
| --- | --- | --- | --- |
| E01 | “Ứng dụng trừ tiền **hai lần** cho một đơn, nhờ kiểm tra giúp.” | **1** | Cần điều tra và có thể hoàn tiền. |
| E02 | “Giá hơi cao nhưng giao diện dễ dùng.” | **0** | Ý kiến/đánh giá chung, chưa có vụ việc cụ thể. |
| E03 | “**Không** bị trừ tiền hai lần đâu, tôi chỉ muốn báo là đã ổn.” | **0** | Phủ định sự cố, không mở vụ mới. |
| E04 | “Tôi **chưa đăng nhập lại được** kể từ tối qua.” | **1** | Vấn đề truy cập chưa giải quyết. |
| E05 | “Hôm qua lỗi, nay nhân viên đã sửa xong, cảm ơn.” | **0** | Đã giải quyết, không yêu cầu mới theo rubric. |
| E06 | “Dịch vụ tốt, **nhưng** biên lai của tôi ghi sai số tiền.” | **1** | Đa ý định, vẫn có vấn đề hóa đơn cần xử lý. |
| E07 | “Quy trình đăng ký được công khai ở đâu?” | **0** | Hỏi thông tin chung; theo policy bài không mở vụ việc cá nhân. |
| E08 | “**Vẫn y như cũ.**” | **UNCERTAIN** | Cần xem thread; không tự biến thành âm. |
| E09 | “App cứ báo **OTP invalid** dù mã vừa gửi.” | **1** | Việt–Anh, vấn đề đăng nhập. |
| E10 | “Mấy người khác nói bị tính phí hai lần; **tôi chưa gặp**.” | **0** | Trích dẫn/tường thuật người khác, không là vấn đề cá nhân cần xử lý theo rubric. |

Không dùng các câu ví dụ để kết luận mô hình “hiểu phủ định” hay “không hiểu tiếng lóng” khi chưa chạy và gán nhãn trên một tập đánh giá hợp lệ. Chúng giúp reviewer chuẩn hóa cách đọc và tạo **bộ ca thử thách (challenge set)**.

## 7. Nhãn của người đọc cũng có sai số

Không phải lúc nào người đánh giá cũng đồng ý. Nguồn bất đồng phổ biến:

- **Rubric chưa rõ:** “giá cao quá” là ý kiến hay khiếu nại cần ticket?
- **Thiếu context:** câu ngắn không cho biết vấn đề đã được giải quyết chưa.
- **Lựa chọn mức hành động:** hỗ trợ có cần xử lý hay chỉ cần gửi thông tin?
- **Phản hồi chứa nhiều yêu cầu:** reviewer ưu tiên ý chính, bỏ qua ý nhỏ.
- **Hiểu ngữ pháp/phủ định:** “không phải lỗi tôi gặp” khác “không sửa được lỗi”.
- **Text bị cắt/ẩn thông tin:** cần căn cứ nhưng không được tự suy nội dung đã bị xóa.

Vì vậy, **manual label không tự là ground truth tuyệt đối**. Bài dùng thuật ngữ **adjudicated reference label** cho nhãn được chốt qua quy trình; vẫn cần theo dõi độ chắc chắn và sửa phiên bản nếu phát hiện rubric hoặc bằng chứng sai.

## 8. Quy trình review hai người và phân xử

~~~text
Population freeze 1.200 feedback IDs
                    │
           Prediction model_v1
          240 positive / 960 negative
                    │
              Stratified SRS
            60 positive / 80 negative
                    │
            Ẩn prediction nếu khả thi
               ┌──────┴──────┐
           Reviewer A     Reviewer B
               └──────┬──────┘
           So sánh và yêu cầu context
               ├── đồng ý → reference
               └── bất đồng → adjudicator
                                │
                    Final reference label
                                │
              Design-weighted evaluation
                                │
              Error review / model decision
~~~

Nên có **vòng thử rubric** trên một tập riêng để hiệu chỉnh khái niệm, sau đó khóa rubric trước khi đọc mẫu đánh giá chính. Có thể cho hai reviewer xem **text gốc và context được phép**, nhưng **ẩn model label/score** để hạn chế confirmation bias. Người phân xử phải ghi lại *lý do* chứ không chỉ chọn A hoặc B.

Trong fixture:

- **140 feedback** đều được hai người review.
- **16 feedback** có bất đồng ban đầu.
- Một adjudicator xử lý 16 trường hợp, mọi mẫu cuối cùng đều có reference label 0/1.
- Tổng reference-positive sau phân xử là **56** trong mẫu (**48 predicted-positive + 8 predicted-negative**).

Các con số 16 bất đồng và 56 reference-positive **có thể cùng đúng**: một bảng đồng thuận giữa A/B không bắt buộc trùng mọi nhãn đã được người thứ ba phán quyết.

## 9. Bảng kiểm tra độ đồng thuận giữa hai người

Một bảng **minh họa nhất quán với 140 mẫu**, trước khi phân xử:

| | Reviewer B: 1 | Reviewer B: 0 | Tổng A |
| --- | ---: | ---: | ---: |
| **Reviewer A: 1** | **49** | **7** | **56** |
| **Reviewer A: 0** | **9** | **75** | **84** |
| **Tổng B** | **58** | **82** | **140** |

Số đồng thuận \(49+75=\boxed{124}\); bất đồng \(7+9=\boxed{16}\).

\[
\mathrm{ObservedAgreement}=\frac{124}{140}
\approx\boxed{88{,}57\%}.
\]

Tỷ lệ gán dương của A: \(56/140=40\%\); của B: \(58/140\approx41{,}43\%\). Mức đồng thuận ngẫu nhiên theo phân bố nhãn:

\[
p_e=\frac{56}{140}\frac{58}{140}
 +\frac{84}{140}\frac{82}{140}
\approx\boxed{0{,}5171}.
\]

**Cohen's kappa**:

\[
\kappa=\frac{p_o-p_e}{1-p_e}
\approx\boxed{0{,}7633}.
\]

Kappa là **một chỉ báo đồng thuận, không phải accuracy của mô hình** và không chứng minh reviewer hiểu đúng nhu cầu khách. Với nhãn rất hiếm hoặc prevalence rất lệch, kappa có thể phản ứng khó trực giác; nên trình bày cả **bảng bất đồng, tỷ lệ dương mỗi người và lý do**. Những lỗi ảnh hưởng an toàn có thể yêu cầu xét riêng theo severity.

## 10. Từ đồng thuận đến nhãn tham chiếu cuối

Quy trình đề xuất:

1. **Chốt hướng dẫn trước** khi đọc 140 mẫu, lưu `rubric_version`.
2. Hai người ghi nhãn **độc lập**, có thể chọn `UNCERTAIN` và nêu đoạn text bằng chứng.
3. Tự động so sánh kết quả; **không** đổi nhãn A/B cũ để tạo ảo giác đồng thuận.
4. 16 trường hợp bất đồng được **adjudicate** theo policy và context hợp lệ.
5. Người phân xử chọn 0/1 hoặc **không đủ thông tin**, ghi lý do.
6. Chỉ khi cả 140 có `FINAL` mới tính đúng bảng fixture; nếu còn nhãn unknown, phải báo **review coverage** và cách xử lý missing.
7. Khóa phiên bản bộ nhãn để các lần chạy model khác được so **trên cùng reference**.

Tỷ lệ bất đồng \(16/140=\boxed{11{,}43\%}\) gợi ý cần xem mẫu câu nào gây khó, nhưng **không tự chứng minh 11,43% văn bản mơ hồ**: bất đồng có thể do reviewer làm sai quy tắc hoặc điều kiện review.

## 11. Tại sao mẫu ngẫu nhiên toàn bộ không luôn đủ hiệu quả?

Nếu chỉ muốn **overall accuracy**, mẫu ngẫu nhiên đơn giản toàn population có thể là cách mở đầu tốt. Nhưng khi cần đo **false negatives**, một mẫu ngẫu nhiên nhỏ có thể hầu như không gặp các phản hồi thực cần xử lý bị mô hình dự đoán âm.

Các chiến lược:

| Cách lấy mẫu | Dùng để | Hạn chế |
| --- | --- | --- |
| **SRS toàn tổng thể** | Ước lượng tỷ lệ chung, dễ diễn giải. | Ít ca hiếm, tốn sample để xem FN. |
| **Phân tầng theo dự đoán** | Có đủ mẫu dương/âm để ước lượng TP, FP, FN, TN. | Cần **trọng số** khi suy ra tổng thể. |
| **Phân tầng theo score/channel/language** | Quan sát lỗi gần threshold, nhóm hiếm. | Nhiều tầng nhỏ, sai số cao, thiết kế weighting phức tạp. |
| **Chọn chủ đích ca khó** | Tìm failure mode như phủ định, code-switch, PII. | **Không** ước lượng prevalence/accuracy tổng thể. |
| **Active learning / uncertainty sampling** | Thu nhãn nhiều ca mô hình chưa chắc, cải thiện training. | Nhãn phục vụ train **không tự** là mẫu đánh giá độc lập. |
| **Audit liên tục theo thời gian** | Theo dõi drift và triển khai sau release. | Cần data maturity, tránh reviewer thấy cùng incident nhiều lần. |

Một chương trình tốt thường có **hai luồng tách riêng**: **probability audit** cho thống kê sản phẩm và **targeted challenge review** cho khám phá rủi ro. Không nhập hai tập vào cùng confusion matrix mà quên xác suất chọn mẫu.

## 12. Khóa toàn bộ quần thể trước khi rút mẫu

Bảng population giả định:

| Thuộc tính | Số lượng |
| --- | ---: |
| **Feedback ID hợp lệ** | **1.200** |
| Model predicted **ACTIONABLE=1** | **240** |
| Model predicted **ACTIONABLE=0** | **960** |
| Tỷ lệ dự đoán dương | \(240/1200=\boxed{20\%}\) |
| Mỗi record có một `model_issue_id` | **Có** |
| Nhãn human trước audit | **Chưa biết** |

Khi chọn mẫu, phải lưu rõ `population_version`, `model_version`, timestamp và `sampling_seed`. Một số lỗi phá toàn bộ thiết kế:

- Có **cùng feedback ID hai lần** do dữ liệu từ chat + CRM.
- Câu đã được **normalize lại** sau khi chấm score mà không lưu bản gốc.
- Mô hình được chạy lại sau audit, thay đổi dự đoán nhưng vẫn dùng số tầng cũ.
- Phản hồi bị loại sau khi biết nhãn manual, tạo **post-hoc exclusions**.
- Có user gửi hàng chục feedback tương tự, các quan sát không độc lập theo người.
- Không có bản ghi “không được chọn”, nên không biết tỷ lệ chọn từng tầng.

Nếu mục tiêu là **khách hàng** thay vì **feedback**, đơn vị lấy mẫu phải đổi theo user/conversation và dùng cluster sampling; **không** giả vờ 1.200 phản hồi là 1.200 khách độc lập.

## 13. Thiết kế mẫu phân tầng theo model prediction

Chọn hai tầng \(h\): `predicted_positive` và `predicted_negative`. Trong mỗi tầng, **SRS không hoàn lại** và hoàn tất tất cả review.

| Tầng \(h\) | Quy mô \(N_h\) | Đã duyệt \(n_h\) | Tỷ lệ lấy \(n_h/N_h\) | Trọng số \(w_h=N_h/n_h\) |
| --- | ---: | ---: | ---: | ---: |
| **Predicted=1** | **240** | **60** | **25%** | **4** |
| **Predicted=0** | **960** | **80** | **8,33%** | **12** |
| **Tổng** | **1.200** | **140** | **11,67%** trung bình | **Không dùng một trọng số chung** |

Xác suất chọn mẫu trong tầng:

\[
\pi_{h}=\frac{n_h}{N_h}.
\]

Trọng số thiết kế (inverse inclusion probability):

\[
w_h=\frac1{\pi_h}=\frac{N_h}{n_h}.
\]

Trong fixture:

\[
w_{\mathrm{pred1}}=240/60=\boxed{4},\qquad
w_{\mathrm{pred0}}=960/80=\boxed{12}.
\]

Do predicted-negative chiếm 80% population nhưng chỉ chiếm \(80/140\approx57,14\%\) mẫu, **phản hồi âm bị lấy mẫu tương đối ít hơn**, nên mỗi phản hồi âm được review đại diện cho nhiều đơn vị hơn trong phép tính tổng thể.

## 14. Kết quả manual review trong mẫu 140 phản hồi

Sau khi hai reviewer và adjudicator đã chốt:

| Tầng lấy mẫu | Human ACTIONABLE=1 | Human ACTIONABLE=0 | Tổng reviewed |
| --- | ---: | ---: | ---: |
| **Model predicted=1** | **48** — TP mẫu | **12** — FP mẫu | **60** |
| **Model predicted=0** | **8** — FN mẫu | **72** — TN mẫu | **80** |
| **Tổng** | **56** | **84** | **140** |

Chỉ với mẫu này:

- Precision trong nhóm predicted positive \(=48/60=\boxed{80\%}\).
- **Recall thô trên mẫu** \(=48/(48+8)=\boxed{85{,}71\%}\).
- **Accuracy thô trên mẫu** \(=(48+72)/140=\boxed{85{,}71\%}\).
- Tỷ lệ human-positive thô \(=(48+8)/140=\boxed{40\%}\).

Nhưng **recall/accuracy/prevalence thô không đại diện cho tổng thể**, vì hai tầng có xác suất chọn khác nhau. Precision chỉ dựa trên **nhóm predicted positive** (một tầng được lấy SRS) có thể ước lượng trực tiếp bằng 48/60; các metric liên quan cả hai tầng phải mở rộng trọng số.

## 15. Mở rộng kết quả từ mẫu về tổng thể

Với thiết kế hai tầng, ước lượng Horvitz–Thompson cho tổng số phần tử thuộc loại \(k\) là:

\[
\widehat T_k=\sum_{i\in \mathrm{sample}} w_{h(i)}\mathbf1(\mathrm{type}_i=k).
\]

Áp dụng theo cell:

| Cell | Mẫu | Trọng số tầng | **Ước lượng population** |
| --- | ---: | ---: | ---: |
| **TP** (predicted=1, human=1) | **48** | **4** | **192** |
| **FP** (predicted=1, human=0) | **12** | **4** | **48** |
| **FN** (predicted=0, human=1) | **8** | **12** | **96** |
| **TN** (predicted=0, human=0) | **72** | **12** | **864** |
| **Tổng** | **140** | — | **1.200** |

Các phép đối soát:

\[
\widehat{TP}+\widehat{FP}=192+48=\boxed{240}\quad
\text{(bằng số model dự đoán dương)}.
\]

\[
\widehat{FN}+\widehat{TN}=96+864=\boxed{960}\quad
\text{(bằng số model dự đoán âm)}.
\]

\[
192+48+96+864=\boxed{1200}.
\]

Đây là **ước lượng design-based**, không có nghĩa đã đọc thủ công cả 1.200 feedback. Thực tế các cell có phương sai sampling và ratio metrics có độ bất định; phải thể hiện điều đó trong báo cáo.

## 16. Precision, recall, accuracy và specificity đã trọng số

\[
\widehat{\mathrm{Precision}}=
\frac{\widehat{TP}}{\widehat{TP}+\widehat{FP}}
=\frac{192}{240}
=\boxed{80\%}.
\]

\[
\widehat{\mathrm{Recall}}=
\frac{\widehat{TP}}{\widehat{TP}+\widehat{FN}}
=\frac{192}{192+96}
=\boxed{66{,}67\%}.
\]

\[
\widehat{\mathrm{Accuracy}}=
\frac{\widehat{TP}+\widehat{TN}}{1200}
=\frac{1056}{1200}
=\boxed{88\%}.
\]

\[
\widehat{\mathrm{Specificity}}=
\frac{\widehat{TN}}{\widehat{TN}+\widehat{FP}}
=\frac{864}{864+48}
=\boxed{94{,}74\%}.
\]

Các chỉ số bổ sung:

- **FNR** \(=\widehat{FN}/(\widehat{TP}+\widehat{FN})=96/288=\boxed{33{,}33\%}\).
- **FPR** \(=\widehat{FP}/(\widehat{FP}+\widehat{TN})=48/912\approx\boxed{5{,}26\%}\).
- **NPV** \(=\widehat{TN}/(\widehat{TN}+\widehat{FN})=864/960=\boxed{90\%}\).
- **Model positive rate chính xác từ population metadata** \(=240/1200=\boxed{20\%}\).

**Quan trọng:** precision 80% nghĩa là khoảng 80% phản hồi được **mô hình gắn dương** được đánh giá đúng theo rubric; **không** nghĩa 80% mọi phản hồi đúng. Accuracy 88% có thể trông tốt vì phần lớn là âm, nhưng **ước lượng vẫn bỏ sót 1/3 phản hồi thực sự cần xử lý** trong tổng thể.

## 17. Tại sao recall thô bị thổi cao?

Trong mẫu, các phản hồi dương thật:

- 48 từ nhóm predicted-positive.
- 8 từ nhóm predicted-negative.

Vì thế recall thô:

\[
48/(48+8)=\boxed{85{,}71\%}.
\]

Trong population, **mỗi predicted-negative reviewed đại diện cho 12 phản hồi**, còn predicted-positive chỉ đại diện cho 4:

\[
\frac{48(4)}{48(4)+8(12)}
=\frac{192}{288}
=\boxed{66{,}67\%}.
\]

Chênh **19,04 điểm phần trăm** giữa recall mẫu thô và recall ước lượng tổng thể:

\[
85{,}71\%-66{,}67\%\approx\boxed{19{,}04\ \text{điểm \%}}.
\]

**Không có phép hiệu chỉnh “nhân cả recall với trọng số trung bình”.** Trước tiên phải mở rộng **từng cell theo xác suất chọn tầng**, rồi mới tính các tỉ số. Việc lấy mẫu nhiều predicted-positive làm nhóm TP xuất hiện quá thường trong mẫu, nên recall thô cao sai lệch.

## 18. Tỷ lệ cần xử lý: mẫu thô khác ước lượng population

Trong mẫu, tỷ lệ nhãn dương:

\[
\frac{48+8}{140}=\frac{56}{140}
=\boxed{40\%}.
\]

Trong population (ước lượng):

\[
\widehat P(Y=1)=
\frac{192+96}{1200}
=\frac{288}{1200}
=\boxed{24\%}.
\]

Model dự đoán dương **20%** (biết chính xác từ log), nhưng tỷ lệ phản hồi **thực sự cần xử lý 24% là một ước lượng từ audit**. Tức theo fixture, có thể còn nhu cầu xử lý bị bỏ sót; không thể nói “model chỉ cần chuyển 20% vì thực tế cũng chỉ có 20%”.

Số phản hồi cần xử lý chưa được model đưa vào hàng chờ là **ước lượng 96** từ 8 FN mẫu×12. Có bất định đáng kể vì chỉ quan sát **8 FN** trong tầng 80. Không lập kế hoạch nhân sự như thể đúng chính xác 96 ca ngoài đời.

## 19. Vì sao accuracy không phải thước đo duy nhất?

Nếu mô hình **luôn dự đoán âm** trên một population mà tỷ lệ dương thực sự 24%, accuracy sẽ xấp xỉ **76%**, nhưng **recall bằng 0%**. Đây chỉ là phép so khái niệm dựa trên prevalence ước lượng của fixture, không phải một mô hình thứ hai đã chạy.

Với bài toán “lọc phản hồi cần xử lý”, nên cân nhắc:

- **Recall/FN:** bao nhiêu sự cố thật không được chuyển xử lý?
- **Precision/FP:** nhân viên phải đọc bao nhiêu phản hồi không cần mở vụ?
- **Severity-weighted FN:** bỏ sót trường hợp thanh toán hoặc an toàn có đắt hơn bỏ sót phản hồi thông thường?
- **Calibration và threshold:** điểm 0,65 có được chọn ngoài mẫu và phản ánh mức rủi ro nào?
- **Time-to-route:** phát hiện sớm có giúp khách nhận hỗ trợ đúng SLA không?
- **Subgroup quality:** kênh, vùng, ngôn ngữ và text length có mức sai khác không?

**Đánh giá mô hình và đánh giá chính sách xử lý là hai bước.** Tăng recall bằng hạ threshold có thể tăng số ticket; quyết định đúng đòi hỏi biết capacity, hậu quả FN/FP và điều kiện can thiệp. Chỉ số offline không tự là lợi ích nhân quả từ triển khai model.

## 20. Kiểm tra độ bất định và cỡ mẫu

Mẫu chỉ có **60 predicted-positive** và **80 predicted-negative**, nên không thể kết luận precision/recall chính xác đến hai chữ số thập phân trong population. Phương pháp:

1. **Báo cả số đếm gốc và ước lượng trọng số**, không chỉ các phần trăm.
2. Tính khoảng bất định phù hợp **thiết kế stratified SRS** (nhớ sampling fraction và finite population correction khi thích hợp).
3. Với metric dạng **ratio of estimated totals** như recall, dùng **stratified bootstrap/design-based variance** thay vì Wilson trực tiếp trên 140 quan sát.
4. Tăng mẫu predicted-negative nếu ưu tiên đo FN với sai số nhỏ hơn; cân nhắc đổi allocation ở đợt đánh giá tiếp theo.
5. Kiểm tra reviewer disagreement và label uncertainty, không để sai số gán nhãn biến mất sau adjudication.
6. Nếu cùng khách gửi nhiều phản hồi, cần điều chỉnh theo **cluster dependence** hoặc thay sampling unit.

Riêng precision \(48/60=80\%\) trong tầng predicted-positive, một **Wilson interval xấp xỉ 95% kiểu nhị thức**, bỏ qua finite population correction và cluster, cho khoảng **68,22%–88,17%**. Đây chỉ là **tham chiếu minh họa phương sai** chứ không phải khoảng suy luận chính thức của thiết kế hữu hạn khi sampling fraction 25%. **Không dùng Wilson 48/56 cho recall** vì 48 và 8 đến từ hai tầng có xác suất chọn khác nhau.

### 20.1. Xác suất chọn nhỏ không làm nhãn thành chính xác hơn

Đối với predicted-negative, \(\pi=80/960=1/12\): tám trường hợp FN mẫu được mở rộng thành 96 FN ước lượng. **Trọng số không tạo ra 96 quan sát độc lập**; cỡ mẫu thực có thông tin vẫn là tám FN được xác minh trong 80 phản hồi âm. Vì vậy kết quả có thể thay đổi đáng kể nếu audit thêm các mẫu mới.

## 21. Mẫu không được duyệt đủ: sai số non-response

Fixture giả định **140/140** được duyệt và chốt nhãn. Trong dữ liệu thật có thể:

- Văn bản bị khóa vì quyền truy cập/PII.
- Reviewer không hiểu ngôn ngữ, gửi lại review.
- Text thiếu thread, không tìm được context.
- Khách yêu cầu xóa dữ liệu theo chính sách.
- Người review quá bận, chọn ca dễ trước.

Nếu 20/80 predicted-negative vẫn `PENDING`, **không** được coi chúng là TN hoặc loại im lặng rồi dùng \(w=12\) y như cũ. Cần báo sampling response rate theo tầng, lý do missing, khả năng `missing not at random` và tác động tới kết quả. Khi giả định thiếu ngẫu nhiên trong tầng hợp lý, có thể điều chỉnh trọng số theo tỷ lệ hoàn thành, nhưng phải **ghi giả định và kiểm tra độ nhạy**. Nếu missing gắn với ca khó/nhạy cảm, không thể sửa thiên lệch chỉ bằng phép chia.

## 22. Đọc thủ công để tìm loại lỗi, không chỉ đếm đúng sai

Nên dùng **taxonomy lỗi** nhiều chiều, cho phép một văn bản có nhiều tags:

| Nhóm lỗi | Dấu hiệu | Gợi ý kiểm chứng/cải tiến |
| --- | --- | --- |
| **Negation** | “Không bị lỗi”, “chẳng phải bị tính thêm” bị dự đoán dương. | Kiểm tra biểu đạt phủ định và cấu trúc cú pháp. |
| **Mixed intent** | Có khen nhưng cũng có vấn đề hóa đơn. | Rubric “ít nhất một vấn đề cần xử lý” và examples. |
| **Resolved/historical** | Nhắc lỗi cũ đã được giải quyết. | Ngữ cảnh thời gian, thread context. |
| **Ellipsis/context missing** | “Vẫn thế” không đủ thông tin. | Không ép nhãn, yêu cầu context. |
| **Vietnamese variants** | Không dấu, tiếng lóng, Việt–Anh. | Phân tích theo kênh, dialect, preprocessing. |
| **ASR/OCR noise** | “Không” nhận thành “có”. | So nguồn gốc, kiểm soát chất lượng chuyển lời. |
| **Label ambiguity** | Khác hiểu về “vấn đề cần xử lý”. | Sửa rubric, calibrate reviewer. |
| **Multi-turn reference** | “Họ nói đã xử lý nhưng tôi vẫn chưa được hoàn”. | Đọc thread đủ quyền, không chỉ câu cuối. |
| **Sensitive content** | Chứa dữ liệu tài chính/cá nhân. | Mask, least privilege, policy review. |
| **Systematic segment miss** | FN tập trung một kênh hoặc nhóm khách. | Audit stratified theo segment và drift. |

Đếm tags không đủ kết luận tần suất tổng thể nếu chỉ trên **challenge set** hoặc **FP/FN được chọn chủ đích**; cần đúng mẫu số và weighting nếu muốn ước lượng tỷ lệ lỗi theo loại.

## 23. Tách probability audit khỏi challenge set

Bên cạnh 140 mẫu xác suất, giả sử nhóm chuyên môn tạo **20 ca thử thách** về phủ định, mỉa mai, ngữ cảnh thiếu, đa ý định và từ viết tắt. Những ca này được **tuyển chọn vì khó** và có thể được viết lại từ ví dụ mô phỏng an toàn.

Quy tắc:

- **Không cộng 20 vào 140**, không đổi `n_positive=60` hay `n_negative=80`.
- **Không gán trọng số 4/12** cho 20 ca vì chúng **không có inclusion probability rõ**.
- Chấm riêng theo mục tiêu **regression/challenge pass rate**, thông báo rằng không đại diện population.
- Nếu dùng challenge set để sửa model/prompt, phải có tập khó **mới, chưa nhìn** để kiểm tra cải tiến.
- Giữ ranh giới giữa **synthetic examples** và feedback khách thật.

Một model có thể **đạt 90% trên mẫu xác suất nhưng thất bại nặng ở tình huống an toàn hiếm**; khi đó cần guardrails/critical-case tests bên cạnh accuracy tổng thể, không dùng một tỷ lệ chung để che rủi ro.

## 24. Mở rộng sang các nhiệm vụ phân tích văn bản khác

Kiểm tra thủ công phải phù hợp **kiểu output**:

| Nhiệm vụ tự động | Đơn vị cần review | Thước đo và câu hỏi |
| --- | --- | --- |
| **Sentiment** | Câu/đoạn, có thể nhiều sắc thái. | Confusion theo tích cực/trung tính/tiêu cực; negation, aspect, sarcastic cases. |
| **Topic classification nhiều nhãn** | Văn bản × danh mục topic. | Precision/recall theo từng topic; micro/macro F1, missed rare labels. |
| **Named entity extraction** | Span × loại thực thể. | Exact-span F1; partial overlap không tự là exact match; bảo mật PII. |
| **Clustering** | Cụm văn bản và representative samples. | Coherence, purity/coverage với rubric; không bắt buộc một nhãn đúng duy nhất. |
| **Text summarization** | Bản tóm tắt cùng nguồn. | Faithfulness, coverage, omissions, unsupported claims, citation accuracy. |
| **LLM answer generation** | Câu hỏi–trả lời–tài liệu tham chiếu. | Groundedness, correctness, harmfulness, disclosure, refusal policy. |
| **Keyword/topic trend** | Topic × ngày/kỳ × sample văn bản. | Manual audit topic membership, drift và version của topic taxonomy. |

**Không** mang precision/recall binary của nhãn `ACTIONABLE` sang đánh giá **độ trung thực bản tóm tắt**. Với đánh giá mở và nhiều tiêu chí, cần rubric theo mức độ, đôi người review và ghi lỗi critical riêng; chỉ dùng một numeric average nếu đã chứng minh nó phản ánh mục tiêu kinh doanh.

## 25. Liên kết lỗi văn bản với quyết định kinh doanh

Một classifier có thể sai ít nhưng bỏ sót đúng các yêu cầu thanh toán khẩn cấp. Vì vậy cần báo thêm:

| Nhóm rủi ro | Ví dụ kiểm tra | Thước đo/hành động |
| --- | --- | --- |
| **Lỗi thanh toán/hoàn tiền** | Bị trừ tiền trùng nhưng predicted=0. | FN theo chủ đề, SLA xử lý, ưu tiên không bỏ sót. |
| **Lỗi truy cập** | Không đăng nhập được, OTP thất bại. | Recall theo loại lỗi, channel, phiên bản ứng dụng. |
| **Khen/chê chung** | Ý kiến “dịch vụ chậm”, không có sự cố cụ thể. | Precision, tránh mở ticket sai. |
| **Nhắc vấn đề đã xử lý** | “Lỗi đã được sửa.” | FP theo thời gian, tránh xử lý trùng. |
| **Văn bản thiếu ngữ cảnh** | “Vẫn chưa được.” | Chuyển reviewer/context, không ép nhãn. |
| **Nội dung nhạy cảm** | Có PII, dữ liệu tài chính riêng tư. | Mask và quyền truy cập, guardrail review. |

Nếu mục tiêu kinh doanh là giảm **thời gian bỏ sót khiếu nại nghiêm trọng**, nên dùng cả **severity-based audit** và human escalation, không chỉ tối đa hóa accuracy trung bình. Tuy nhiên **không tự suy thiệt hại tiền tệ từ 96 FN ước lượng**: cần biết số vụ việc thật, khả năng xử lý sau khi phát hiện, mức tổn thất và dữ liệu đủ trưởng thành.

## 26. Phân tích sai số theo phân khúc và thời gian

Một mô hình text analytics có thể làm tốt trên chat tiếng Việt có dấu nhưng tệ trên lời thoại ASR, bình luận không dấu hoặc thread hỗn hợp. Bảng đánh giá nên có các chiều nếu đủ dữ liệu:

- **Kênh:** in-app chat, email, đánh giá app, call transcript/ASR.
- **Ngôn ngữ:** tiếng Việt có dấu, không dấu, Việt–Anh, ngôn ngữ khác.
- **Độ dài:** một câu, nhiều đoạn, thread nhiều lượt.
- **Vấn đề:** thanh toán, đăng nhập, vận chuyển, thông tin công khai.
- **Tần suất:** ngày/tuần/model release, theo đúng snapshot as-of.
- **Nhóm người dùng:** mới/cũ nếu có cơ sở pháp lý và quyền phân tích.
- **Điểm số:** gần threshold, rất cao, rất thấp; dùng để phát hiện lỗi tin cậy quá mức.

**Không** công bố “recall kênh email = 100%” nếu chỉ có một true-positive đã được review. Ghi **số mẫu, số positive, độ bất định và nhãn không chắc**. Nếu cần accuracy theo phân khúc, hãy thiết kế sampling/oversampling bổ sung có inclusion probability rồi tính trọng số tương ứng.

### 26.1. Tránh nghịch lý khi thay đổi cơ cấu phản hồi

Tỷ trọng email/chat có thể đổi từ tháng 11 sang tháng 12. Precision tổng có thể giảm chỉ vì kênh khó chiếm nhiều hơn dù precision trong từng kênh giữ nguyên; hoặc ngược lại. Báo song song **within-segment performance** và **segment mix**. Khi so model versions, giữ **cùng tập reference hoặc chuẩn hóa theo một phân bố population mục tiêu** được công bố.

## 27. Lập kế hoạch nguồn lực kiểm tra thủ công

Ví dụ **hoàn toàn giả định**, mỗi người review cần **3 phút/feedback** và một adjudicator cần **5 phút/bất đồng**:

\[
140\text{ feedback}\times2\text{ reviewer}\times3\text{ phút}
=\boxed{840\text{ phút}=14\text{ giờ}}.
\]

\[
16\text{ bất đồng}\times5\text{ phút}
=\boxed{80\text{ phút}=1\text{ giờ }20\text{ phút}}.
\]

Tổng **thời gian lao động trực tiếp**:

\[
840+80=\boxed{920\text{ phút}=15\text{ giờ }20\text{ phút}}.
\]

Đây là tổng **reviewer-minutes**, không phải thời gian lịch từ lúc bắt đầu tới lúc xong nếu làm song song. Chưa bao gồm training, chuẩn bị rubric, bảo mật, ghi feedback, QC ngẫu nhiên hoặc nghỉ giữa ca. Nếu còn 20 challenge cases, phải tính **riêng** chi phí review chúng; không tự cho chúng đã nằm trong 140 mẫu.

## 28. Python: tạo population và rút mẫu phân tầng

Các khối Python sau dùng **pandas và NumPy**, chạy **theo thứ tự trong cùng một notebook** khi thư viện đã cài. Đây là **code minh họa, chưa được thực thi ở bước biên soạn bài**. **Nhãn của 140 mẫu được cài bằng tay theo bảng bài tập**, không phải đầu ra reviewer thật. Không gửi văn bản hoặc PII của khách lên dịch vụ ngoài khi chưa được phép.

~~~python
import numpy as np
import pandas as pd

MODEL_VERSION = "model_v1"
SNAPSHOT_ID = "feedback_202611_frozen"
SCORE_THRESHOLD = 0.65
N_POS, N_NEG = 240, 960
N_TOTAL = N_POS + N_NEG

# Synthetic metadata only; no real customer text is loaded.
population = pd.DataFrame({
    "feedback_id": [f"F{i:04d}" for i in range(1, N_TOTAL + 1)],
    "snapshot_id": SNAPSHOT_ID,
    "model_version": MODEL_VERSION,
    "score": np.r_[
        np.repeat(0.80, N_POS), np.repeat(0.20, N_NEG)
    ],
})
population["predicted_actionable"] = (
    population["score"] >= SCORE_THRESHOLD
).astype(int)

assert population["feedback_id"].is_unique
assert len(population) == 1200
assert population["predicted_actionable"].sum() == 240
assert (population["predicted_actionable"] == 0).sum() == 960

# SRS without replacement WITHIN the two frozen prediction strata.
pos = population.loc[
    population["predicted_actionable"] == 1
].sample(n=60, replace=False, random_state=2026)
neg = population.loc[
    population["predicted_actionable"] == 0
].sample(n=80, replace=False, random_state=2027)
audit = pd.concat([pos, neg], axis=0).copy()
assert len(audit) == 140
assert audit["feedback_id"].is_unique
assert audit["predicted_actionable"].value_counts().to_dict() == {
    0: 80, 1: 60
}

stratum_population = (
    population.groupby("predicted_actionable").size()
)
stratum_sample = audit.groupby("predicted_actionable").size()
sample_fraction = stratum_sample / stratum_population
sampling_weight = 1.0 / sample_fraction

audit["inclusion_prob"] = audit["predicted_actionable"].map(
    sample_fraction
)
audit["sampling_weight"] = audit["predicted_actionable"].map(
    sampling_weight
)
assert np.isclose(audit["sampling_weight"].sum(), 1200)
assert set(audit.loc[
    audit["predicted_actionable"] == 1, "sampling_weight"
]) == {4.0}
assert set(audit.loc[
    audit["predicted_actionable"] == 0, "sampling_weight"
]) == {12.0}
~~~

**Lưu ý:** Score 0,80 hoặc 0,20 được gán để minh họa metadata của hai tầng, **không phải phân phối score thực**. Đừng dùng dataset giả này để tối ưu lại threshold 0,65 hay đánh giá calibration; cả score và nhãn population không thể thay thế dữ liệu model thực.

## 29. Python: nhập nhãn đã phân xử và kiểm tra tính hợp lệ

Trong production, `adjudicated_label` đến từ bảng **review versions** đã chốt, JOIN một-một theo `feedback_id` và đúng snapshot/rubric. Dưới đây chỉ tạo nhãn fixture từ bảng tổng hợp có sẵn:

~~~python
# TEACHING-ONLY labels: not simulated reviewers or an independent test.
audit["adjudicated_label"] = pd.Series(
    index=audit.index, dtype="Int64"
)
pos_idx = audit.index[
    audit["predicted_actionable"] == 1
]
neg_idx = audit.index[
    audit["predicted_actionable"] == 0
]

# Positive prediction stratum: 48 actual 1, 12 actual 0.
audit.loc[pos_idx[:48], "adjudicated_label"] = 1
audit.loc[pos_idx[48:], "adjudicated_label"] = 0
# Negative prediction stratum: 8 actual 1, 72 actual 0.
audit.loc[neg_idx[:8], "adjudicated_label"] = 1
audit.loc[neg_idx[8:], "adjudicated_label"] = 0

assert audit["adjudicated_label"].notna().all()
assert audit["adjudicated_label"].isin([0, 1]).all()
assert (
    audit.groupby("predicted_actionable")["adjudicated_label"]
    .agg(["sum", "count"])
    .to_dict("index")
    == {0: {"sum": 8, "count": 80},
        1: {"sum": 48, "count": 60}}
)

# In real datasets, also verify: quality_status == PASS,
# rubric_version frozen, review_status == FINAL,
# adjudicated_at <= evaluation_as_of and no duplicate labels.
audit["adjudicated_label"] = (
    audit["adjudicated_label"].astype(int)
)
~~~

Các IDs được chọn bởi sampling trước khi “cài” labels; danh sách này **không phải bằng chứng mô hình có TP48/FP12/FN8/TN72 trong dữ liệu thật**. Trong một audit thực, reviewer không được biết trước các quotas đáp án, càng không được gán nhãn nhằm đạt một confusion matrix đã mong muốn.

## 30. Python: ước lượng confusion matrix theo trọng số

~~~python
pred = audit["predicted_actionable"].eq(1)
true = audit["adjudicated_label"].eq(1)
weight = audit["sampling_weight"]

sample_cells = {
    "TP": int((pred & true).sum()),
    "FP": int((pred & ~true).sum()),
    "FN": int((~pred & true).sum()),
    "TN": int((~pred & ~true).sum()),
}
weighted_cells = {
    "TP": float(weight.loc[pred & true].sum()),
    "FP": float(weight.loc[pred & ~true].sum()),
    "FN": float(weight.loc[~pred & true].sum()),
    "TN": float(weight.loc[~pred & ~true].sum()),
}
assert sample_cells == {
    "TP": 48, "FP": 12, "FN": 8, "TN": 72
}
assert weighted_cells == {
    "TP": 192.0, "FP": 48.0, "FN": 96.0, "TN": 864.0
}
assert sum(weighted_cells.values()) == 1200

tp, fp, fn, tn = (
    weighted_cells[k] for k in ["TP", "FP", "FN", "TN"]
)
precision = tp / (tp + fp)
recall = tp / (tp + fn)
accuracy = (tp + tn) / (tp + fp + fn + tn)
specificity = tn / (tn + fp)
prevalence_est = (tp + fn) / (tp + fp + fn + tn)
recall_naive = sample_cells["TP"] / (
    sample_cells["TP"] + sample_cells["FN"]
)
accuracy_naive = (
    sample_cells["TP"] + sample_cells["TN"]
) / len(audit)

assert np.isclose(precision, 0.80)
assert np.isclose(recall, 2 / 3)
assert np.isclose(accuracy, 0.88)
assert np.isclose(specificity, 864 / 912)
assert np.isclose(prevalence_est, 0.24)
assert np.isclose(recall_naive, 48 / 56)
assert np.isclose(accuracy_naive, 120 / 140)
print(sample_cells)
print(weighted_cells)
print("population_estimates:", precision, recall, accuracy)
~~~

Nếu `tp+fn=0`, recall **không xác định**, không ghi 0%; nếu `tp+fp=0`, precision **không xác định**. Trong data ít positive, đặt bộ kiểm tra denominator trước khi chia. **Không** lấy `sum(weight)` làm số lượng nhãn đã được người đọc thực sự xác minh — số đó vẫn chỉ **140**.

## 31. Python: kiểm tra đồng thuận và kappa

Ví dụ bảng người review A/B ở mục 9 có **49 đồng dương, 75 đồng âm, 7 A+/B−, 9 A−/B+**:

~~~python
# Rows = A(1,0), columns = B(1,0).
agreement = np.array([[49, 7], [9, 75]], dtype=float)
assert agreement.sum() == 140

p_observed = (agreement[0, 0] + agreement[1, 1]) / 140
a_positive = agreement[0, :].sum() / 140
b_positive = agreement[:, 0].sum() / 140
p_expected = (
    a_positive * b_positive
    + (1 - a_positive) * (1 - b_positive)
)
kappa = (p_observed - p_expected) / (1 - p_expected)

assert np.isclose(p_observed, 124 / 140)
assert np.isclose(a_positive, 56 / 140)
assert np.isclose(b_positive, 58 / 140)
assert np.isclose(kappa, 0.7633136094674555)

double_review_minutes = 140 * 2 * 3
adjudication_minutes = 16 * 5
assert double_review_minutes == 840
assert adjudication_minutes == 80
assert double_review_minutes + adjudication_minutes == 920
print("agreement:", p_observed, "kappa:", kappa)
~~~

Kappa chỉ nói **hai reviewer nhất quán đến đâu trong mẫu này**. Một cách gán nhãn sai theo cùng một hướng vẫn có kappa cao; cần quality review và mẫu câu chuẩn độc lập.

## 32. Python: ước lượng bất định với bootstrap theo tầng

Với **sample tỷ lệ khác nhau**, nếu muốn bootstrap recall/precision thì phải lấy lại mẫu **trong từng tầng**, giữ kích thước n=60 và n=80, rồi mở rộng bằng N_h/n_h. Đây là **bootstrap minh họa**, không phải CI chính thức đã hiệu chỉnh finite population correction, non-response, cluster dependence hay label error.

~~~python
rng = np.random.default_rng(901)
pos_labels = audit.loc[
    audit["predicted_actionable"] == 1,
    "adjudicated_label"
].to_numpy(dtype=int)
neg_labels = audit.loc[
    audit["predicted_actionable"] == 0,
    "adjudicated_label"
].to_numpy(dtype=int)

bootstrap_precision = []
bootstrap_recall = []
for _ in range(2000):
    a = rng.choice(pos_labels, size=60, replace=True)
    b = rng.choice(neg_labels, size=80, replace=True)
    tp_est = 4 * int(a.sum())
    fp_est = 4 * int(len(a) - a.sum())
    fn_est = 12 * int(b.sum())
    if tp_est + fp_est > 0:
        bootstrap_precision.append(tp_est / (tp_est + fp_est))
    if tp_est + fn_est > 0:
        bootstrap_recall.append(tp_est / (tp_est + fn_est))

precision_interval = np.quantile(
    bootstrap_precision, [0.025, 0.975]
)
recall_interval = np.quantile(
    bootstrap_recall, [0.025, 0.975]
)
assert len(bootstrap_precision) == 2000
assert len(bootstrap_recall) > 0
print("Approx bootstrap precision interval:", precision_interval)
print("Approx bootstrap recall interval:", recall_interval)
~~~

Bootstrap dùng **resampling có hoàn lại từ mẫu đã duyệt**, nên là một cách **ước lượng gần đúng** và có thể bảo thủ nếu sampling fraction lớn. Trong production có thiết kế phân tầng lấy không hoàn lại, nên dùng **survey-design variance/replicate weights và finite population correction** phù hợp; hoặc simulation thiết kế đầy đủ có tính tới cả missing labels. **Không** in bootstrap CI rồi nói bảo đảm coverage 95% trong mọi phân bố văn bản.

## 33. Đánh giá các lỗi cấu trúc và chống rò rỉ nhãn

Một tập manual audit có thể bị làm hỏng trước khi tới model metric:

1. **Duplicate:** hai bản cùng một `feedback_id` được chọn vào nhiều strata.
2. **Post-selection changes:** score hoặc prediction được cập nhật rồi vẫn dùng sampling weights của version cũ.
3. **Reviewer thấy prediction:** điều chỉnh nhãn theo mô hình, tạo agreement giả.
4. **Training contamination:** cùng 140 labels được dùng để fine-tune mà vẫn báo quality như test độc lập.
5. **Feedback leakage:** model v2 được chọn vì pass challenge set vốn đã dùng để sửa prompt.
6. **Label maturity:** complaint chưa được giải quyết lúc review được gán sai vì tình trạng hệ thống đã thay sau đó.
7. **Selective exclusion:** bỏ qua câu khó/PII mà không báo tỷ lệ loại và ảnh hưởng.
8. **Coverage mismatch:** population 1.200 có chat/email nhưng audit chỉ lấy chat.
9. **Incorrect denominators:** tính recall bằng cách lấy TP/(tất cả predicted positive) thay vì TP/(TP+FN).
10. **Uncertainty ignored:** dùng “96 FN” như một số thực tế chính xác, không gắn chữ ước lượng.

Để đánh giá **model mới**, có thể **rescore cả 1.200 records cùng snapshot** và ghép với 140 reference labels được chọn theo thiết kế cũ, dùng inclusion probabilities cũ nếu vẫn phù hợp. Tuy nhiên vì **model mới có phân bố score và nhóm prediction khác**, sai số trong từng phân khúc thay đổi; cần báo độ bất định và có thể lấy **mẫu audit mới độc lập** ở các vùng rủi ro phát sinh. Không tự tạo nhãn cho các record chưa từng được người đọc.

## 34. SQL: tạo manifest chọn mẫu theo tầng và giữ dấu vết

Ví dụ PostgreSQL. Bảng `feedback_model_snapshot` giả định đã có **một dòng mỗi `feedback_id`** cùng `snapshot_id`, `model_version`, `predicted_actionable`, `score`, `service_id`, `quality_status`. Trong hệ thống thật cần xác nhận quality PASS và snapshot đã được khóa.

~~~sql
-- Chạy MỘT LẦN trên snapshot đã khóa, lưu ngay 140 IDs đã rút.
-- ORDER BY random() tạo một hoán vị ngẫu nhiên cho mỗi tầng.
WITH eligible AS (
    SELECT
        f.feedback_id, f.predicted_actionable
    FROM feedback_model_snapshot f
    WHERE f.snapshot_id = 'feedback_202611_frozen'
      AND f.model_version = 'model_v1'
      AND f.service_id = 'S'
      AND f.quality_status = 'PASS'
),
stratum_counts AS (
    SELECT predicted_actionable, COUNT(*)::bigint AS population_n
    FROM eligible
    GROUP BY predicted_actionable
),
quotas AS (
    SELECT 1::smallint AS predicted_actionable, 60::bigint AS sample_n
    UNION ALL
    SELECT 0::smallint AS predicted_actionable, 80::bigint AS sample_n
),
ranked AS (
    SELECT
        e.feedback_id, e.predicted_actionable,
        ROW_NUMBER() OVER (
            PARTITION BY e.predicted_actionable
            ORDER BY random()
        ) AS draw_rank
    FROM eligible e
)
SELECT
    r.feedback_id, r.predicted_actionable,
    s.population_n, q.sample_n,
    q.sample_n::numeric / s.population_n AS inclusion_prob,
    s.population_n::numeric / q.sample_n AS sampling_weight
FROM ranked r
JOIN stratum_counts s
    ON s.predicted_actionable = r.predicted_actionable
JOIN quotas q
    ON q.predicted_actionable = r.predicted_actionable
WHERE r.draw_rank <= q.sample_n
ORDER BY r.predicted_actionable DESC, r.feedback_id;
~~~

Trước khi gửi cho reviewers, xác minh:

- `eligible` có đúng **1.200 distinct feedback_id**, số tầng **240/960**.
- Mỗi quota **không vượt** population của tầng, kết quả đúng **60/80**, không trùng IDs.
- Đây là **một random draw**; `ORDER BY random()` **không tái lập cùng ID trên mỗi lần chạy**. Phải **persist manifest/issue ID, ngày rút, snapshot và phương thức RNG** trước khi review, không chạy lại đến khi tìm thấy mẫu “đẹp”.
- Giữ text gốc trong hệ thống phân quyền; chỉ xuất text đã mask cần thiết.
- Nếu muốn seed tái lập, dùng một công cụ sampling có **manifest bất biến và RNG được kiểm soát**, không giả định gọi `random()` nhiều lần sẽ cho cùng mẫu.

## 35. SQL: chọn đúng phiên bản nhãn thủ công theo as-of

Giả sử có `manual_audit_manifest` (**một hàng/feedback trong batch**), `feedback_model_snapshot` và `manual_adjudication_versions`, mỗi record review có `feedback_id`, `revision_no`, `recorded_at`, `status`, `actionable_label`, `rubric_version`.

~~~sql
-- PostgreSQL: chọn revision gần nhất đã biết tại evaluation_as_of,
-- rồi mới xét trạng thái FINAL. Không lọc FINAL trước ranking.
WITH params AS (
    SELECT
        'audit_20261202'::text AS audit_id,
        TIMESTAMPTZ '2026-12-10 12:00:00+07'
            AS evaluation_as_of
),
ranked_feedback AS (
    SELECT
        v.feedback_id, v.revision_no, v.recorded_at,
        v.status, v.actionable_label, v.rubric_version,
        ROW_NUMBER() OVER (
            PARTITION BY v.feedback_id
            ORDER BY v.recorded_at DESC, v.revision_no DESC
        ) AS rn
    FROM manual_adjudication_versions v
    CROSS JOIN params p
    WHERE v.recorded_at <= p.evaluation_as_of
      AND v.audit_id = p.audit_id
),
latest AS (
    SELECT *
    FROM ranked_feedback
    WHERE rn = 1
),
joined AS (
    SELECT
        a.feedback_id, a.predicted_actionable,
        a.sampling_weight, l.status,
        l.actionable_label, l.rubric_version
    FROM manual_audit_manifest a
    CROSS JOIN params p
    LEFT JOIN latest l ON l.feedback_id = a.feedback_id
    WHERE a.audit_id = p.audit_id
)
SELECT
    COUNT(*) AS n_selected,
    COUNT(*) FILTER (WHERE status = 'FINAL'
        AND actionable_label IN (0, 1)) AS n_final,
    COUNT(*) FILTER (WHERE status IS NULL OR status <> 'FINAL'
        OR actionable_label IS NULL) AS n_not_final,
    COUNT(DISTINCT feedback_id) AS n_distinct
FROM joined;
~~~

Trong fixture, kỳ vọng **`n_selected=140`, `n_final=140`, `n_not_final=0`, `n_distinct=140`**. Nếu `n_not_final >0`, **không được** coi các hàng ấy là negative hoặc im lặng bỏ khỏi phân tích và gọi kết quả đại diện; phải báo coverage và điều tra non-response. Ở production, cần kiểm thêm `rubric_version` đồng nhất, evidence permissions, model issue, source quality, và **khóa chính của bảng phiên bản** phải phù hợp khi một feedback xuất hiện trong nhiều đợt audit.

## 36. SQL: ước lượng confusion matrix theo trọng số

Query minh họa sau giả định view `audit_adjudicated_final` đã có **một dòng mỗi `feedback_id`**, với `audit_id`, `predicted_actionable`, `actionable_label`, `sampling_weight`, `quality_status`, `adjudication_status`; được xuất bản **chỉ sau khi kiểm tra đủ nhãn và snapshot**.

~~~sql
-- PostgreSQL: design-weighted confusion, KHÔNG dùng COUNT(*) thô.
WITH verified AS (
    SELECT
        feedback_id,
        predicted_actionable::integer AS pred,
        actionable_label::integer AS truth,
        sampling_weight::numeric AS w
    FROM audit_adjudicated_final
    WHERE audit_id = 'audit_20261202'
      AND quality_status = 'PASS'
      AND adjudication_status = 'FINAL'
      AND actionable_label IN (0, 1)
),
cells AS (
    SELECT
        COUNT(*) AS n_reviewed,
        SUM(w) FILTER (WHERE pred = 1 AND truth = 1) AS tp,
        SUM(w) FILTER (WHERE pred = 1 AND truth = 0) AS fp,
        SUM(w) FILTER (WHERE pred = 0 AND truth = 1) AS fn,
        SUM(w) FILTER (WHERE pred = 0 AND truth = 0) AS tn
    FROM verified
)
SELECT
    n_reviewed, tp, fp, fn, tn,
    tp / NULLIF(tp + fp, 0) AS precision_est,
    tp / NULLIF(tp + fn, 0) AS recall_est,
    (tp + tn) / NULLIF(tp + fp + fn + tn, 0) AS accuracy_est,
    (tp + fn) / NULLIF(tp + fp + fn + tn, 0) AS prevalence_est
FROM cells;
~~~

Fixture cho **140, 192, 48, 96, 864, 0,8, 2/3, 0,88, 0,24**. Phải thực hiện **coverage gate riêng trước query**: nếu chỉ 120/140 FINAL, câu SQL vẫn trả số và ratio nhưng **không bảo đảm tính đại diện theo trọng số gốc**. Không dùng câu query này để tính CI như thể 1.200 dòng đã được audit thật; số 1.200 là **tổng mở rộng theo trọng số**.

## 37. Đánh giá threshold, mô hình mới và so sánh công bằng

Threshold 0,65 được giả định **đã khóa trước audit**. Muốn chọn threshold mới:

1. Dùng **validation set riêng** hoặc cross-validation theo thời gian, không chọn bằng cách tối ưu tất cả 140 labels rồi gọi kết quả trên chính chúng là test độc lập.
2. Giữ dữ liệu **continuous score** từ issue gốc; fixture code gán 0,80/0,20 chỉ minh họa hai predicted strata nên **không đủ** để tìm threshold tối ưu.
3. Với mỗi threshold ứng viên, tính predicted label trên đúng record sample, áp trọng số theo **xác suất chọn mẫu ban đầu** hoặc thiết kế đánh giá lại.
4. Xem **precision–recall curve, workload, severity FN, cost** chứ không chỉ accuracy.
5. Lưu `threshold_version`, thay đổi nguồn dữ liệu và `reference_version` trong báo cáo.
6. Dùng **test/period tương lai chưa nhìn** để đánh giá policy được chọn.

Nếu model v2 thay embedding, prompt, tokenizer hoặc nhãn topic, cần xác minh **đầu ra còn cùng định nghĩa `ACTIONABLE` không**. Không so hai model trên hai bộ rubric khác nhau rồi tuyên bố model mới tốt hơn 5 điểm phần trăm.

## 38. Quản trị bảo mật và đạo đức trong manual review

Nội dung khách hàng có thể chứa thông tin nhạy cảm hoặc riêng tư. Quy trình review cần:

- Giới hạn **least-privilege** theo vai trò reviewer, không gửi full text qua kênh cá nhân.
- **Mask/ẩn danh** số điện thoại, email, địa chỉ, số tài khoản theo mức cần thiết; giữ khả năng truy vết nội bộ được bảo vệ.
- Cho reviewer biết **mục đích xử lý và thời hạn lưu** theo chính sách/luật áp dụng; không giả định mọi text được phép lưu vô thời hạn.
- Không đưa text thật vào prompt công khai hoặc notebook dùng chung nếu chưa được phép.
- Tách dữ liệu có **khẩn cấp/safety/abuse** sang quy trình thích hợp, không để một nhãn binary tự động quyết định xử phạt.
- Lưu **audit trail** người xem/sửa nhãn và nguyên nhân; có luồng xóa/ẩn theo chính sách.
- Báo **sai lệch chất lượng theo ngôn ngữ/kênh** khi có cơ sở và quyền truy cập phù hợp.
- Không dùng văn bản có định danh cá nhân làm **case example** cho khóa học; ví dụ trong bài đều là giả định.

Một model có recall cao nhưng làm lộ dữ liệu riêng tư trong quy trình review **không phải hệ thống có chất lượng**.

## 39. Kết luận đánh giá và đề xuất hành động theo fixture

| Câu hỏi quản lý | Bằng chứng từ bài tập | Cách diễn giải có trách nhiệm |
| --- | --- | --- |
| **Bộ mẫu đủ ước lượng recall chưa?** | Có mẫu ở cả predicted=1 và predicted=0, biết inclusion probabilities. | Có thể ước lượng design-based; **độ bất định vẫn đáng kể**. |
| **Model chính xác không?** | Weighted precision **80%**, recall **66,67%**, accuracy **88%**. | Không tự đạt SLA; cần ngưỡng/chi phí chấp nhận và CI. |
| **Có bỏ sót?** | FN ước lượng **96/1.200**, FNR **33,33%**. | **Ước lượng**, không phải đã xác minh chính xác 96 trường hợp. |
| **Nhãn có đáng tin?** | Hai reviewer đồng thuận **124/140**, 16 bất đồng phân xử. | Cần xem quality of adjudication, không gọi 88,57% là label accuracy. |
| **Tăng mẫu nào?** | FN chỉ **8 quan sát thật** trong 80 mẫu predicted negative. | Cân nhắc thêm mẫu predicted-negative và nhóm rủi ro, có trọng số. |
| **Sửa gì trước?** | Cần phân tích lý do FN/FP cụ thể và threshold/capacity. | Không khẳng định phải retrain nếu chưa biết lỗi do rubric/data/model. |
| **Có triển khai tự động toàn phần?** | Chưa có evidence an toàn/giá trị can thiệp. | Giữ human escalation/guardrails, chạy pilot/canary có giám sát. |

### 39.1. Mẫu memo cho người quản lý

> “Chúng tôi kiểm tra **140 phản hồi tiếng Việt** được lấy ngẫu nhiên theo hai tầng dự đoán từ tổng thể **1.200 phản hồi** của dịch vụ S trong tháng 11/2026. Trong 60 predicted-positive, 48 được xác nhận cần xử lý; trong 80 predicted-negative, có 8 trường hợp bị bỏ sót. Do hai tầng có xác suất chọn khác nhau, phải áp trọng số **4 và 12**: confusion population **ước lượng** TP192/FP48/FN96/TN864, precision **80%**, recall **66,67%**, accuracy **88%**. Nếu tính recall trực tiếp trên 140 mẫu sẽ ra **85,71%**, cao sai lệch so với ước lượng đúng thiết kế. Hai reviewer bất đồng **16/140** trường hợp và đã qua phân xử; nên cần xem thêm nhóm lỗi ngôn ngữ, severity, dữ liệu thiếu và độ bất định. Đề nghị audit thêm predicted-negative/ca rủi ro với sampling manifest rõ, giữ challenge set tách biệt, rồi thử điều chỉnh rubric/model/threshold trên validation mới trước khi rollout; chưa thể khẳng định số tiền tiết kiệm hoặc độ chính xác thực tế của mọi tháng.”

## 40. Checklist nghiệm thu chương trình manual audit

| Nhóm | Điều kiện PASS |
| --- | --- |
| **Target/rubric** | Có nhãn, scope, exception, policy `UNCERTAIN` và rubric version. |
| **Population** | 1 record/ID, không duplicate, ngày/timezone/as-of, text/source đủ quyền. |
| **Prediction snapshot** | `model_issue_id`, model/tokenizer/threshold version và score bất biến. |
| **Sampling** | Sampling frame đủ, strata/quota/seed, inclusion probability và manifest bất biến. |
| **Review process** | Hai reviewer độc lập, tránh thấy score nếu có thể, lưu evidence + context. |
| **Adjudication** | Bất đồng được phân xử, giữ history và nhãn unknown minh bạch. |
| **Data coverage** | Đủ 140/140 FINAL trong fixture; production báo nonresponse/tỷ lệ chốt từng tầng. |
| **Metrics** | Raw sample counts, weighted cells, precision/recall/accuracy/FPR/FNR, mẫu số đúng. |
| **Uncertainty** | Design-based CI/replicates phù hợp và cảnh báo cỡ mẫu hiếm. |
| **Error taxonomy** | FN/FP được đọc định tính, danh mục nguyên nhân có evidence. |
| **Challenge set** | Tách khỏi probability audit; không trộn trong đánh giá tổng thể. |
| **Fairness/Privacy** | Quyền truy cập, PII masking, thiếu ngôn ngữ/segment, hạn lưu. |
| **Evaluation** | Train/validation/test phân tách; không leakage, không re-tune trên cùng mẫu. |
| **Decision** | Owner, guardrails, threshold acceptance, pilot, rollback và review tiếp theo. |

## 41. Những sai lầm thường gặp

1. **Mở vài phản hồi có vẻ lạ** rồi báo accuracy cho cả tổng thể.
2. **Chỉ xem model predicted-positive** rồi tự tuyên bố recall cao.
3. **Lấy 48/(48+8) = 85,71% làm population recall**, bỏ trọng số theo thiết kế.
4. **Dùng trọng số chung 1200/140** thay vì **4/12** cho hai tầng.
5. **Gọi 192/48/96/864 là tổng số chắc chắn**, thay vì ước lượng có sai số.
6. **Cho điểm score 0,65 nghĩa 65% xác suất đúng** dù chưa calibration.
7. **Gán `UNCERTAIN` thành 0**, tăng TN sai và tạo cảm giác model tốt.
8. **Gán `PENDING_REVIEW` thành negative**, che missingness/selection bias.
9. **Không kiểm tra kênh bị thiếu**, total population có email nhưng audit chỉ chat.
10. **Một feedback xuất hiện nhiều lần do retry/CRM import**, nhân mẫu số.
11. **Reviewer thấy label model trước khi đọc**, rồi xác nhận theo dự đoán.
12. **Không ghi rubric version**, các vòng review đánh giá theo tiêu chuẩn khác nhau.
13. **Dùng Cohen's kappa như accuracy của reference**, bỏ các lỗi reviewer cùng mắc.
14. **Sửa nhãn reviewer A/B sau phân xử**, xóa dấu vết bất đồng.
15. **Không tách challenge set khỏi probability sample**, gây lệch prevalence.
16. **Chọn câu khó để train rồi báo trên chính câu khó đã xem** là test độc lập.
17. **Ước lượng FN chỉ dựa trên tám mẫu mà không báo bất định**.
18. **Kết luận model phân biệt cảm xúc tốt** từ accuracy của một nhãn actionable nhị phân.
19. **Chấm trích xuất thực thể bằng document-level accuracy** mà bỏ lỗi span.
20. **Đánh giá tóm tắt chỉ bằng độ trôi chảy**, không kiểm tra hallucination/nguồn.
21. **Dùng test set để chọn threshold**, rồi vẫn gọi kết quả là holdout.
22. **JOIN nhiều review revisions với một prediction**, đếm một phản hồi thành nhiều.
23. **Không kiểm soát as-of** khi manual labels được ghi muộn hoặc cập nhật.
24. **Không phân biệt raw feedback với text đã normalize/ẩn danh**, audit không tái lập.
25. **Coi duplicate/không dấu/OCR lỗi là lỗi mô hình thuần túy**, không kiểm tra nguồn.
26. **Lấy estimated 96 FN × giá bán** và gọi ngay là doanh thu mất do classifier.
27. **Dùng PII thật trong ví dụ đào tạo hoặc kênh review chưa được phép**.
28. **Tự động xử phạt khách hàng** chỉ dựa trên classifier mà không có policy/human appeal.

## 42. Bài tập vận dụng

**Bài 1–17** dùng đúng một fixture: dịch vụ S có **1.200 phản hồi hợp lệ** tháng 11/2026, model v1 dự đoán **240 ACTIONABLE=1, 960 ACTIONABLE=0**, lấy **60** từ 240 và **80** từ 960 theo SRS mỗi tầng. Nhãn đã phân xử: trong predicted=1 có **48 human=1, 12 human=0**; trong predicted=0 có **8 human=1, 72 human=0**. Trọng số theo inclusion probability, không có missing reviews; score threshold **0,65** đã khóa. Bảng A/B trước phân xử: `A+B+49`, `A+B−7`, `A−B+9`, `A−B−75`. Reviewer mất **3 phút/feedback/người**, adjudicator mất **5 phút/bất đồng**. **Bài 18–20** là thiết kế hoặc tình huống độc lập; không cộng số khác vào fixture. Mỗi bài cần trình bày **mẫu số, trọng số, tính bất định và phạm vi suy luận**.

1. Phân biệt prediction, reference label được phân xử và “sự thật” trong bài toán phản hồi cần hỗ trợ.
2. Viết quy tắc gán `ACTIONABLE=1/0/UNCERTAIN` cho trường hợp hóa đơn sai, phàn nàn chung và câu “vẫn thế”.
3. Tính tỷ lệ model dự đoán dương trong toàn population và tỷ lệ lấy mẫu của từng tầng.
4. Tính sampling weights của tầng predicted-positive và predicted-negative; vì sao không dùng 1200/140?
5. Lập bảng 2×2 **trên mẫu 140** với TP/FP/FN/TN.
6. Tính precision, recall, accuracy và tỷ lệ human-positive **thô trên mẫu**, nêu metric nào không đại diện population.
7. Mở rộng TP/FP/FN/TN bằng trọng số và đối soát tổng 1.200.
8. Tính population-estimated precision, recall, accuracy và specificity.
9. Tính population-estimated FNR, FPR, NPV và estimated prevalence.
10. Vì sao recall mẫu 85,71% khác recall trọng số 66,67%? Chênh bao nhiêu điểm phần trăm?
11. Trong 960 predicted-negative của population, ước lượng bao nhiêu human-positive bị model bỏ sót? Vì sao phải gắn chữ “ước lượng”?
12. Tính tỉ lệ human-positive mẫu và population-estimated; phân biệt model positive rate với actual prevalence.
13. Từ bảng 2 reviewer, tính số đồng thuận, số bất đồng, observed agreement và kappa gần đúng.
14. Với hai reviewer và một adjudicator, tính tổng số reviewer-minutes, giờ công theo giả định.
15. Nếu 20/80 predicted-negative vẫn `PENDING`, có được tự gán chúng là âm và dùng weight12 không? Cần báo điều gì?
16. Kể ba kiểu lỗi văn bản làm mô hình bỏ sót hoặc báo sai, và một phép kiểm chứng cho từng kiểu.
17. Nếu đội thêm 20 challenge cases chọn chủ đích về phủ định, có được nhập vào 140 xác suất để tính recall population không? Giải thích.
18. **Tình huống độc lập:** Một hệ thống tóm tắt nội dung phản hồi trôi chảy nhưng đôi khi thêm thông tin không có trong nguồn. Thiết kế rubric manual QA ít nhất bốn tiêu chí và cách ghi lỗi critical.
19. **Tình huống độc lập:** Có nhiều labels revisions cho mỗi feedback. Đề xuất quy trình SQL/as-of/QA để tránh đếm trùng và hindsight leakage.
20. Viết memo 5–7 câu cho trưởng bộ phận: phương pháp lấy mẫu, weighted precision/recall, rủi ro FN, chất lượng reviewer, độ bất định, bảo mật và bước thử cải tiến.

### Tự đối chiếu

1. **Prediction** là kết quả model v1 ở threshold 0,65. **Reference label** là nhãn người đọc chốt theo rubric/version và evidence; có thể sai nếu review thiếu context. “Ground truth” trong fixture chỉ là giả định thiết kế để học; trong production phải báo coverage và độ chắc chắn, không tuyên bố bất khả sai.
2. Hóa đơn sai, chưa được xử lý → `ACTIONABLE=1`; phàn nàn giá cao chung, không có yêu cầu cụ thể → `0`; “vẫn thế” thiếu thread → `UNCERTAIN`, không ép 0 và cần bổ sung context.
3. Model positive rate \(240/1200=\boxed{20\%}\). Tỷ lệ lấy mẫu predicted-positive \(60/240=\boxed{25\%}\); predicted-negative \(80/960=\boxed{8,33\%}\).
4. \(w_+=240/60=\boxed{4}\), \(w_-=960/80=\boxed{12}\). Hai tầng có inclusion probabilities khác nhau, không dùng một trọng số chung \(1200/140\) để suy recall/TP/FP/FN/TN.
5. Mẫu TP **48**, FP **12**, FN **8**, TN **72**; tổng **140**, human-positive **56**, human-negative **84**.
6. Precision \(48/60=\boxed{80\%}\); recall thô \(48/56=\boxed{85,71\%}\); accuracy thô \(120/140=\boxed{85,71\%}\); human-positive share \(56/140=\boxed{40\%}\). Vì stratified oversampling predicted-positive, recall/accuracy/prevalence thô **không đại diện population**; precision dựa đúng SRS ở positive stratum là một ước lượng của PPV.
7. \(\widehat{TP}=48\times4=\boxed{192}\), \(\widehat{FP}=12\times4=\boxed{48}\), \(\widehat{FN}=8\times12=\boxed{96}\), \(\widehat{TN}=72\times12=\boxed{864}\). Tổng **1.200**, dự đoán dương **192+48=240**, dự đoán âm **96+864=960**.
8. Precision \(192/240=\boxed{80\%}\), recall \(192/288=\boxed{66,67\%}\), accuracy \((192+864)/1200=\boxed{88\%}\), specificity \(864/912\approx\boxed{94,74\%}\).
9. FNR \(96/288=\boxed{33,33\%}\), FPR \(48/912\approx\boxed{5,26\%}\), NPV \(864/960=\boxed{90\%}\), prevalence ước lượng \((192+96)/1200=\boxed{24\%}\).
10. Mẫu có tỷ trọng predicted-positive **60/140** thay vì population **240/1200**, nên TP nhiều tương đối so FN. Chênh \(85,71-66,67=\boxed{19,04\text{ điểm \%}}\); phải mở rộng từng cell, không nhân một tỷ số bằng trọng số trung bình.
11. Tầng predicted-negative: **8/80** reviewed cần xử lý, trọng số **12**, nên FN ước lượng \(8\times12=\boxed{96}\). Chỉ **8 FN thực được quan sát** và sampling/label uncertainty tồn tại, nên 96 không phải 96 case đã duyệt.
12. Human-positive mẫu \(56/140=\boxed{40\%}\), ước lượng population \(288/1200=\boxed{24\%}\); model positive rate thực từ log \(240/1200=\boxed{20\%}\). Hai tỷ lệ đầu đo từ **reference labels**, tỷ lệ cuối từ **prediction metadata**.
13. Đồng thuận \(49+75=\boxed{124}\), bất đồng \(7+9=\boxed{16}\), observed \(124/140=\boxed{88,57\%}\). \(p_e=(56/140)(58/140)+(84/140)(82/140)\approx0,5171\), kappa \((0,885714-0,517143)/(1-0,517143)\approx\boxed{0,7633}\). Kappa không phải classifier accuracy.
14. Double review \(140\times2\times3=\boxed{840\text{ phút}}\); adjudication \(16\times5=\boxed{80\text{ phút}}\). Tổng \(\boxed{920\text{ phút}=15\text{ giờ }20\text{ phút}}\) thời gian lao động, không phải elapsed wall time, chưa gồm overhead.
15. **Không**. PENDING không là TN; 20/80 chưa duyệt tạo non-response. Báo response rate **60/80=75%** ở tầng âm, nguyên nhân thiếu, coverage từng phân khúc và xử lý phù hợp; nếu review không ngẫu nhiên thiếu thì trọng số cơ bản không khắc phục được thiên lệch.
16. Ví dụ: **phủ định** (“không bị tính trùng”) gây FP → audit câu phủ định; **đa ý định** (“dịch vụ tốt nhưng hóa đơn sai”) gây FN → check toàn bộ yêu cầu trong câu; **thiếu thread** (“vẫn vậy”) → đánh `UNCERTAIN`, lấy context. Có thể thêm text không dấu, Việt–Anh, ASR/OCR.
17. **Không**. 20 challenge cases được chọn vì khó nên không có inclusion probability như SRS. Báo riêng challenge pass rate và phân tích taxonomy; nếu muốn đưa vào inference population cần một thiết kế lấy mẫu xác suất mới và trọng số phù hợp.
18. Rubric: **faithfulness** (không bịa thông tin), **coverage** (không bỏ sót sự cố quan trọng), **correct attribution** (không gán sai người/thời điểm), **safety/privacy** (không lộ PII), **clarity/actionability**, cùng mức severity. Ghi `CRITICAL_UNSUPPORTED_CLAIM` khi tóm tắt bịa khoản thu/điều khoản, giữ source span/evidence, reviewer và phiên bản, không chấm “trôi chảy” bù cho lỗi critical.
19. Khóa `feedback_id × audit_id × rubric_version` phù hợp; lấy **revision mới nhất `recorded_at <= evaluation_as_of`** bằng `ROW_NUMBER` rồi mới lọc `status=FINAL`; JOIN một-một với population/sample manifest và model issue; kiểm uniqueness/coverage, không bỏ `PENDING`; lưu evidence, review timestamp, label history và source snapshot. Nếu có revision mới sau as-of, dùng trong báo cáo phiên bản mới, không hồi tố nhãn cũ.
20. Ví dụ: “Chúng tôi audit **140/1.200 phản hồi** tháng 11/2026 bằng lấy mẫu ngẫu nhiên phân tầng: **60** trong nhóm mô hình dự đoán cần xử lý và **80** trong nhóm dự đoán không cần. Hai reviewer độc lập cùng phân xử tạo bảng mẫu TP48/FP12/FN8/TN72; trọng số **4 và 12** cho ước lượng tổng thể **TP192/FP48/FN96/TN864**. Theo đó precision ước lượng **80%**, recall **66,67%**, accuracy **88%**, khác recall thô trên mẫu **85,71%** vì hai tầng không tự trọng số. Ước lượng **96 FN** xuất phát từ chỉ 8 FN đã duyệt nên phải báo bất định, đồng thời đọc kỹ các trường hợp thanh toán, phủ định và thiếu context. Hai reviewer bất đồng **16/140** trường hợp và cần giữ bằng chứng/rubric version, không coi reference là tuyệt đối. Đề nghị bổ sung audit ở predicted-negative và các ca khó nhưng báo hai mẫu riêng, bảo vệ PII và đánh giá thay đổi model/threshold trên validation mới trước khi quyết định rollout.”

## Ghi nhớ

**Muốn đánh giá chất lượng text analytics bằng mắt người một cách có căn cứ, phải có mẫu đúng, nhãn đúng và phép suy rộng đúng.** Đầu tiên chốt nhiệm vụ, unit `feedback_id`, rubric `ACTIONABLE=1/0/UNCERTAIN`, snapshot/model version, rồi rút **probability sample** phù hợp; review độc lập, phân xử bất đồng và lưu evidence. Trong fixture 1.200 feedback, model dự đoán dương **240**, âm **960**, mẫu audit **60/80** có TP48/FP12/FN8/TN72; vì xác suất chọn khác nhau, **trọng số 4/12** cho estimated population **TP192/FP48/FN96/TN864**, precision **80%**, recall **66,67%**, accuracy **88%**. **Recall mẫu thô 85,71% là sai nếu trình bày như population recall**; estimated FN **96** không phải 96 phản hồi đã được người đọc xác nhận. Hai reviewer đồng thuận **124/140**, 16 ca bất đồng cần phân xử; review có nhãn `UNCERTAIN/PENDING` không được ép thành âm. Tách **challenge set chủ đích** khỏi mẫu xác suất, báo **độ bất định, non-response, phân khúc, loại lỗi và quyền riêng tư**, không thay confidence score bằng xác suất nếu chưa calibration. Sau cùng chỉ triển khai cải tiến khi có **validation độc lập, guardrails, versioning, human escalation và bằng chứng giá trị quyết định**, thay vì tối ưu một con số accuracy đẹp.

