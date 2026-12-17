# Hiệu chỉnh thiên lệch vị trí trong log hiển thị và kiểm tra giả định về xác suất được quan sát

> **Học phần:** **AI_DEEP_LEARNING** — chương **So sánh thực nghiệm**. Trong hệ thống tìm kiếm, gợi ý và truy xuất đa phương thức, người dùng thường chỉ tương tác với một phần nhỏ các kết quả được hiển thị. Một mục ở đầu danh sách có cơ hội được nhìn thấy và nhấp cao hơn mục ở cuối, ngay cả khi mức độ liên quan giống nhau. Vì vậy, click logs không phải nhãn relevance đầy đủ: chúng là phản hồi có chọn lọc bởi chính sách hiển thị, vị trí, khả năng quan sát và hành vi người dùng. Bài học phân biệt xác suất được phân phối vào vị trí với xác suất được kiểm tra, xây dựng mô hình position bias, dùng propensity weighting và counterfactual evaluation, đồng thời kiểm tra overlap, tính ngẫu nhiên, chất lượng log và các giả định cần thiết trước khi kết luận mô hình mới tốt hơn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích position bias trong log tìm kiếm, gợi ý và ranking đa phương thức.
2. Phân biệt impression, exposure, examination, click, relevance và observed feedback.
3. Giải thích vì sao non-click không đồng nghĩa với negative relevance.
4. Phân biệt logging-policy propensity với examination propensity theo vị trí.
5. Mô tả Position-Based Model (PBM), Cascade Model và các giả định của chúng.
6. Thiết kế thử nghiệm ngẫu nhiên để nhận diện ảnh hưởng của vị trí.
7. Ước lượng hoặc kiểm tra propensity từ log và dữ liệu exploration.
8. Dùng Inverse Propensity Scoring (IPS), Self-Normalized IPS (SNIPS) và Doubly Robust (DR).
9. Kiểm tra positivity/overlap, propensity calibration, weight distribution và effective sample size.
10. Nhận diện confounding, selection bias, missing-not-at-random và policy drift.
11. Phân tích tác động của slate interference và feedback giữa các vị trí.
12. Viết mã Python để kiểm tra propensity và đánh giá counterfactual.
13. Thiết kế bootstrap theo đơn vị độc lập và diễn giải uncertainty.
14. So sánh ranking models trên cùng population, policy và evaluation protocol.
15. Ghi rõ giới hạn của kết luận khi dữ liệu không hỗ trợ một counterfactual policy.

## 2. Bối cảnh: log hiển thị không phải nhãn đầy đủ

### 2.1. Một ví dụ đơn giản

Một trang tìm kiếm hiển thị năm kết quả. Người dùng nhấp kết quả ở vị trí đầu tiên và không nhấp bốn kết quả còn lại.

Có thể quan sát:
- kết quả nào được server trả về;
- thứ tự và vị trí được render;
- có sự kiện click hay không;
- thời điểm click;
- một số tín hiệu như dwell time hoặc conversion nếu được ghi nhận.

Không thể tự động kết luận:
- người dùng đã nhìn thấy cả năm kết quả;
- người dùng đã đọc và đánh giá cả năm;
- bốn kết quả không được nhấp là không liên quan;
- kết quả đầu được nhấp chỉ vì nội dung tốt hơn;
- vị trí không ảnh hưởng hành vi.

Người dùng có thể chỉ nhìn phần đầu trang, dừng sau kết quả đầu tiên hoặc rời trang trước khi các kết quả cuối được tải. Một non-click có thể biểu thị không được nhìn thấy, không được chú ý, không đủ hấp dẫn hoặc thực sự không liên quan.

### 2.2. Các khái niệm cần tách riêng

| Khái niệm | Ý nghĩa |
| --- | --- |
| Candidate | Item được hệ thống cân nhắc để hiển thị |
| Assignment | Quyết định đưa item vào một slot/vị trí |
| Impression | Hệ thống ghi nhận item được gửi hoặc render |
| Viewable exposure | Item thực sự nằm trong vùng có thể nhìn thấy theo tiêu chí đo |
| Examination | Người dùng chú ý/kiểm tra item; thường là biến ẩn |
| Click | Hành động nhấp hoặc tương tác được ghi nhận |
| Relevance | Mức phù hợp tiềm ẩn hoặc được đánh giá theo task |
| Observation | Feedback mà hệ thống thực sự ghi được |
| Propensity | Xác suất của một hành động hoặc trạng thái quan sát dưới điều kiện xác định |

Impression do server ghi không nhất thiết là viewable exposure. Viewability cũng không chứng minh người dùng đã đọc hoặc xử lý nội dung.

### 2.3. Vì sao click là phản hồi có chọn lọc?

Một click thường cần nhiều điều kiện:
1. item được chọn vào kết quả;
2. item được đặt ở một vị trí;
3. item được render và có thể nhìn thấy;
4. người dùng chú ý đến item;
5. nội dung/preview tạo động lực tương tác;
6. click event được gửi và ghi nhận thành công.

Vì vậy, click phụ thuộc cả chất lượng nội dung lẫn cơ chế quan sát. Nếu dùng click trực tiếp làm nhãn relevance mà không xét quá trình này, mô hình có thể học lại chính thiên lệch của hệ thống cũ.

### 2.4. Position bias là gì?

Position bias là xu hướng người dùng tương tác khác nhau do vị trí hiển thị. Trong nhiều giao diện, vị trí đầu được chú ý nhiều hơn, nhưng dạng và độ lớn của hiệu ứng còn phụ thuộc:
- thiết bị và kích thước màn hình;
- loại trang hoặc layout;
- số lượng kết quả;
- dạng nội dung;
- truy vấn và ý định;
- hành vi cuộn;
- thời gian tải và viewability;
- các kết quả đứng trước.

Không giả định xác suất examination chỉ là một hàm giảm đều theo vị trí. Điều này cần được đo hoặc kiểm tra.

## 3. Mô hình hóa quá trình tạo observed feedback

### 3.1. Chuỗi sự kiện

Có thể biểu diễn quá trình đơn giản:

~~~text
Context / query / user state
          |
          v
Candidate generation
          |
          v
Logging policy chooses items and positions
          |
          v
Rendered impression / viewable exposure
          |
          v
User examination (often latent)
          |
          v
Click / dwell / conversion event
          |
          v
Observed interaction log
~~~

Mỗi bước có thể loại bỏ một phần item hoặc feedback. Log chỉ chứa những gì pipeline ghi được.

### 3.2. Biến quan sát và biến ẩn

Với request i và item j:
- \(X_i\): context như query, user state, device và thời điểm;
- \(A_{ij}\): item có được gán vào một vị trí hay không;
- \(K_{ij}\): vị trí được gán;
- \(V_{ij}\): item có viewable exposure;
- \(E_{ij}\): item được examination;
- \(R_{ij}\): relevance hoặc utility tiềm ẩn;
- \(C_{ij}\): click được quan sát;
- \(O_{ij}\): trạng thái feedback được quan sát/ghi log.

Một mô hình đơn giản có thể dùng:

\[
C_{ij}=V_{ij}E_{ij}Z_{ij},
\]

trong đó \(Z_{ij}\) là hành vi click khi item đã được xem xét. Đây là mô hình minh họa; các biến có thể không độc lập và click không phải phép đo trực tiếp của relevance.

### 3.3. Xác suất quan sát là tích của nhiều bước

Theo quy tắc xác suất có điều kiện:

\[
P(O=1\mid X,A,K)
=
P(V=1\mid X,A,K)
P(E=1\mid V=1,X,A,K)
P(C=1\mid E=1,V=1,X,A,K),
\]

nếu định nghĩa O là một click được ghi nhận và các xác suất được phân rã theo thứ tự điều kiện trên.

Nếu log chỉ ghi impression, xác suất impression khác xác suất click. Nếu mục tiêu là đánh giá relevance từ click, phải xác định rõ sự kiện nào được coi là quan sát.

### 3.4. Không gộp mọi propensity thành một con số

Có ít nhất hai loại propensity quan trọng:

- **Logging-policy/action propensity:** xác suất chính sách logging chọn item, slate hoặc hành động cụ thể trong context.
- **Examination propensity:** xác suất người dùng kiểm tra item ở vị trí đó, với điều kiện item đã được hiển thị phù hợp.

Ngoài ra còn có viewability propensity và event-capture probability. Chúng trả lời các câu hỏi khác nhau. Không thay examination propensity vào công thức đánh giá policy nếu estimand cần logging-policy propensity, và không nhân các trọng số một cách máy móc.

### 3.5. Một sơ đồ nhân quả khái quát

~~~text
Context X ------> Candidate set ------> Logging policy
   |                                      |
   |                                      v
   |                                  Item / slot A,K
   |                                      |
   v                                      v
Latent relevance R ----------------> Examination E
   |                                      |
   +-------------------------------> Click C
                                          |
                                          v
                                    Observed log
~~~

Context và latent relevance có thể ảnh hưởng cả việc item được xếp hạng lẫn click. Nếu chính sách cũ dùng tín hiệu relevance mà evaluator không ghi nhận, vị trí và chất lượng item bị confound. Sơ đồ này chỉ là khung suy nghĩ; cấu trúc thực tế phụ thuộc hệ thống.

## 4. Phân biệt position bias, selection bias và missing feedback

### 4.1. Position bias

Cùng một item với cùng context có thể nhận xác suất click khác nhau khi đặt ở vị trí khác nhau vì khả năng được kiểm tra thay đổi.

### 4.2. Selection bias

Hệ thống chỉ hiển thị một tập con candidate. Item được chọn có thể khác item không được chọn về chất lượng, độ phổ biến, nguồn, chính sách an toàn hoặc lịch sử tương tác.

Hiệu chỉnh vị trí không tự khôi phục feedback cho những item chưa từng vào candidate set.

### 4.3. Missing-not-at-random feedback

Khả năng một relevance label được quan sát phụ thuộc vào vị trí và chính hành vi liên quan. Vì thế, dữ liệu thiếu không nhất thiết ngẫu nhiên.

Không thể xem mọi non-click là nhãn negative rồi huấn luyện như supervised classification thông thường nếu chưa xác định semantics.

### 4.4. Exposure bias và feedback loops

Mô hình hiện tại quyết định item nào được hiển thị. Các item được hiển thị có nhiều cơ hội thu thập click hơn; click sau đó lại được dùng để huấn luyện mô hình tiếp theo. Vòng lặp này có thể làm:
- item phổ biến tiếp tục được ưu tiên;
- item mới hoặc hiếm ít cơ hội được quan sát;
- ranking cũ tự củng cố;
- phân phối dữ liệu drift theo policy;
- đánh giá offline trở nên lệch về policy đang chạy.

Exploration có kiểm soát giúp thu thập dữ liệu ngoài vùng hành động quen thuộc.

## 5. Position-Based Model (PBM)

### 5.1. Công thức cơ bản

PBM giả định click xảy ra khi người dùng examination item và item đủ hấp dẫn/relevant:

\[
P(C=1\mid q,d,k)=e_k r_{q,d},
\]

trong đó:
- \(e_k=P(E=1\mid k)\): examination propensity ở vị trí k;
- \(r_{q,d}=P(R=1\mid q,d)\): xác suất relevance/attractiveness theo query q và document d.

Trong phiên bản đơn giản:
- người dùng có thể examination item theo vị trí;
- nếu không examination thì không click;
- khi examination, click phụ thuộc item/context;
- examination và relevance độc lập có điều kiện theo biến đã mô hình hóa.

Đây là giả định mạnh, không phải quy luật phổ quát.

### 5.2. Ví dụ minh họa

Giả sử hai vị trí có examination propensity:

\[
e_1=1.0,\qquad e_2=0.5.
\]

Hai nhóm item có cùng relevance rate 0,20 và được phân phối ngẫu nhiên đều vào hai vị trí. Khi đó:

\[
P(C=1\mid k=1)=1.0\times0.20=0.20,
\]

\[
P(C=1\mid k=2)=0.5\times0.20=0.10.
\]

CTR ở vị trí 2 thấp bằng một nửa dù relevance như nhau. Nếu bỏ qua vị trí, ta có thể kết luận sai rằng item ở vị trí 2 kém hơn.

### 5.3. Điều kiện để diễn giải PBM

PBM cơ bản cần xem xét:
- examination propensity có được mô hình hóa đủ theo context không;
- relevance không bị thay đổi bởi vị trí theo cách chưa mô hình hóa;
- item assignments có đủ variation để tách position effect khỏi item quality;
- click event được ghi nhận đáng tin cậy;
- item có cùng định nghĩa và trải nghiệm ở các vị trí;
- các tác động từ item đứng trước có thể bỏ qua hoặc đã được mô hình hóa.

Nếu người dùng click item đầu rồi dừng, examination ở các vị trí sau phụ thuộc hành vi trước đó. PBM độc lập theo vị trí có thể không phù hợp.

### 5.4. Chuẩn hóa propensity

Trong PBM, thường đặt \(e_1=1\) làm mốc vì chỉ quan sát tích \(e_k r_{q,d}\), không xác định đồng thời scale tuyệt đối của cả hai nếu thiếu anchor hoặc thông tin bổ sung.

Do đó, examination propensity thường được diễn giải tương đối với vị trí tham chiếu. Không diễn giải \(e_1=1\) như tuyên bố mọi người dùng đều thực sự nhìn thấy mọi item ở vị trí đầu.

### 5.5. PBM không phải mô hình duy nhất

Các mô hình click khác có thể phù hợp hơn:
- **Cascade model:** examination vị trí sau phụ thuộc việc người dùng dừng hay tiếp tục sau item trước.
- **Dependent click model:** click trước ảnh hưởng xác suất examination/click sau.
- **Dynamic Bayesian network:** mô hình hóa chuỗi trạng thái examination, satisfaction và click.
- **User-browsing models:** mô hình hóa viewport, scrolling, layout và hành vi người dùng.
- **Contextual examination models:** examination phụ thuộc vị trí, device, page type, query hoặc user state.

Chọn model theo cơ chế giao diện và dữ liệu, không chọn chỉ vì dễ tính.

## 6. Examination propensity và logging-policy propensity

### 6.1. Examination propensity

Đại lượng:

\[
e_k(x)=P(E=1\mid V=1,K=k,X=x)
\]

mô tả khả năng item được kiểm tra sau khi đã có viewable exposure. Nó phục vụ hiệu chỉnh position bias trong click feedback.

Có thể cần conditioning theo:
- vị trí;
- device;
- viewport;
- page type;
- loại kết quả;
- scroll depth;
- user/session state.

Nếu dùng một vector e_k toàn cục cho mọi context, cần kiểm tra giả định invariance.

### 6.2. Logging-policy propensity

Với context x, chính sách logging chọn action a với xác suất:

\[
p_0(a\mid x)=P(A=a\mid X=x,\pi_0).
\]

Action có thể là:
- một item tại một slot;
- một cặp item/slot;
- toàn bộ ranking slate;
- một permutation trong candidate set;
- một hành động của recommender.

Đây là xác suất cần cho off-policy evaluation (OPE) theo action được định nghĩa.

### 6.3. Propensity của một slate

Nếu target policy tạo một ranking gồm nhiều vị trí, xác suất của cả slate là:

\[
p_0(\mathbf{a}\mid x)
=
P(A_1=a_1,\ldots,A_K=a_K\mid x,\pi_0).
\]

Không mặc định bằng tích các propensity từng slot. Các slot có thể phụ thuộc nhau vì không lặp item, candidate constraints hoặc sequential ranking.

### 6.4. Khi nào cần cả hai?

Ví dụ:
- Muốn ước lượng examination propensity để sửa bias của click labels: cần mô hình examination.
- Muốn đánh giá một ranking policy mới từ logged bandit data: cần logging-policy action propensity.
- Muốn dùng click feedback đã chịu position bias để học relevance rồi đánh giá policy mới: cần định nghĩa estimand và cơ chế quan sát rõ ràng; có thể cần xử lý cả selection và examination, không được nhân trọng số theo công thức tùy tiện.

### 6.5. Không có overlap thì không có phép màu thống kê

Nếu policy cũ luôn đặt item A ở vị trí 1 và không bao giờ đặt nó ở vị trí 2, log không chứa bằng chứng trực tiếp về kết quả counterfactual của A ở vị trí 2.

Nếu:

\[
p_0(a\mid x)=0,\quad \pi(a\mid x)>0,
\]

thì importance weight không xác định. Không thể khắc phục bằng cách clipping hoặc thay propensity bằng một số nhỏ giả tạo. Cần exploration mới, giới hạn target policy vào vùng có support, hoặc nêu rõ rằng policy đó không thể đánh giá từ log hiện tại.

## 7. Giả định cần có cho counterfactual evaluation

### 7.1. Consistency và định nghĩa action rõ ràng

Kết quả quan sát được khi action thực tế là a phải tương ứng với potential outcome của chính action a. Action cần được định nghĩa đủ chi tiết:
- item;
- vị trí;
- slate;
- context;
- rendering/layout;
- các điều kiện can thiệp liên quan.

Nếu cùng action label nhưng layout, preview hoặc cách render khác nhau, consistency có thể không thỏa.

### 7.2. Conditional exchangeability / no unmeasured confounding

Sau khi điều kiện hóa trên context và các biến được log, action assignment phải độc lập với potential outcomes liên quan.

Điều này dễ đạt hơn trong randomized exploration. Với deterministic ranker dựa trên feature ẩn hoặc tín hiệu không được log, giả định có thể sai.

Không thể kiểm tra đầy đủ unconfoundedness chỉ bằng thống kê quan sát; cần hiểu logging system và thiết kế thử nghiệm.

### 7.3. Positivity / overlap

Mọi action mà target policy có thể chọn cần có xác suất dương dưới logging policy trong các context mục tiêu:

\[
\pi(a\mid x)>0 \Rightarrow p_0(a\mid x)>0.
\]

Propensity rất nhỏ cũng gây vấn đề thực tế vì tạo trọng số rất lớn và variance cao, dù về toán học vẫn dương.

### 7.4. Propensity được ghi hoặc ước lượng đúng

Nếu dùng IPS, propensity phải tương ứng với xác suất action thật sự được chọn dưới logging policy. Ghi nhầm:
- xác suất marginal thay cho conditional probability;
- xác suất từng slot thay cho xác suất slate;
- probability sau clipping;
- propensity của policy version khác;

có thể làm estimator sai.

Ưu tiên log xác suất chính xác ngay tại thời điểm quyết định.

### 7.5. Stable unit và interference

Một số estimator giả định reward của một đơn vị không bị ảnh hưởng bởi action của đơn vị khác. Với ranking slate, các item trong cùng một request có thể tương tác:
- click item đầu làm giảm examination item sau;
- hai kết quả cạnh tranh cùng ý định;
- một item thay đổi sự chú ý tới item khác;
- vị trí và nội dung trước đó ảnh hưởng dwell time.

Khi có interference trong slate, cần định nghĩa action ở cấp slate hoặc dùng mô hình sequential phù hợp. Không áp dụng IPS item-wise như thể các slot độc lập nếu giả định đó sai.

### 7.6. Population và policy stability

OPE từ log cũ có thể không đại diện cho:
- user population mới;
- mùa vụ hoặc chiến dịch mới;
- UI/layout đã đổi;
- candidate generator khác;
- logging policy khác;
- hệ thống tracking thay đổi.

Ghi policy version, UI version, experiment bucket, thời gian và data schema version.

## 8. Thiết kế exploration để nhận diện position bias

### 8.1. Vì sao cần randomization?

Nếu item tốt luôn được đặt ở vị trí đầu, CTR cao ở vị trí đầu có thể do:
- position effect;
- item quality;
- cả hai.

Randomization tạo variation có kiểm soát để tách hai nguyên nhân.

### 8.2. Randomized swaps

Một thử nghiệm đơn giản:
1. chọn các request đủ điều kiện;
2. chọn một cặp vị trí gần nhau;
3. hoán đổi thứ tự item với xác suất đã định;
4. giữ các yếu tố khác ổn định;
5. log assignment probability;
6. so sánh click/examination outcomes.

Adjacent swaps giảm thay đổi trải nghiệm nhưng có thể không đủ để xác định propensity cho toàn bộ vị trí.

### 8.3. Randomized bucket

Có thể phân bổ một tỷ lệ nhỏ traffic vào các ranking variants được thiết kế trước. Mỗi variant có xác suất chọn đã biết. Cách này hữu ích khi muốn đánh giá policy ở cấp slate.

Phải bảo đảm:
- randomization thực sự được thực thi;
- không bị override bởi fallback;
- propensity được ghi đúng;
- mỗi variant có đủ support;
- user experience và safety constraints được kiểm soát.

### 8.4. Exploration có giới hạn

Không cần randomize toàn bộ danh sách một cách tùy tiện. Có thể:
- chỉ hoán đổi trong nhóm item có relevance dự kiến tương tự;
- giới hạn vị trí;
- giới hạn tỷ lệ traffic;
- loại trừ item không an toàn hoặc không đủ điều kiện;
- dừng thử nghiệm khi có guardrail violation.

Exploration cần cân bằng chất lượng trải nghiệm với giá trị thông tin.

### 8.5. Log xác suất tại thời điểm quyết định

Với mỗi request, lưu:
- policy ID/version;
- candidate set và eligibility;
- action/slate được chọn;
- slot assignments;
- conditional probability của từng bước randomization;
- joint slate propensity nếu cần;
- random seed hoặc experiment bucket;
- fallback/override reason.

Không tái tạo propensity từ code hiện tại nếu code đã đổi sau khi log được tạo.

### 8.6. Kiểm tra randomization

Sau khi triển khai, kiểm tra:
- covariate balance giữa các arms;
- tỷ lệ phân bổ thực tế so với xác suất dự kiến;
- sample ratio mismatch;
- sự khác biệt về device, query, user cohort;
- missing events theo arm;
- fallback và override rate.

Randomization có thể bị phá vỡ bởi eligibility filters, caching, routing hoặc logging bugs.

## 9. Ước lượng examination propensity

### 9.1. Ước lượng trực tiếp từ randomized data

Nếu item được phân phối ngẫu nhiên qua các vị trí và relevance mix cân bằng, CTR theo vị trí có thể cung cấp thông tin về examination effect.

Tuy nhiên, CTR thô chỉ là proxy nếu:
- item distribution cân bằng;
- context mix cân bằng;
- click propensity khi examined không đổi;
- viewability và logging không đổi;
- các tương tác giữa slots được kiểm soát.

Nếu không, CTR theo vị trí trộn position effect với item/context composition.

### 9.2. PBM latent-variable likelihood

Với PBM cơ bản:

\[
P(C=1\mid k,q,d)=e_k r_{q,d}.
\]

Có thể ước lượng \(e_k\) và \(r_{q,d}\) bằng maximum likelihood hoặc EM. Do chỉ quan sát tích, cần anchor như \(e_1=1\) hoặc một nguồn thông tin bổ sung.

### 9.3. EM trực giác

Giả sử:
- \(E\) là latent examination;
- \(R\) là latent click propensity khi examined;
- \(C=1\) chỉ xảy ra khi E=1;
- \(P(E=1)=e_k\);
- \(P(C=1\mid E=1)=r_{q,d}\).

Với click quan sát được, E=1 theo giả định PBM. Với non-click:

\[
P(E=1\mid C=0)
=
\frac{e_k(1-r_{q,d})}{1-e_k r_{q,d}}.
\]

E-step ước lượng xác suất examination ẩn cho non-click. M-step cập nhật e và r dựa trên kỳ vọng latent counts. Cần cố định scale hoặc regularize để tránh nghiệm không nhận dạng.

### 9.4. Pseudocode EM khái quát

~~~python
# Conceptual outline only; not a production estimator.
initialize e[position], r[query_item]
fix e[reference_position] = 1.0

repeat until convergence:
    for each impression:
        if click == 1:
            expected_exam = 1.0
        else:
            expected_exam = (
                e[position] * (1.0 - r[query_item])
                / (1.0 - e[position] * r[query_item])
            )

    update e[position] from expected examination counts
    update r[query_item] from observed clicks / expected examinations
    normalize to the chosen reference constraint
~~~

Cần xử lý smoothing, sparse query-item pairs, context heterogeneity và numerical stability. Không áp dụng trực tiếp pseudocode cho Cascade Model hoặc slate có strong interference.

### 9.5. Đánh giá propensity model

Kiểm tra:
- propensity theo vị trí có nằm trong [0,1] không;
- anchor/normalization có đúng không;
- propensity có thay đổi theo device/context không;
- dự đoán có phù hợp randomized holdout không;
- residual click patterns còn phụ thuộc position không;
- propensity cực nhỏ có xuất hiện bất thường không.

Calibration của propensity cần được đánh giá trên dữ liệu có cơ chế quan sát đủ tin cậy, không chỉ trên cùng dữ liệu đã fit.

### 9.6. Context-dependent examination

Nếu examination phụ thuộc device hoặc layout:

\[
e_k(x)=P(E=1\mid K=k,X=x).
\]

Có thể mô hình hóa bằng logistic regression, generalized additive model hoặc neural model, nhưng phải tránh overfit và đảm bảo positivity. Mô hình phức tạp không bù được việc thiếu randomization hoặc thiếu biến confounder quan trọng.

## 10. Hiệu chỉnh click labels cho training

### 10.1. Inverse examination weighting

Trong thiết lập đơn giản, một click ở vị trí k có thể được gán trọng số:

\[
w_k=\frac{1}{e_k}.
\]

Trọng số này tăng ảnh hưởng của click ở vị trí có cơ hội examination thấp, nhằm giảm việc mô hình chỉ học những item được ưu tiên ở vị trí cao.

### 10.2. Giới hạn của positive-only weighting

Click thường là positive feedback; non-click không nhất thiết là negative relevance vì item có thể chưa được examined. Do đó:
- không mặc định nhân loss của mọi non-click với \(1/e_k\);
- không tạo negative label cho item chưa viewable;
- phân biệt unexamined, examined-no-click và clicked nếu log hỗ trợ;
- nếu không quan sát examination, dùng click model hoặc weak-label protocol có giả định rõ.

### 10.3. Weighted classification loss

Nếu label được quan sát với xác suất p_i và mục tiêu là loss trên population đầy đủ, có thể dùng:

\[
\widehat L=
\frac{1}{N}\sum_i\frac{O_i}{p_i}\ell(f(x_i),y_i),
\]

khi observation mechanism và assumptions phù hợp. Đây là Horvitz-Thompson-style estimator; nếu p_i sai hoặc gần zero, kết quả không đáng tin và variance có thể rất lớn.

Trong click setting, xác suất quan sát label relevance có thể không bằng riêng \(e_k\). Phải xác định rõ O_i và p_i tương ứng với nhãn nào.

### 10.4. Pairwise ranking loss

Pairwise training từ clicked và non-clicked items cần xác định non-click có đủ điều kiện làm negative không. Một negative đáng tin hơn khi:
- item thực sự viewable/examined;
- có tín hiệu explicit rejection hoặc judgment;
- được lấy từ randomized comparison có semantics rõ;
- hoặc được mô hình hóa như unlabeled data thay vì negative chắc chắn.

Weight pairwise có thể dựa trên propensity của cả positive và negative pair, nhưng phải suy ra từ sampling design; không áp dụng một hệ số chung mà không xác định estimand.

### 10.5. Position features và debiasing

Có thể đưa position vào click prediction model để dự đoán CTR, nhưng điều đó không tự tạo relevance model không thiên lệch. Nếu mục tiêu là dự đoán click trong UI hiện tại, position feature là hợp lý. Nếu mục tiêu là relevance độc lập với vị trí, cần mô hình hóa hoặc loại bỏ position effect theo protocol nhân quả phù hợp.

## 11. Counterfactual policy evaluation bằng IPS

### 11.1. Mục tiêu

Giả sử có logged contextual bandit data:

\[
D=\{(x_i,a_i,r_i,p_0(a_i\mid x_i))\}_{i=1}^{N}.
\]

Muốn ước lượng giá trị của target policy \(\pi(a\mid x)\) mà không triển khai nó trực tiếp.

### 11.2. IPS estimator

\[
\widehat V_{\mathrm{IPS}}(\pi)
=
\frac{1}{N}
\sum_{i=1}^{N}
\frac{\pi(a_i\mid x_i)}
{p_0(a_i\mid x_i)}
r_i.
\]

Trong target policy deterministic, tử số là 1 nếu logged action trùng target action, còn lại là 0.

### 11.3. Trực giác

Nếu logging policy hiếm khi chọn một action nhưng target policy thường chọn nó, mỗi quan sát action đó đại diện cho nhiều trường hợp trong target population. Importance weight điều chỉnh chênh lệch phân phối.

Đổi lại, một số ít quan sát có thể nhận trọng số rất lớn và chi phối estimate.

### 11.4. Điều kiện áp dụng

IPS cần:
- action được định nghĩa đúng;
- logging propensity đúng và dương;
- target policy nằm trong support;
- reward được quan sát theo semantics phù hợp;
- consistency và no-unmeasured-confounding;
- interference được xử lý ở đúng đơn vị action.

Với ranking, action có thể là slate. Nếu dùng propensity từng slot thay cho joint slate propensity, cần chứng minh factorization hoặc dùng estimator sequential thích hợp.

### 11.5. Không dùng examination propensity thay logging propensity

Nếu target policy đổi thứ tự item, xác suất logging chọn slate là một đại lượng. Examination propensity mô tả khả năng user kiểm tra slot sau khi hiển thị. Hai đại lượng có thể cùng xuất hiện trong một mô hình, nhưng không thể thay thế nhau.

## 12. SNIPS, clipping và variance

### 12.1. Self-Normalized IPS

SNIPS:

\[
\widehat V_{\mathrm{SNIPS}}(\pi)
=
\frac{\sum_i w_i r_i}{\sum_i w_i},
\qquad
w_i=\frac{\pi(a_i\mid x_i)}{p_0(a_i\mid x_i)}.
\]

SNIPS thường giảm độ nhạy với scale tổng trọng số nhưng có thể có finite-sample bias. Báo cả IPS và SNIPS khi phù hợp.

### 12.2. Weight clipping

Có thể giới hạn:

\[
\tilde w_i=\min(w_i,w_{\max}).
\]

Clipping giảm variance nhưng tạo bias. Chọn ngưỡng bằng validation hoặc sensitivity analysis, không chọn chỉ để metric đẹp hơn trên test.

Báo:
- clipping threshold;
- tỷ lệ observations bị clip;
- max/percentile weights;
- IPS không clip và clipped nếu hữu ích.

### 12.3. Effective sample size

Một chỉ số chẩn đoán:

\[
ESS=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

ESS nhỏ so với N cho thấy estimate bị chi phối bởi ít quan sát có trọng số lớn. ESS không phải số mẫu độc lập chính xác và không thay thế confidence interval.

### 12.4. Positivity trong thực tế

Ngoài việc p0 khác zero, cần xem:
- histogram propensity;
- histogram importance weights;
- target actions ngoài support;
- ESS tổng và theo nhóm;
- tỷ lệ clipping;
- context nào thiếu support.

Nếu target policy chọn hành động chưa từng được logging policy thử, hãy giới hạn claim hoặc thu thập exploration data.

## 13. Doubly Robust estimation

### 13.1. Ý tưởng

DR kết hợp:
- propensity model;
- reward model \(\hat q(x,a)\).

Với contextual bandit, estimator dạng:

\[
\widehat V_{\mathrm{DR}}(\pi)
=
\frac{1}{N}\sum_i
\left[
\sum_a\pi(a\mid x_i)\hat q(x_i,a)
+
\frac{\pi(a_i\mid x_i)}{p_0(a_i\mid x_i)}
(r_i-\hat q(x_i,a_i))
\right].
\]

Thành phần đầu dự đoán reward theo target policy. Thành phần thứ hai hiệu chỉnh residual bằng importance weighting.

### 13.2. Vì sao gọi là doubly robust?

Trong điều kiện regularity và assumptions phù hợp, estimator có thể nhất quán nếu một trong hai nuisance models được đặc tả đúng:
- propensity model đúng; hoặc
- outcome/reward model đúng.

Điều này không cứu được positivity failure, sai action definition, unmeasured confounding nghiêm trọng hoặc reward logging lỗi.

### 13.3. Cross-fitting

Nếu propensity và reward models được học từ cùng dữ liệu dùng để đánh giá, overfitting có thể làm estimator lạc quan. Cross-fitting:
1. chia data thành folds;
2. fit nuisance models trên các folds khác;
3. dự đoán propensity/reward cho fold giữ lại;
4. tính DR score ngoài fold;
5. tổng hợp các scores.

Với dữ liệu theo user/session/time, split phải tôn trọng cấu trúc phụ thuộc và tránh leakage.

### 13.4. So sánh estimator

| Estimator | Cần propensity | Cần reward model | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- | --- |
| Direct Method (DM) | Không bắt buộc | Có | Variance thấp hơn nếu model tốt | Bias nếu reward model sai |
| IPS | Có | Không | Diễn giải trực tiếp theo randomization | Variance lớn, cần overlap |
| SNIPS | Có | Không | Tự chuẩn hóa trọng số | Có finite-sample bias |
| DR | Có | Có | Kết hợp hai nguồn thông tin | Phức tạp, vẫn cần assumptions |

Không chọn estimator chỉ vì tên gọi. So sánh estimates, diagnostics và sensitivity.

## 14. Ví dụ số: position correction và policy IPS

### 14.1. CTR theo vị trí

Giả sử randomized experiment cho thấy hai vị trí có examination propensity:

| Vị trí | Examination propensity |
| --- | ---: |
| 1 | 1,00 |
| 2 | 0,50 |

Nếu relevance mix cân bằng, observed CTR:

| Vị trí | Observed CTR | CTR / examination propensity |
| --- | ---: | ---: |
| 1 | 0,20 | 0,20 |
| 2 | 0,10 | 0,20 |

Raw CTR cho thấy vị trí 2 thấp hơn. Sau hiệu chỉnh theo PBM, ước lượng attractiveness tương đương 0,20 ở cả hai vị trí. Kết luận này chỉ hợp lệ nếu giả định relevance mix cân bằng và PBM phù hợp.

### 14.2. Ví dụ IPS đơn giản

Một logging policy chọn action A với xác suất 0,2. Target policy luôn chọn A. Nếu quan sát một reward bằng 1 cho action A:

\[
w=\frac{1}{0.2}=5,\qquad wr=5.
\]

Quan sát này có trọng số lớn vì action A hiếm trong log. Một mẫu đơn lẻ không phải ước lượng policy value ổn định; cần nhiều requests và overlap.

### 14.3. Tại sao IPS có thể rất nhiễu?

Nếu p0=0,01 thì weight có thể là 100. Một vài events có thể chi phối toàn bộ estimator. Đây là dấu hiệu cần exploration, policy restriction hoặc estimator khác có giả định được nêu rõ, không phải lý do để che giấu trọng số.

### 14.4. Không cộng position correction và policy IPS tùy tiện

Ví dụ trên:
- \(1/e_k\) hiệu chỉnh examination trong PBM;
- \(\pi/p_0\) hiệu chỉnh action distribution trong OPE.

Nếu reward đã được định nghĩa và ghi nhận sau một cơ chế quan sát nhất định, estimator phải được suy ra từ joint probability của thiết kế. Nhân hai trọng số mà không kiểm tra conditional events có thể double-correct hoặc nhắm sai estimand.

## 15. Chẩn đoán giả định và chất lượng propensity

### 15.1. Kiểm tra logging pipeline

Xác minh:
- log chứa đúng policy version;
- propensity được ghi tại thời điểm action;
- candidate eligibility không bị thiếu;
- assignment probability khớp randomization code;
- impressions/clicks được deduplicate đúng;
- delayed events và timeouts được xử lý;
- render failures và viewability được tách riêng;
- fallback policy được ghi nhận.

Một propensity model tốt không thể sửa một log sai cấu trúc.

### 15.2. Kiểm tra balance của randomized experiment

So sánh các covariates trước treatment:
- device;
- query category;
- user cohort;
- candidate count;
- historical engagement;
- time of day;
- locale;
- source/domain.

Dùng standardized mean differences và kiểm tra sample ratio mismatch. Nếu randomization theo user/session, đơn vị kiểm tra phải đúng cấp randomization.

### 15.3. Kiểm tra overlap

Vẽ phân phối:
- logging propensity;
- target/logging importance weights;
- propensity theo context và group;
- tỷ lệ action không được hỗ trợ.

Báo tỷ lệ target actions có p0 dưới ngưỡng thực dụng. Một con số trung bình có thể che vùng context hoàn toàn thiếu support.

### 15.4. Calibration của propensity

Nếu mô hình dự đoán xác suất p:
- chia bins theo predicted propensity;
- so observed assignment frequency với predicted frequency;
- đánh giá log loss/Brier nếu label assignment xác định;
- kiểm tra theo position/device/query group;
- dùng holdout hoặc cross-fitting.

Với randomized assignment, xác suất thiết kế đã biết thường đáng tin hơn propensity model học từ outcome.

### 15.5. Residual diagnostics cho PBM

Sau khi fit PBM, kiểm tra:
- click residual còn phụ thuộc position không;
- residual theo device và query type;
- item quality ước lượng có thay đổi bất thường theo vị trí không;
- các vị trí có ít observations;
- model có dự đoán CTR ngoài [0,1] không;
- click patterns có phụ thuộc previous clicks không.

Nếu residual theo position còn cấu trúc, PBM có thể thiếu biến hoặc sai dạng.

### 15.6. Sensitivity analysis

Thử:
- propensity models khác nhau;
- clipping thresholds khác nhau;
- loại context thiếu overlap;
- policy restrictions khác nhau;
- bootstrap theo các cluster phù hợp;
- reward definitions khác nhau;
- position models có context.

Nếu kết luận đảo chiều dưới thay đổi nhỏ, cần báo kết quả không ổn định.

### 15.7. Unmeasured confounding không thể kiểm tra hoàn toàn

Covariate balance trong randomized experiment là bằng chứng hỗ trợ thiết kế. Trong observational logs, balance trên biến đã quan sát không chứng minh không còn confounder ẩn.

Cần mô tả:
- các biến logging có sẵn;
- các biến quan trọng không có;
- cách logging policy sử dụng feature;
- sensitivity với confounding;
- giới hạn của causal claim.

## 16. Slate interference và mô hình examination phụ thuộc

### 16.1. Vì sao slot không độc lập?

Một user có thể:
- click item đầu rồi dừng;
- đọc snippet item đầu rồi bỏ qua item sau;
- so sánh hai kết quả cạnh nhau;
- chỉ cuộn khi chưa hài lòng;
- bị ảnh hưởng bởi diversity hoặc layout.

Vì vậy, examination ở vị trí k có thể phụ thuộc các item và hành động ở vị trí trước.

### 16.2. Cascade model

Một cascade model thường mô tả người dùng kiểm tra kết quả theo thứ tự và có thể dừng khi đạt satisfaction. Khi đó:

\[
P(E_k=1)
\]

phụ thuộc xác suất người dùng chưa dừng ở các vị trí trước. Click ở vị trí trước có thể làm giảm examination ở các vị trí sau.

Không dùng propensity PBM độc lập nếu dữ liệu thể hiện stopping behavior rõ.

### 16.3. Joint slate evaluation

Nếu reward là tổng click hoặc conversion của cả slate, action nên được định nghĩa là slate. Có thể dùng joint propensity nếu logging policy có xác suất slate được ghi chính xác.

Nhược điểm là số slate có thể rất lớn, khiến overlap yếu. Có thể cần:
- structured slate policies;
- sequential estimators;
- factorization assumptions được kiểm tra;
- randomized candidate/slot experiments;
- giới hạn target policy.

### 16.4. Interference giữa requests

Một số hệ thống còn có interference theo thời gian:
- cùng user nhìn thấy item nhiều lần;
- recommendation thay đổi hành vi sau nhiều sessions;
- inventory hoặc trend thay đổi khi nhiều người dùng tương tác.

Nếu treatment ảnh hưởng outcome của request sau, request-level independence không còn đúng. Có thể cần randomize theo user/session/cluster và bootstrap ở cùng cấp.

## 17. Phân tích theo lớp, nhóm và modality

### 17.1. Theo nhóm truy vấn hoặc ý định

Position bias có thể khác giữa:
- navigational queries;
- informational queries;
- transactional queries;
- exploratory queries;
- head và tail queries.

Báo examination propensity và OPE diagnostics theo query group nếu đủ support.

### 17.2. Theo thiết bị và giao diện

Desktop, mobile, tablet hoặc embedded surfaces có:
- viewport khác nhau;
- số kết quả visible khác nhau;
- scrolling behavior khác nhau;
- card size và layout khác nhau.

Không chuyển propensity từ desktop sang mobile nếu chưa kiểm tra.

### 17.3. Search kết quả đa phương thức

Với image, audio, video và text results, vị trí có thể tương tác với:
- kích thước thumbnail;
- autoplay/preview;
- duration;
- visual prominence;
- card height;
- media type;
- accessibility labels.

Một position propensity chung cho mọi modality có thể không phù hợp.

### 17.4. Group metrics và worst-group support

Báo:
- number of requests;
- number of eligible items;
- number of viewable impressions;
- clicks;
- propensity range;
- ESS;
- metric và confidence interval.

Không kết luận một group kém chỉ từ CTR thô nếu candidate mix và examination khác nhau.

### 17.5. Class/label distribution

Nếu task có relevance grades hoặc class labels, kiểm tra:
- distribution theo position;
- distribution theo group;
- label prevalence;
- exposure coverage;
- rate of unobserved labels.

Position correction không tự sửa class imbalance hoặc candidate generation bias.

## 18. Python: kiểm tra propensity và IPS

### 18.1. Schema logged contextual bandit

Mỗi dòng ví dụ đại diện cho một decision unit đã được định nghĩa. Với action là một item/slot, schema tối thiểu có thể gồm:
- context_id;
- action_id;
- reward;
- logging_propensity;
- target_propensity;
- policy_version;
- cluster_id.

Nếu action là slate, action_id phải định danh slate và propensity phải là xác suất joint slate tương ứng.

### 18.2. Kiểm tra dữ liệu và propensity

~~~python
import numpy as np
import pandas as pd


def validate_logged_bandit(frame):
    required = {
        "context_id",
        "action_id",
        "reward",
        "logging_propensity",
        "target_propensity",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    if frame.empty:
        raise ValueError("No logged decisions")

    p0 = frame["logging_propensity"].to_numpy(dtype=float)
    pi = frame["target_propensity"].to_numpy(dtype=float)
    reward = frame["reward"].to_numpy(dtype=float)

    if not np.isfinite(p0).all() or not np.isfinite(pi).all():
        raise ValueError("Propensities must be finite")
    if not np.isfinite(reward).all():
        raise ValueError("Rewards must be finite")
    if np.any((p0 <= 0.0) | (p0 > 1.0)):
        raise ValueError("Logging propensity must be in (0, 1]")
    if np.any((pi < 0.0) | (pi > 1.0)):
        raise ValueError("Target propensity must be in [0, 1]")

    return {
        "rows": int(len(frame)),
        "min_logging_propensity": float(p0.min()),
        "max_logging_propensity": float(p0.max()),
        "rows_with_positive_target_probability": int(np.sum(pi > 0.0)),
    }
~~~

Hàm này chỉ kiểm tra các giá trị đã ghi. Nó không thể phát hiện target actions không xuất hiện trong log; để kiểm tra overlap đầy đủ, phải có candidate/action support table cho từng context, không chỉ logged actions.

### 18.3. IPS, SNIPS và ESS

~~~python
def ips_estimates(
    reward,
    logging_propensity,
    target_propensity,
    clip_max=None,
):
    reward = np.asarray(reward, dtype=float)
    p0 = np.asarray(logging_propensity, dtype=float)
    pi = np.asarray(target_propensity, dtype=float)

    if not (reward.shape == p0.shape == pi.shape):
        raise ValueError("All input arrays must have the same shape")
    if reward.size == 0:
        raise ValueError("At least one observation is required")
    if not (
        np.isfinite(reward).all()
        and np.isfinite(p0).all()
        and np.isfinite(pi).all()
    ):
        raise ValueError("Inputs must be finite")
    if np.any((p0 <= 0.0) | (p0 > 1.0)):
        raise ValueError("logging_propensity must be in (0, 1]")
    if np.any((pi < 0.0) | (pi > 1.0)):
        raise ValueError("target_propensity must be in [0, 1]")

    weights = pi / p0
    raw_weights = weights.copy()

    if clip_max is not None:
        if clip_max <= 0:
            raise ValueError("clip_max must be positive")
        weights = np.minimum(weights, clip_max)

    ips = float(np.mean(weights * reward))
    weight_sum = float(weights.sum())

    if weight_sum == 0.0:
        snips = np.nan
        ess = 0.0
    else:
        snips = float(np.sum(weights * reward) / weight_sum)
        ess = float(weight_sum**2 / np.sum(weights**2))

    return {
        "ips": ips,
        "snips": snips,
        "ess": ess,
        "n": int(reward.size),
        "max_raw_weight": float(raw_weights.max()),
        "max_used_weight": float(weights.max()),
        "clipped_fraction": float(np.mean(raw_weights > clip_max))
        if clip_max is not None else 0.0,
    }
~~~

Hàm giả định mỗi dòng là một decision unit có reward quan sát được và propensity tương ứng. Với deterministic target policy, target_propensity thường là 1 cho action trùng target action và 0 cho action khác. Nếu có nhiều slots phụ thuộc nhau, hãy dùng propensity của action/slate đúng cấp.

### 18.4. Position-adjusted click rate minh họa

Hàm dưới đây giả định mỗi dòng là một impression hợp lệ có cơ hội viewable theo định nghĩa đã chọn. Nếu frame chứa cả server impressions không render hoặc không đủ điều kiện nhìn thấy, cần lọc/ghi riêng các trạng thái đó trước khi tính.

~~~python
def position_adjusted_ctr(frame, position_col, click_col, exam_propensity):
    rows = []

    for position, subset in frame.groupby(position_col):
        e = exam_propensity.get(position)
        if e is None or not (0.0 < e <= 1.0):
            raise ValueError(
                f"Missing or invalid examination propensity for {position}"
            )

        impressions = len(subset)
        clicks = int(subset[click_col].sum())
        ctr = clicks / impressions if impressions else np.nan

        rows.append({
            "position": position,
            "impressions": impressions,
            "clicks": clicks,
            "observed_ctr": ctr,
            "pbm_adjusted_attractiveness": ctr / e,
        })

    return pd.DataFrame(rows)
~~~

Đây là phép tính minh họa dưới PBM và cần đảm bảo relevance/context mix phù hợp. Giá trị CTR/e có thể vượt 1 khi assumptions sai, propensity sai hoặc sample noise lớn; không tự động clip rồi coi là xác suất hợp lệ.

### 18.5. Bootstrap theo cluster cho IPS delta

~~~python
def cluster_bootstrap_ips_delta(
    frame,
    cluster_col,
    reward_col,
    p0_col,
    target_a_col,
    target_b_col,
    n_bootstrap=1000,
    seed=0,
):
    rng = np.random.default_rng(seed)
    clusters = frame[cluster_col].dropna().unique()

    if frame[cluster_col].isna().any():
        raise ValueError("Cluster IDs must not be missing")
    if len(clusters) < 2:
        raise ValueError("Need at least two independent clusters")
    if n_bootstrap < 1:
        raise ValueError("n_bootstrap must be positive")

    grouped = {
        key: part
        for key, part in frame.groupby(cluster_col)
    }

    def estimate(data, target_col):
        return ips_estimates(
            data[reward_col].to_numpy(),
            data[p0_col].to_numpy(),
            data[target_col].to_numpy(),
        )["ips"]

    observed = estimate(frame, target_a_col) - estimate(frame, target_b_col)
    deltas = []

    for _ in range(n_bootstrap):
        sampled = rng.choice(
            clusters,
            size=len(clusters),
            replace=True,
        )
        boot = pd.concat(
            [grouped[key] for key in sampled],
            ignore_index=True,
        )
        deltas.append(
            estimate(boot, target_a_col)
            - estimate(boot, target_b_col)
        )

    lower, upper = np.quantile(deltas, [0.025, 0.975])

    return {
        "observed_delta": float(observed),
        "ci_95": (float(lower), float(upper)),
        "n_clusters": int(len(clusters)),
        "n_bootstrap": int(n_bootstrap),
    }
~~~

Bootstrap cluster theo đơn vị độc lập như user/session/request cluster/site tùy thiết kế. Mỗi bootstrap replicate phải giữ cấu trúc paired giữa hai target policies. Với cluster rất ít, CI percentile có thể không ổn định.

## 19. Quy trình so sánh ranking policies

1. **Xác định estimand:** click utility, conversion, relevance, satisfaction hay metric khác.
2. **Định nghĩa action:** item-slot, slate, permutation hoặc sequential decision.
3. **Kiểm tra logging schema:** candidate set, eligibility, policy version, exposure và reward.
4. **Tách propensity:** logging action propensity, examination propensity và viewability nếu cần.
5. **Đánh giá log quality:** missing events, duplicates, delayed feedback và fallback.
6. **Kiểm tra assumptions:** consistency, exchangeability, positivity, interference và policy stability.
7. **Thiết kế exploration:** randomized swaps/buckets có guardrails nếu thiếu support.
8. **Ước lượng position model:** PBM hoặc model phù hợp với browsing behavior.
9. **Kiểm tra propensity:** calibration, balance, residuals, overlap và ESS.
10. **Chọn estimator:** DM, IPS, SNIPS hoặc DR theo estimand và assumptions.
11. **Phân tích sensitivity:** clipping, propensity models, groups và support restrictions.
12. **Ước lượng uncertainty:** paired/cluster bootstrap hoặc experiment-based inference.
13. **So sánh theo nhóm:** query, device, modality, class và user cohort.
14. **Báo giới hạn:** unsupported actions, unmeasured confounding và log defects.
15. **Xác nhận bằng online experiment:** khi có thể và khi rủi ro/chi phí cho phép.

### 19.1. Mẫu báo cáo propensity và OPE

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Estimand | ... |
| Unit of action | Item-slot / slate / sequence |
| Logging policy/version | ... |
| Target policy/version | ... |
| Candidate eligibility | ... |
| Impression/viewability definition | ... |
| Reward definition/window | ... |
| Examination model | PBM / cascade / contextual / none |
| Logging propensity source | Randomization / logged / estimated |
| Overlap coverage | ... |
| Propensity calibration | ... |
| Weight percentiles/max | ... |
| Clipping threshold/fraction | ... |
| ESS and sample count | ... |
| IPS/SNIPS/DR estimates | ... |
| Cluster/bootstrap unit | ... |
| Confidence interval | ... |
| Group diagnostics | ... |
| Policy/UI/data versions | ... |
| Unsupported actions | ... |
| Assumptions/limitations | ... |

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi non-click là negative relevance | Gán nhãn sai cho item chưa được xem | Tách unobserved khỏi negative |
| Dùng CTR thô để đo relevance | Position và item quality bị trộn | Randomize hoặc dùng examination model |
| Gọi impression là examination | Ước lượng observation probability sai | Ghi viewability và thừa nhận examination latent |
| Nhầm examination propensity với logging propensity | Dùng sai trọng số OPE | Định nghĩa estimand và action riêng |
| Dùng propensity của từng slot cho slate | Sai joint probability | Log slate propensity hoặc chứng minh factorization |
| Deterministic logs nhưng đánh giá policy rất khác | Thiếu overlap | Exploration hoặc giới hạn target policy |
| Propensity gần zero | Weight cực lớn, variance cao | Kiểm tra support, ESS và sensitivity |
| Clipping rồi không báo | Che bias-variance trade-off | Báo threshold và clipped fraction |
| Ước lượng e_k từ CTR không random | Trộn item quality và position effect | Dùng randomized data hoặc mô hình confounding phù hợp |
| PBM cho mọi giao diện | Sai khi cascade/layout effects mạnh | Kiểm tra residual và chọn click model khác |
| Bỏ qua candidate generation | Không thấy item ngoài candidate set | Đánh giá candidate coverage riêng |
| Log propensity từ code mới | Không khớp policy cũ | Ghi xác suất tại decision time |
| Bỏ qua render failure | Observation rate sai | Tách assignment, render, viewability |
| Bootstrap từng event trong cùng user | CI quá hẹp | Bootstrap theo cluster |
| Dùng OPE như bảo đảm online success | Bỏ qua drift và behavior change | Online validation/guardrails |
| So sánh reward windows khác nhau | Estimand không nhất quán | Khóa reward definition/window |
| Nhân inverse examination và IPS tùy tiện | Double correction | Suy ra joint observation mechanism |
| Không báo unsupported target actions | OPE bị ngoại suy ngoài support | Báo coverage và giới hạn claim |

## 21. Bài tập và tự đối chiếu

### 21.1. Đề bài

1. Vì sao non-click không nhất thiết là negative relevance?
2. Phân biệt impression, viewable exposure và examination.
3. Trong PBM, nếu e1=1, e2=0,5 và relevance rate là 0,2, CTR kỳ vọng ở mỗi vị trí là bao nhiêu?
4. Vì sao CTR thô không đủ để ước lượng examination propensity?
5. Phân biệt logging-policy propensity và examination propensity.
6. Một target policy chọn action với xác suất 0,8, logging policy chọn action đó với xác suất 0,2. Importance weight là bao nhiêu?
7. Vì sao propensity bằng zero làm IPS không xác định?
8. Weight clipping giảm variance bằng cách nào và tạo trade-off gì?
9. ESS nhỏ nói lên điều gì?
10. Nêu các giả định chính của IPS.
11. Khi nào cần joint slate propensity?
12. Vì sao randomization giúp nhận diện position bias?
13. Vì sao PBM có thể sai khi người dùng dừng sau click đầu tiên?
14. Phân biệt IPS, SNIPS và DR.
15. Tại sao examination propensity không thể thay logging propensity?
16. Khi bootstrap log ranking, vì sao cần cluster theo user/session?
17. Nêu ba kiểm tra propensity calibration/overlap.
18. Một deterministic ranker không bao giờ đặt item ngoài top 3 ở vị trí đầu. Có thể đánh giá policy mới luôn đặt item ngoài top 3 lên đầu chỉ từ log này không?
19. Vì sao position correction không sửa candidate generation bias?
20. Đề xuất một thử nghiệm exploration an toàn để ước lượng ảnh hưởng của vị trí.

### 21.2. Tự đối chiếu

1. Item có thể không được nhìn thấy hoặc examination; non-click không cho biết relevance.
2. Impression là sự kiện hệ thống ghi nhận gửi/render; viewable exposure là item nằm trong vùng nhìn thấy theo tiêu chí; examination là người dùng thực sự chú ý, thường không quan sát trực tiếp.
3. Vị trí 1: \(1,0\times0,2=0,20\). Vị trí 2: \(0,5\times0,2=0,10\).
4. Item quality và context mix thường khác nhau theo vị trí; CTR trộn relevance với examination.
5. Logging propensity là xác suất policy chọn action; examination propensity là xác suất user kiểm tra item sau khi được hiển thị ở vị trí.
6. \(0,8/0,2=4\).
7. Không có quan sát từ logging policy cho action đó; mẫu số bằng zero và counterfactual không được support.
8. Giới hạn weight lớn để giảm variance; đổi lại estimator có bias. Cần báo ngưỡng và sensitivity.
9. Một số ít observations có trọng số lớn đang chi phối estimator; thông tin hiệu dụng thấp hơn số dòng log.
10. Consistency, conditional exchangeability/no unmeasured confounding, positivity, propensity đúng, reward logging đúng và interference được xử lý.
11. Khi action/reward được định nghĩa cho cả slate hoặc các slot phụ thuộc nhau và không thể factorize xác suất slot độc lập.
12. Randomization tạo variation về vị trí độc lập với item/context trong phạm vi thiết kế, giúp tách position effect khỏi composition.
13. Click đầu có thể khiến user dừng, nên examination của slot sau phụ thuộc hành vi trước; PBM độc lập không mô tả đúng.
14. IPS dùng importance weights; SNIPS tự chuẩn hóa tổng weights; DR kết hợp reward model với residual correction bằng propensity.
15. Một đại lượng mô tả việc policy chọn action, đại lượng kia mô tả user examination sau exposure; chúng nằm ở các bước khác nhau.
16. Events cùng user/session phụ thuộc; bootstrap từng event coi chúng độc lập và có thể làm CI quá hẹp.
17. So predicted propensity với observed randomized assignment frequency; kiểm tra histogram propensity/weights; kiểm tra overlap và ESS theo group.
18. Không đáng tin nếu target action nằm ngoài support. Cần exploration hoặc giới hạn policy vào action được log hỗ trợ.
19. Candidate generation quyết định item nào có cơ hội được hiển thị; position correction chỉ sửa bias sau khi item đã vào vùng được xét.
20. Chọn một tỷ lệ traffic đủ điều kiện; randomize swap giữa một số vị trí gần nhau hoặc ranking variants an toàn; log exact assignment probability, policy version, candidate set, render/viewability và reward; kiểm tra balance, guardrails và đủ sample support trước khi ước lượng.

## 22. Checklist hiệu chỉnh position bias và OPE

- [ ] Đã định nghĩa estimand và đơn vị action.
- [ ] Đã phân biệt candidate, assignment, impression, viewability, examination và click.
- [ ] Đã tách non-click chưa quan sát khỏi negative feedback.
- [ ] Đã xác định logging-policy propensity và examination propensity riêng.
- [ ] Đã lưu candidate eligibility và policy version tại decision time.
- [ ] Đã ghi đúng marginal/conditional/joint propensity theo action.
- [ ] Đã kiểm tra render failures, duplicate events và delayed feedback.
- [ ] Đã xem xét PBM, Cascade hoặc context-dependent examination phù hợp.
- [ ] Đã kiểm tra assumptions và các nguồn confounding.
- [ ] Đã có overlap/positivity cho target policy.
- [ ] Đã kiểm tra propensity calibration và residual patterns.
- [ ] Đã báo importance-weight distribution, clipping và ESS.
- [ ] Đã chọn IPS/SNIPS/DR theo estimand và assumptions.
- [ ] Đã tránh nhân các propensity weights tùy tiện.
- [ ] Đã xem xét slate interference và sequential browsing.
- [ ] Đã phân tích candidate generation bias riêng.
- [ ] Đã bootstrap theo user/session/request cluster phù hợp.
- [ ] Đã báo metric theo device, query, modality và nhóm quan trọng.
- [ ] Đã thực hiện sensitivity analysis.
- [ ] Đã ghi unsupported actions và giới hạn counterfactual claims.
- [ ] Đã xác nhận kết quả bằng exploration/online experiment khi phù hợp.

**Kết luận:** Log hiển thị ghi nhận hành vi sau một chuỗi chọn candidate, gán vị trí, render, examination và tương tác. Position bias chỉ là một phần của quá trình chọn lọc đó. Muốn hiệu chỉnh đúng, cần xác định rõ đang ước lượng examination propensity hay logging-policy propensity, định nghĩa action ở cấp item-slot hay slate, và kiểm tra consistency, exchangeability, positivity cùng interference. IPS/SNIPS/DR chỉ đáng tin khi propensity và reward được ghi đúng, target policy nằm trong support và cấu trúc phụ thuộc được xử lý. Khi log không có overlap hoặc còn confounding chưa đo, phải giới hạn kết luận và thu thập exploration data thay vì ngoại suy như thể counterfactual đã được quan sát.
