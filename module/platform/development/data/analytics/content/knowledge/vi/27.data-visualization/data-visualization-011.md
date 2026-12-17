# Chú thích sự kiện và đánh dấu phát hiện cần chú ý

## 1. Vì sao biểu đồ cần chú thích, không chỉ cần đường và cột?

Trong công việc **DATA_ANALYTICS**, một biểu đồ tăng trưởng thường được sử dụng để trao đổi với quản lý sản phẩm, kinh doanh và vận hành. Khi tỷ lệ booking confirmed tăng sau một ngày phát hành tính năng, người xem rất dễ nói: “Tính năng mới đã tạo ra mức tăng này.” Thế nhưng trong cùng giai đoạn có thể có chiến dịch marketing, một đợt thay đổi chính sách giá, lỗi ghi nhận hoặc thay đổi cơ cấu người dùng.

**Chú thích sự kiện (event annotation)** đặt một mốc có nguồn gốc rõ ràng ngay cạnh dữ liệu liên quan: ngày phát hành, thay đổi chính sách, chiến dịch, sự cố tracking hoặc giai đoạn dữ liệu chưa hoàn chỉnh. **Đánh dấu phát hiện (finding highlight)** giúp người đọc chú ý đến sự thay đổi, khoảng trống, ngoại lệ, ngưỡng rủi ro hay sự không chắc chắn đã được phân tích.

Hai thao tác này có mục đích khác nhau:

- **Sự kiện:** điều đã xảy ra trong hoạt động hoặc hệ thống, có ngày, phạm vi và nguồn xác minh. Ví dụ: phát hành khối gợi ý ngày 27/04/2026.
- **Phát hiện:** điều mà **dữ liệu và phép tính** cho thấy. Ví dụ: tỷ lệ confirmed hoàn chỉnh tăng từ khoảng 20–21% lên 24–26% ở một số tuần.
- **Giải thích/giả thuyết:** cơ chế có thể dẫn đến phát hiện, cần bằng chứng bổ sung. Ví dụ: gợi ý có thể ảnh hưởng chuyển đổi nhưng chưa chứng minh nhân quả.
- **Quyết định:** hành động được đề xuất sau khi cân nhắc mức độ tin cậy, rủi ro và chi phí.

Một biểu đồ chuyên nghiệp không biến sự kiện thành bằng chứng nhân quả bằng cách đặt hai thứ gần nhau. Nó làm rõ **điều đã biết, điều quan sát được, điều còn nghi vấn** và giúp người đọc biết phải kiểm tra gì tiếp.

Bài học thuộc chương **Trực quan hóa dữ liệu**, kết hợp tư duy phân tích kinh doanh với ví dụ Python/R để khám phá dữ liệu, đối soát KPI và trình bày khuyến nghị có căn cứ. Dữ liệu và các sự kiện trong bài hoàn toàn **giả định để học tập**.

## 2. Kết quả học tập

Sau bài này, bạn có thể:

1. Chọn sự kiện thực sự liên quan tới câu hỏi kinh doanh, kèm ngày, phạm vi, người xác minh và nguồn.
2. Phân biệt **chú thích mốc thời điểm** với **đánh dấu khoảng thời gian** và **đánh dấu điểm dữ liệu**.
3. Tính KPI đúng tử số, mẫu số, grain, độ trưởng thành và tình trạng dữ liệu.
4. Đặt nhãn trên biểu đồ mà không che đường, bóp méo trục hoặc gây quá tải nhận thức.
5. Biểu đạt trạng thái **COMPLETE, INCOMPLETE, PARTIAL** bằng cả hình dạng, nhãn và ghi chú.
6. Viết annotation đúng mức độ bằng chứng, tránh câu khẳng định nhân quả không được nhận diện.
7. Tự dựng biểu đồ và bảng event bằng **pandas/Matplotlib** hoặc **R/ggplot2**.
8. Tạo tiêu chí kiểm tra sự nhất quán giữa dữ liệu, sự kiện, biểu đồ và đoạn kết luận.

## 3. Tư duy ba lớp: dữ liệu, sự kiện, diễn giải

Một báo cáo nên tổ chức ba lớp thông tin:

| Lớp | Ví dụ minh họa | Nguồn chứng cứ | Được phép kết luận |
| --- | --- | --- | --- |
| **Dữ liệu đo lường** | Tuần 04/05 có 300/1.200 user confirmed = 25% | Bảng cohort, metric definition, trạng thái nguồn | Tỷ lệ được quan sát là 25% với dữ liệu hoàn chỉnh |
| **Sự kiện vận hành** | Phát hành giao diện gợi ý từ 27/04 | Release log đã xác minh | Có mốc phát hành tại thời điểm đó |
| **Diễn giải phân tích** | Tỷ lệ tăng sau mốc phát hành | Chuỗi thời gian và phép so sánh | Có tương quan về thời gian; **chưa** chứng minh tác động của release |

Khi có lỗi dữ liệu, lớp đo lường phải được đặt **trước** diễn giải. Một điểm 17% do nguồn confirmed chưa hoàn chỉnh **không được** kể như conversion thật đã giảm xuống 17%.

Một chú thích tốt thường chứa: **điều gì xảy ra**, **khi nào**, **ảnh hưởng tới phạm vi nào**, **dữ liệu có đáng tin để so sánh không**, và **người xem nên đọc điểm đó như thế nào**.

## 4. Hợp đồng dữ liệu cho ví dụ xuyên suốt

Tình huống giả định: nền tảng đặt thuê theo dõi **tỷ lệ người dùng đủ điều kiện có ít nhất một booking confirmed trong vòng bảy ngày** kể từ phiên đủ điều kiện đầu tiên của mỗi tuần.

| Thành phần | Quy ước |
| --- | --- |
| Đơn vị phân tích | **canonical_user_id**, mỗi user nằm trong đúng một cohort tuần của ví dụ |
| Trục X | **Thứ Hai bắt đầu tuần**, theo múi giờ nghiệp vụ đã chuẩn hóa |
| Tử số | Số user trong cohort có **≥1 booking confirmed** đúng cửa sổ 7 ngày |
| Mẫu số | Số **user đủ điều kiện** của cohort tuần, bao gồm người không booking |
| KPI | \(100\times\text{confirmed users}/\text{eligible users}\), đơn vị **%** |
| Kết quả thiếu | Nguồn INCOMPLETE không được coi confirmed hiện có là tổng cuối |
| Cohort chưa đủ trưởng thành | PARTIAL; không dùng rate tạm thời làm kết luận |
| Snapshot/as-of | **17/06/2026**, giả định dùng thống nhất cho số liệu |
| Thời gian theo dõi | Tuần từ **06/04/2026 tới 08/06/2026** |
| Grain sự kiện | Mỗi sự kiện một ID, thời điểm và trạng thái xác minh |
| Phạm vi sự kiện | Chỉ những sự kiện có liên hệ khả dĩ với KPI hoặc tính toàn vẹn nguồn |

**Chú ý maturity:** cohort tuần 01/06 gồm user bắt đầu từ 01/06 đến 07/06, người cuối cùng cần theo dõi tới khoảng **14/06**, nên đủ trưởng thành ở snapshot 17/06. Cohort 08/06 kéo đến 14/06, cần theo dõi tới khoảng **21/06**, nên **chưa** trưởng thành ở snapshot đó. Quy tắc thời gian cần tính chính xác hơn ở hệ thống thực nếu timestamp đến mức giờ/phút, thời gian xử lý và watermark có độ trễ.

Tất cả số đếm tiếp theo là **dữ liệu dựng**, không phải dữ liệu doanh nghiệp thật. Không giả định rằng trong thực tế mọi user không có booking event đều thực sự không booking: chỉ điền 0 khi nguồn đã hoàn chỉnh.

## 5. Bảng dữ liệu 10 tuần với ba loại chất lượng

| Tuần bắt đầu | Eligible users | Confirmed quan sát | Tỷ lệ quan sát | Tình trạng dùng để công bố |
| --- | ---: | ---: | ---: | --- |
| **06/04/2026** | **1.000** | **200** | **20%** | **COMPLETE** |
| **13/04/2026** | **1.200** | **240** | **20%** | **COMPLETE** |
| **20/04/2026** | **1.000** | **210** | **21%** | **COMPLETE** |
| **27/04/2026** | **1.100** | **264** | **24%** | **COMPLETE** |
| **04/05/2026** | **1.200** | **300** | **25%** | **COMPLETE** |
| **11/05/2026** | **1.000** | **170** | **17% tạm tính** | **INCOMPLETE — nguồn confirmed thiếu** |
| **18/05/2026** | **1.000** | **250** | **25%** | **COMPLETE** |
| **25/05/2026** | **1.200** | **312** | **26%** | **COMPLETE** |
| **01/06/2026** | **1.600** | **432** | **27%** | **COMPLETE** |
| **08/06/2026** | **1.500** | **90** | **6% tạm tính** | **PARTIAL — chưa đủ 7 ngày theo dõi** |

Chỉ **8 trong 10 tuần** có thể đưa lên đường KPI **công bố chính**. Hai rate 17% và 6% đều là **observed-to-date**, không được nối như các điểm chính thức.

Ba đặc điểm đáng chú ý:

1. Tỷ lệ trong các tuần hoàn chỉnh trước ngày 27/04 ở mức **20%, 20%, 21%**.
2. Các tuần hoàn chỉnh từ 27/04 về sau lần lượt **24%, 25%, 25%, 26%, 27%**, nhưng không liên tục vì **tuần 11/05 thiếu dữ liệu**.
3. Tuần 01/06 có **1.600 eligible users**, cao hơn tuần 25/05 có **1.200**; vì vậy không được chỉ nhìn **số confirmed tăng 312→432** mà quên mẫu số.

Phát hiện cần tô đậm là **đường KPI có giai đoạn tăng**, **một tuần có lỗ hổng đo lường** và **tuần cuối chưa trưởng thành**; không phải “sản phẩm tạo hiệu quả 7 điểm phần trăm” nếu chưa có nhóm đối chứng hoặc thiết kế nhân quả phù hợp.

## 6. Danh mục sự kiện: dữ kiện phải có nguồn và thời điểm

| ID | Ngày/tuần | Loại | Nội dung đã xác minh trong tình huống giả định | Phạm vi |
| --- | --- | --- | --- | --- |
| **E01** | **27/04/2026** | **PRODUCT_CHANGE** | Khối gợi ý được phát hành cho quần thể đủ điều kiện | Có thể tác động hành vi |
| **E02** | **11/05/2026** | **DATA_ISSUE** | Pipeline ghi nhận confirmed gặp sự cố từ tuần này | **Không thể đọc rate là giá trị cuối** |
| **E03** | **18/05/2026** | **DATA_RECOVERY** | Ghi nhận vận hành ổn định cho cohort mới từ tuần này | **Không có nghĩa backfill tuần 11/05 đã xong** |
| **E04** | **01/06/2026** | **CAMPAIGN** | Một chiến dịch thu hút người dùng bắt đầu | Có thể thay đổi traffic, cơ cấu và conversion |

**08/06/2026 không phải một sự kiện vận hành** trong danh mục: nó là **tuần cohort đang PARTIAL tại as-of 17/06**. Đánh dấu bằng **trạng thái dữ liệu**, không vẽ như một release hoặc incident không có thật.

Mỗi sự kiện ở đây được **giả định đã xác nhận trong tình huống học tập**. Trong công việc thật phải có ít nhất **một nguồn kiểm chứng**: release ticket, chiến dịch marketing, lịch giá, incident record, pipeline run log hoặc issue tracker. Không tự tạo “sự kiện” chỉ vì nhìn thấy một điểm cao/thấp trên biểu đồ.

## 7. Cấu trúc metadata tối thiểu cho một event annotation

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **event_id** | Khóa ổn định tránh lặp | E02 |
| **start_at** | Mốc bắt đầu hoặc thời điểm xảy ra | 2026-05-11 |
| **end_at** | Mốc kết thúc nếu có; phân biệt chưa biết với kết thúc | 2026-05-18, theo phạm vi lỗi mới phát sinh |
| **event_type** | Product, campaign, incident, tracking, policy | DATA_ISSUE |
| **short_label** | Cụm 2–6 từ cho đồ thị | Thiếu ghi nhận |
| **details** | Mô tả đầy đủ không phóng đại | Nguồn confirmed tuần 11/05 chưa COMPLETE |
| **scope** | Market, platform, feature, metric | Confirmed pipeline, cohort 11/05 |
| **source_ref** | Ticket, bản phát hành, log, chủ sở hữu | Incident log giả định của bài học |
| **verification** | CONFIRMED, PROVISIONAL, UNKNOWN | CONFIRMED |
| **owner / updated_at** | Ai duy trì, lúc nào xác minh lại | Data Engineering, ngày cập nhật |

Không phải sự kiện nào cũng có ngày kết thúc: có chiến dịch chạy nhiều ngày, có một lần release tại đúng một thời điểm. **Mốc thời gian** và **khoảng thời gian** đòi cách vẽ khác nhau.

Nếu một event chỉ được xác minh tới mức **“trong tuần 11/05”**, không đặt marker tại **11/05 09:15** như thể biết chính xác thời điểm. Độ chính xác hiển thị không được lớn hơn độ chính xác nguồn.

## 8. Chọn loại đánh dấu phù hợp với ý nghĩa

| Cần truyền đạt | Cách biểu đạt ưu tiên | Tránh |
| --- | --- | --- |
| **Ngày phát hành** | Đường dọc tại ngày, nhãn ngắn | Nối sự kiện với KPI bằng mũi tên hàm ý nhân quả |
| **Chiến dịch kéo dài** | Dải nền nhạt từ ngày bắt đầu đến ngày kết thúc đã biết | Một dấu chấm ở ngày kết thúc và gọi là ngày bắt đầu |
| **Khoảng nguồn bị lỗi** | Dải cảnh báo + đường KPI **bị ngắt** | Nối xuyên qua tuần thiếu như dữ liệu hoàn chỉnh |
| **Điểm KPI vượt ngưỡng** | Điểm nổi bật + nhãn trị số và threshold | Chỉ dùng màu đỏ không có số hay giải thích |
| **Tuần chưa trưởng thành** | Marker rỗng hoặc ký hiệu riêng, ghi PARTIAL | Dùng đường/cột chính thức cho observed-to-date |
| **Mức tham chiếu** | Đường ngang có đơn vị và nguồn | Vẽ một mức tùy ý không giải thích |
| **Khoảng tin cậy** | Error bars hoặc ribbon, ghi mức CI và phương pháp | Gọi một dải tô tùy ý là CI |
| **Bước ngoặt mô tả** | Callout “tỷ lệ quan sát tăng”, có cửa sổ so sánh | “Do release nên tăng” khi không có nhận diện |

Một biểu đồ có thể có **đường dữ liệu**, **dải chất lượng**, **mốc sự kiện** và **1–2 chú thích phát hiện quan trọng**. Không phải mọi user action hay release ticket đều cần xuất hiện.

## 9. Thời gian trên trục X: cần chuẩn hóa trước khi vẽ

Sự kiện nghiệp vụ thường có timestamp tới phút, còn metric có grain theo **tuần**. Khi đổi sang tuần, cần quy ước:

1. Múi giờ nghiệp vụ duy nhất cho cả cohort và sự kiện.
2. Tuần bắt đầu ngày nào — ví dụ **Thứ Hai**.
3. Sự kiện ngày giữa tuần thuộc **tuần nào**, nhưng không biến ngày đó thành ngày đầu tuần nếu nguồn ghi chính xác ngày khác.
4. Sự kiện là **một mốc** hay **một khoảng**; nếu kéo dài, không chỉ gắn một đường dọc rồi gọi tuần sau là không bị ảnh hưởng.
5. So sánh theo tuần có thể bị hòa trộn **người tiếp xúc trước và sau mốc release trong cùng tuần**.
6. Khi metric có độ trễ bảy ngày, phải căn theo **t0 của user**, không theo ngày chart được mở.

Trong ví dụ, các sự kiện đều trùng ngày Thứ Hai bắt đầu tuần nên vẽ marker dễ. Trong dữ liệu thực, **release lúc giữa tuần** cần ghi thêm giờ/ngày cụ thể và cân nhắc chỉ số exposure-level hoặc phân tích theo ngày.

## 10. Chú thích sự kiện không phải chứng cứ nhân quả

Quan sát:

- Trước 27/04: các tuần COMPLETE có **20–21%**.
- Từ 27/04 về sau: các tuần COMPLETE có **24–27%**.
- Đến 01/06 có thêm chiến dịch, lượng eligible users tăng.

Đó là **mô tả theo thời gian**. Nếu muốn tuyên bố release gây tăng conversion, cần các điều kiện nhận diện thích hợp: randomization thật của experiment, control group, DiD có giả định parallel trends, interrupted time series có xử lý yếu tố đồng thời hoặc thiết kế khác.

**Hai cách viết cần phân biệt:**

| Chú thích quá mức | Chú thích có căn cứ |
| --- | --- |
| “Gợi ý giúp conversion tăng 4 đpt” | “Tuần phát hành ghi nhận 24%, so với 21% tuần trước; **chưa quy kết nguyên nhân**” |
| “Chiến dịch làm booking tăng 120” | “Sau mốc chiến dịch: confirmed 312→432, eligible 1.200→1.600; cần xét **mẫu số và cơ cấu**” |
| “Lỗi pipeline khiến conversion giảm xuống 17%” | “Tuần 11/05 chỉ mới ghi nhận 17%, **nguồn INCOMPLETE**; không so trực tiếp” |
| “Sản phẩm sụt mạnh còn 6%” | “Tuần 08/06 quan sát tạm 6%, **cohort chưa đủ bảy ngày**; không diễn giải như KPI cuối” |

Một annotation nên tránh từ “chứng minh”, “gây ra”, “nhờ”, “dẫn đến” nếu chưa có thiết kế nhận diện. Có thể dùng “trùng thời điểm”, “quan sát”, “cùng kỳ”, “giả thuyết cần kiểm tra”.

## 11. Tính gộp KPI đúng trọng số trước khi ghi callout

KPI tính theo user. Vì vậy khi gộp nhiều tuần, **tổng số confirmed chia tổng số eligible**, không lấy trung bình tỷ lệ tuần một cách tùy tiện nếu mẫu số khác nhau.

**Ba tuần COMPLETE trước release** (06/04, 13/04, 20/04):

\[
\text{Eligible}_{pre}=1.000+1.200+1.000=\mathbf{3.200},
\]

\[
\text{Confirmed}_{pre}=200+240+210=\mathbf{650},
\]

\[
\text{Rate}_{pre}=\frac{650}{3.200}
=\boxed{20,3125\%}.
\]

**Năm tuần COMPLETE từ 27/04 tới 01/06**, loại riêng 11/05 vì chưa COMPLETE:

\[
\text{Eligible}_{post}=1.100+1.200+1.000+1.200+1.600=\mathbf{6.100},
\]

\[
\text{Confirmed}_{post}=264+300+250+312+432=\mathbf{1.558},
\]

\[
\text{Rate}_{post}=\frac{1.558}{6.100}
\approx\boxed{25,54\%}.
\]

Chênh lệch mô tả:

\[
\frac{1.558}{6.100}-\frac{650}{3.200}
\approx\boxed{+5,23\ \text{điểm phần trăm}}.
\]

**Giới hạn:** “post” trong phép gộp không bao gồm tuần nguồn thiếu, và trong post có cả **release, giai đoạn phục hồi tracking và chiến dịch marketing**. Hai cửa sổ cũng khác độ dài, volume và cơ cấu. Vì vậy +5,23 đpt là **chênh lệch quan sát mô tả của các tuần có dữ liệu COMPLETE**, **không là causal effect của release**.

Ghi số lẻ vừa đủ: với chart kinh doanh có thể viết **20,3% vs 25,5%, chênh +5,2 đpt**, nhưng luôn giữ kết quả đầy đủ trong bảng kỹ thuật.

## 12. Dùng số liệu để chọn phát hiện nào xứng đáng được đánh dấu

Đừng đánh dấu mọi đỉnh, mọi đáy. Một phát hiện đáng chú ý thường có ít nhất một lý do:

- **Quyết định:** ảnh hưởng tới go/no-go, phân bổ ngân sách, ngưỡng guardrail.
- **Rủi ro chất lượng:** source INCOMPLETE, tracking incident, maturity chưa đủ.
- **Bất thường thống kê hoặc vận hành:** đột biến so baseline có mô tả rõ; cần kiểm tra seasonality và noise.
- **Thay đổi cơ chế:** release, pricing, routing, campaign, policy.
- **Đổi cấu trúc mẫu:** mẫu số hoặc tỷ lệ App/Web thay đổi.
- **Bất định:** cỡ mẫu nhỏ, CI rộng, số sự kiện hiếm.

**Ưu tiên chất lượng dữ liệu cao hơn drama:** nếu một điểm có dữ liệu thiếu và nhìn rất thấp, nó cần được đánh dấu **không so sánh được**, không biến thành “đáy lịch sử”.

Đề xuất ưu tiên cho ví dụ:

1. **E02 + tuần 11/05 INCOMPLETE:** cảnh báo quan trọng nhất về độ tin cậy.
2. **E01 release:** bối cảnh thay đổi sản phẩm.
3. **E04 campaign + thay đổi volume:** bối cảnh khác có thể cùng ảnh hưởng KPI.
4. **08/06 PARTIAL:** chỉ ra dữ liệu chưa trưởng thành.
5. **E03 recovery:** tách khôi phục pipeline cho tuần mới khỏi backfill tuần cũ.

## 13. Tầng nhấn mạnh thị giác: không để nhãn che dữ liệu

Thứ bậc khuyên dùng:

1. **Dữ liệu chuẩn:** đường liên tục vừa phải và marker có nhãn rõ.
2. **Dữ liệu không đủ chất lượng:** **không nối chung**; dùng marker rỗng, biểu tượng hoặc khoảng trống và giải thích.
3. **Sự kiện:** đường dọc mảnh hoặc dải nền nhạt, đặt dưới đường KPI.
4. **Phát hiện quan trọng:** một callout ngắn, chỉ tới đúng điểm hoặc vùng dữ liệu.
5. **Chi tiết dài:** đặt trong caption, footnote hoặc bảng sự kiện cạnh chart.

Không dùng màu làm kênh truyền tải **duy nhất**. Ví dụ “DATA_ISSUE” cần chữ “Nguồn chưa đầy đủ”, kiểu marker khác và một chú giải; người không phân biệt màu vẫn phải đọc được.

Khi các event sát nhau, có thể:

- Đẩy nhãn sang **các làn/track** khác nhau.
- Dùng nhãn E01–E04 trên chart và một **bảng chú giải** ngay bên cạnh.
- Chỉ đưa một số sự kiện quan trọng lên biểu đồ chính, giữ lịch đầy đủ trong phụ lục.
- Chia biểu đồ thành hai panel: KPI phía trên, event timeline phía dưới.

Đừng xoay mười nhãn 90° phủ kín plot chỉ vì code có thể làm được.

## 14. Chọn trục Y, trục X và ngưỡng tham chiếu trung thực

**Với line chart tỷ lệ:** trục Y có thể không bắt đầu bằng 0 nếu muốn đọc biến động nhỏ, nhưng cần nói rõ phạm vi và tránh khuếch đại cảm giác tăng/giảm. Khi chart được dùng để so độ lớn của các cột, **bar chart thường nên có baseline 0**.

**Với tỷ lệ confirmed:** hiển thị nhãn đơn vị **%** chứ không phải “0,25” không giải thích. Khi nói mức tăng từ 20% lên 25%, đó là **+5 điểm phần trăm**, không phải “tăng 5%” theo nghĩa tương đối. Tăng tương đối là \(5/20=25\%\).

**Với count:** một tăng từ 312 lên 432 confirmed đồng thời 1.200→1.600 eligible; cần hiển thị **rate và volume** nếu người xem sẽ dùng chart để quyết định, chứ không chỉ một đường count.

**Với ngưỡng:** chỉ vẽ đường 25% nếu đó là **mục tiêu đã chốt**, có nguồn nghiệp vụ; không tự đặt 25% sau khi nhìn data rồi gọi là benchmark. Đường benchmark phải có đơn vị và nhãn khác event line.

## 15. Không kết nối hai điểm cách nhau bởi lỗ hổng dữ liệu

Tuần 04/05 có KPI 25% và tuần 18/05 có KPI 25%, nhưng tuần 11/05 **INCOMPLETE**. Nếu thư viện đồ họa tự nối 04/05→18/05 thành đường ngang, người xem có thể tưởng quá trình ổn định liên tục. Ta **không có đủ số liệu để khẳng định điều đó**.

Cách đúng:

- Tạo giá trị **NA/NaN** cho KPI chính tại tuần 11/05 và 08/06.
- Dùng **đường bị ngắt**, không tự điền bằng nội suy mà không ghi rõ.
- Nếu muốn thể hiện observed-to-date, đặt **marker rỗng hoặc dấu × riêng**, ghi trạng thái INCOMPLETE/PARTIAL.
- Với incident kéo dài, tô vùng thời gian tương ứng **màu nhạt** và thêm caption.
- Nói rõ tuần 18/05 COMPLETE không đồng nghĩa **tuần 11/05 đã backfill**.

Một đường nối qua khoảng trống chỉ hợp lý khi người đọc biết đó là **đường nội suy hoặc xu hướng mô hình**, phân biệt khỏi quan sát thật.

## 16. Python — tạo dữ liệu, tính tỷ lệ và kiểm tra quality gate

Đoạn mã này **tự chứa dữ liệu bài học**, có thể chạy khi người học chuẩn bị Python với pandas và NumPy. Không đọc file bên ngoài, không giả định API hay hệ thống doanh nghiệp. Mã trong bài **chưa được thực thi trong bước biên soạn**.

~~~python
import numpy as np
import pandas as pd

weeks = pd.to_datetime([
    "2026-04-06", "2026-04-13", "2026-04-20",
    "2026-04-27", "2026-05-04", "2026-05-11",
    "2026-05-18", "2026-05-25", "2026-06-01",
    "2026-06-08",
])
as_of = pd.Timestamp("2026-06-17")

df = pd.DataFrame({
    "week_start": weeks,
    "eligible_users": [
        1000, 1200, 1000, 1100, 1200,
        1000, 1000, 1200, 1600, 1500,
    ],
    "confirmed_observed": [
        200, 240, 210, 264, 300,
        170, 250, 312, 432, 90,
    ],
    "source_status": [
        "COMPLETE", "COMPLETE", "COMPLETE",
        "COMPLETE", "COMPLETE", "INCOMPLETE",
        "COMPLETE", "COMPLETE", "COMPLETE",
        "PARTIAL",
    ],
}).sort_values("week_start").reset_index(drop=True)

# Một cohort tuần gồm Thứ Hai tới Chủ Nhật.
# Người cuối tuần cần thêm 7 ngày follow-up.
df["cohort_end"] = df["week_start"] + pd.Timedelta(days=6)
df["mature_after"] = df["cohort_end"] + pd.Timedelta(days=7)
df["matured"] = df["mature_after"] <= as_of
df["rate_pct_observed"] = (
    100 * df["confirmed_observed"] / df["eligible_users"]
)
df["publishable"] = (
    df["matured"] & df["source_status"].eq("COMPLETE")
)
df["rate_pct_final"] = df["rate_pct_observed"].where(
    df["publishable"], np.nan
)

# Bắt lỗi grain, denominator và nhất quán nguồn.
assert len(df) == 10
assert df["week_start"].is_unique
assert df["week_start"].is_monotonic_increasing
assert df["eligible_users"].gt(0).all()
assert df["confirmed_observed"].ge(0).all()
assert (
    df["confirmed_observed"] <= df["eligible_users"]
).all()
assert set(df["source_status"]) == {
    "COMPLETE", "INCOMPLETE", "PARTIAL"
}
assert int(df["publishable"].sum()) == 8
assert df.loc[~df["publishable"], "week_start"].dt.strftime(
    "%Y-%m-%d"
).tolist() == ["2026-05-11", "2026-06-08"]
assert np.allclose(
    df["rate_pct_observed"].to_numpy(),
    [20, 20, 21, 24, 25, 17, 25, 26, 27, 6],
)
assert df["rate_pct_final"].isna().sum() == 2

print(df[[
    "week_start", "eligible_users", "confirmed_observed",
    "source_status", "matured", "publishable",
    "rate_pct_observed", "rate_pct_final",
]].to_string(index=False))
~~~

**Giải thích:** cột observed chỉ là giá trị được ghi nhận đến thời điểm snapshot. Cột **rate_pct_final** mới được dùng làm đường KPI chính. Một tỷ lệ observed 17% hoặc 6% không trở thành **0%**, và cũng không được tự động backfill bằng giá trị tuần lân cận.

Trong hệ thống thật cần bổ sung các gate: distinct user, booking confirmed đã deduplicate, cùng logic ghi nhận refund/hoàn tiền, timestamp hợp lệ, nguồn hoàn chỉnh theo user/cohort và lịch chốt. Đây là ví dụ đã tổng hợp sẵn nên các gate cấp event được nêu là yêu cầu, **không thể xác minh bằng bảng 10 dòng**.

## 17. Python — event registry có thời điểm và loại

Tách sự kiện khỏi bảng KPI để dễ cập nhật và tránh gắn “giải thích” vào chính con số:

~~~python
import pandas as pd

events = pd.DataFrame([
    {
        "event_id": "E01",
        "event_date": "2026-04-27",
        "event_type": "PRODUCT_CHANGE",
        "label": "Phát hành gợi ý",
        "scope": "Eligible users",
        "verification": "CONFIRMED",
    },
    {
        "event_id": "E02",
        "event_date": "2026-05-11",
        "event_type": "DATA_ISSUE",
        "label": "Nguồn chưa đầy đủ",
        "scope": "Confirmed, cohort 11/05",
        "verification": "CONFIRMED",
    },
    {
        "event_id": "E03",
        "event_date": "2026-05-18",
        "event_type": "DATA_RECOVERY",
        "label": "Pipeline ổn định",
        "scope": "Cohort mới; 11/05 chưa backfill",
        "verification": "CONFIRMED",
    },
    {
        "event_id": "E04",
        "event_date": "2026-06-01",
        "event_type": "CAMPAIGN",
        "label": "Chiến dịch bắt đầu",
        "scope": "Traffic và thành phần khách",
        "verification": "CONFIRMED",
    },
])
events["event_date"] = pd.to_datetime(events["event_date"])
events = events.sort_values("event_date").reset_index(drop=True)

assert events["event_id"].is_unique
assert len(events) == 4
assert events["event_date"].notna().all()
assert events["event_date"].between(
    df["week_start"].min(), df["week_start"].max()
).all()
assert events["verification"].eq("CONFIRMED").all()
assert events.loc[
    events["event_type"].eq("DATA_RECOVERY"), "scope"
].iloc[0].startswith("Cohort mới")

print(events)
~~~

Ở đây **CONFIRMED chỉ là xác nhận sự kiện đã xảy ra trong tình huống giả định**, không xác nhận sự kiện đó gây thay đổi KPI. Trong dự án thật, một event registry nên có **source_ref, owner, verified_at và trạng thái thay đổi**, rồi kiểm tra link trước khi công bố.

## 18. Python — vẽ biểu đồ chính với đường ngắt và chú thích

Code tiếp nối **df** và **events** ở hai mục trước. Nó trình bày:

- Đường liên tục chỉ qua các tuần có dữ liệu publishable.
- **Đường ngắt** tại 11/05 và 08/06.
- Marker rỗng cho observed-to-date không thể dùng làm KPI cuối.
- Đường dọc sự kiện và vùng cảnh báo.
- Chữ **không quy kết nhân quả**.

~~~python
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

fig, ax = plt.subplots(figsize=(12, 5.5))
ax.set_axisbelow(True)

# NaN làm Matplotlib ngắt đường đúng ở tuần không hợp lệ.
ax.plot(
    df["week_start"], df["rate_pct_final"],
    marker="o", linewidth=2.2, markersize=6,
    color="#245D85", label="KPI hoàn chỉnh",
)

# Hiển thị số quan sát tạm với marker rỗng,
# nhưng KHÔNG nối chúng vào đường KPI chính.
pending = df.loc[~df["publishable"]]
ax.scatter(
    pending["week_start"], pending["rate_pct_observed"],
    facecolors="none", edgecolors="#8C4A21",
    s=90, linewidth=1.8, marker="o",
    label="Tạm tính, không so sánh", zorder=4,
)

# Sự cố nguồn ảnh hưởng tuần 11/05.
ax.axvspan(
    pd.Timestamp("2026-05-11"),
    pd.Timestamp("2026-05-18"),
    color="#E7D5C1", alpha=0.42,
    label="Cohort có nguồn thiếu", zorder=0,
)

styles = {
    "PRODUCT_CHANGE": ("#3F697F", "--"),
    "DATA_ISSUE": ("#8C4A21", ":"),
    "DATA_RECOVERY": ("#7C6A8A", ":"),
    "CAMPAIGN": ("#567652", "--"),
}
for event in events.itertuples(index=False):
    color, pattern = styles[event.event_type]
    ax.axvline(
        event.event_date, color=color,
        linestyle=pattern, alpha=0.7,
        linewidth=1.2, zorder=1,
    )

# Hai nhãn phát hiện để không che đồ thị.
ax.annotate(
    "E01: phát hành\nkhông suy nhân quả",
    xy=(pd.Timestamp("2026-04-27"), 24),
    xytext=(-76, 36), textcoords="offset points",
    arrowprops={"arrowstyle": "-", "color": "#3F697F"},
    fontsize=9,
)
ax.annotate(
    "E02: nguồn thiếu\nkhông so trực tiếp",
    xy=(pd.Timestamp("2026-05-11"), 17),
    xytext=(-30, 40), textcoords="offset points",
    arrowprops={"arrowstyle": "-", "color": "#8C4A21"},
    fontsize=9,
)
ax.annotate(
    "E04: chiến dịch\ncùng thời điểm",
    xy=(pd.Timestamp("2026-06-01"), 27),
    xytext=(-30, -63), textcoords="offset points",
    arrowprops={"arrowstyle": "-", "color": "#567652"},
    fontsize=9,
)

ax.set_title("Booking confirmed trong 7 ngày theo tuần cohort")
ax.set_ylabel("Người dùng confirmed / eligible (%)")
ax.set_xlabel("Tuần bắt đầu (2026)")
ax.set_ylim(0, 34)
ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
ax.tick_params(axis="x", rotation=40)
ax.grid(axis="y", alpha=0.2)
ax.legend(loc="upper left", ncol=2, fontsize=8)
fig.tight_layout()
plt.show()
~~~

**Cách đọc:** sự kiện **E03 ngày 18/05** được thể hiện bằng đường dọc nhưng không có callout riêng để tránh chồng nhãn. Bảng event ngay cạnh biểu đồ sẽ giải thích E03: chỉ khôi phục hệ thống cho cohort mới, **chưa** xác nhận backfill nguồn 11/05.

Những nhãn gắn ở trục số liệu có thể cần điều chỉnh vị trí nếu xuất đồ thị với kích thước khác; **không được xóa phần cảnh báo chỉ để bố cục gọn hơn**. Có thể thay bằng legend E01–E04 và một bảng ngắn nếu chart hẹp.

## 19. Python — tạo bảng callout có căn cứ theo phép tính

Đoạn mã sau tính gộp từ những tuần **publishable**, không tính trung bình tỷ lệ theo tuần khi denominator khác nhau:

~~~python
import numpy as np
import pandas as pd

pre = df.loc[
    df["publishable"]
    & (df["week_start"] < pd.Timestamp("2026-04-27"))
].copy()
post = df.loc[
    df["publishable"]
    & (df["week_start"] >= pd.Timestamp("2026-04-27"))
].copy()

def pooled_user_rate(frame):
    if frame.empty:
        raise ValueError("Không có tuần hợp lệ.")
    return (
        frame["confirmed_observed"].sum()
        / frame["eligible_users"].sum()
    )

pre_rate = pooled_user_rate(pre)
post_rate = pooled_user_rate(post)
diff_pp = 100 * (post_rate - pre_rate)

assert len(pre) == 3
assert len(post) == 5
assert pre["eligible_users"].sum() == 3200
assert pre["confirmed_observed"].sum() == 650
assert post["eligible_users"].sum() == 6100
assert post["confirmed_observed"].sum() == 1558
assert np.isclose(pre_rate, 650 / 3200)
assert np.isclose(post_rate, 1558 / 6100)
assert np.isclose(diff_pp, 5.228483606557377)

caption = (
    f"Tuần COMPLETE: trước release {100*pre_rate:.1f}%; "
    f"sau mốc {100*post_rate:.1f}%; "
    f"chênh mô tả {diff_pp:+.1f} đpt. "
    "Không suy ra causal effect vì thiếu thiết kế đối chứng "
    "và có thay đổi đồng thời."
)
print(caption)
~~~

**Chênh theo cửa sổ ≠ tác động từ sự kiện.** Cửa sổ post có chiến dịch, thay đổi traffic và tuần lỗi bị loại khỏi phép gộp. Một đoạn caption kỹ thuật cần nói rõ điều đó.

## 20. Python — kiểm tra tự động trước khi xuất bản biểu đồ

Thêm một lớp QA riêng cho annotation giúp tránh việc thay đổi dữ liệu nhưng quên cập nhật nhãn:

~~~python
import pandas as pd
import numpy as np

def check_chart_contract(data, event_table, snapshot_date):
    problems = []
    if data["week_start"].duplicated().any():
        problems.append("Trùng tuần: grain sai.")
    if (data["eligible_users"] <= 0).any():
        problems.append("Có denominator không dương.")
    if (
        data["confirmed_observed"] >
        data["eligible_users"]
    ).any():
        problems.append("Confirmed vượt eligible.")
    if event_table["event_id"].duplicated().any():
        problems.append("Trùng event_id.")
    if event_table["event_date"].isna().any():
        problems.append("Có event không có ngày.")

    expected_matured = (
        data["week_start"] + pd.Timedelta(days=13)
        <= snapshot_date
    )
    if not data["matured"].equals(expected_matured):
        problems.append("Maturity không khớp as-of.")
    expected_publishable = (
        expected_matured & data["source_status"].eq("COMPLETE")
    )
    if not data["publishable"].equals(expected_publishable):
        problems.append("Publishable gate không nhất quán.")
    if data.loc[
        ~data["publishable"], "rate_pct_final"
    ].notna().any():
        problems.append("Đã nối giá trị không đủ chất lượng vào KPI.")
    if data.loc[
        data["publishable"], "rate_pct_final"
    ].isna().any():
        problems.append("Thiếu giá trị KPI hoàn chỉnh.")
    return problems

issues = check_chart_contract(df, events, as_of)
assert issues == [], issues
print("Chart annotation QA: PASS")
~~~

Đây chỉ là gate kỹ thuật trên bảng demo; chưa kiểm tra tính **chính xác sự kiện ngoài đời**, nguồn data warehouse, ngữ nghĩa chính sách hoặc độ chính xác của kết luận nhân quả. Trong công việc thật, người phụ trách nghiệp vụ phải xác nhận **event registry** trước khi xuất bản.

## 21. R — dựng lại dữ liệu và biểu đồ với ggplot2

Khối R sau **tự chứa dữ liệu cùng nghĩa**, độc lập với session Python, dùng **base R + ggplot2**. R dùng Date và ngưỡng maturity tuần bắt đầu +13 ngày, tương đương tuần kết thúc +7 ngày trong ví dụ:

~~~r
library(ggplot2)

d <- data.frame(
  week_start = as.Date(c(
    "2026-04-06", "2026-04-13", "2026-04-20",
    "2026-04-27", "2026-05-04", "2026-05-11",
    "2026-05-18", "2026-05-25", "2026-06-01",
    "2026-06-08"
  )),
  eligible_users = c(
    1000, 1200, 1000, 1100, 1200,
    1000, 1000, 1200, 1600, 1500
  ),
  confirmed_observed = c(
    200, 240, 210, 264, 300,
    170, 250, 312, 432, 90
  ),
  source_status = c(
    "COMPLETE", "COMPLETE", "COMPLETE",
    "COMPLETE", "COMPLETE", "INCOMPLETE",
    "COMPLETE", "COMPLETE", "COMPLETE", "PARTIAL"
  )
)
as_of <- as.Date("2026-06-17")
d$matured <- d$week_start + 13 <= as_of
d$publishable <- d$matured & d$source_status == "COMPLETE"
d$rate_pct <- 100 * d$confirmed_observed / d$eligible_users

# Tách đoạn tại tuần không publishable; không nối qua lỗ hổng.
d$segment <- cumsum(!d$publishable)
stopifnot(
  nrow(d) == 10,
  sum(d$publishable) == 8,
  all(d$rate_pct == c(20,20,21,24,25,17,25,26,27,6))
)

ev <- data.frame(
  event_id = c("E01", "E02", "E03", "E04"),
  event_date = as.Date(c(
    "2026-04-27", "2026-05-11",
    "2026-05-18", "2026-06-01"
  )),
  label = c(
    "Release", "Nguon chua day du",
    "Khoi phuc", "Campaign"
  )
)

p <- ggplot(d, aes(x = week_start)) +
  geom_rect(
    inherit.aes = FALSE,
    aes(
      xmin = as.Date("2026-05-11"),
      xmax = as.Date("2026-05-18"),
      ymin = -Inf, ymax = Inf
    ),
    fill = "grey80", alpha = 0.35
  ) +
  geom_vline(
    data = ev, inherit.aes = FALSE,
    aes(xintercept = as.numeric(event_date)),
    linetype = "dashed", color = "grey45"
  ) +
  geom_line(
    data = subset(d, publishable),
    aes(y = rate_pct, group = segment),
    linewidth = 1.1, color = "#245D85"
  ) +
  geom_point(
    data = subset(d, publishable),
    aes(y = rate_pct),
    size = 2.4, color = "#245D85"
  ) +
  geom_point(
    data = subset(d, !publishable),
    aes(y = rate_pct),
    shape = 1, size = 3, stroke = 1.2, color = "#8C4A21"
  ) +
  scale_x_date(date_breaks = "1 week", date_labels = "%d/%m") +
  coord_cartesian(ylim = c(0, 34)) +
  labs(
    title = "Booking confirmed trong 7 ngay - cohort tuan",
    subtitle = "Cham rong: INCOMPLETE/PARTIAL, khong duoc noi vao KPI",
    x = "Tuan bat dau (2026)", y = "Ty le confirmed (%)",
    caption = "Du lieu gia dinh, as-of 17/06/2026. "
  ) +
  theme_minimal(base_size = 11) +
  theme(axis.text.x = element_text(angle = 45, hjust = 1))

print(p)

pre <- subset(d, publishable & week_start < as.Date("2026-04-27"))
post <- subset(d, publishable & week_start >= as.Date("2026-04-27"))
pre_rate <- sum(pre$confirmed_observed) / sum(pre$eligible_users)
post_rate <- sum(post$confirmed_observed) / sum(post$eligible_users)
stopifnot(
  sum(pre$eligible_users) == 3200,
  sum(post$eligible_users) == 6100,
  abs((post_rate-pre_rate)*100 - 5.228483606557377) < 1e-8
)
print(c(pre_pct = 100 * pre_rate,
        post_pct = 100 * post_rate,
        descriptive_diff_pp = 100 * (post_rate - pre_rate)))
~~~

**Lưu ý:** phần R đã thể hiện sự kiện bằng **đường dọc**, nhưng bảng **ev** nên được trình bày cạnh hình hoặc chuyển thành nhãn E01–E04. Việc đánh dấu không đủ chất lượng bằng **vòng tròn rỗng** và không nối qua khoảng trống là quan trọng hơn việc làm đồ thị nhiều màu.

## 22. Khi một event là khoảng thời gian thay vì một mốc

Giả sử chiến dịch thực sự diễn ra từ ngày 01/06 đến 07/06; một đường dọc ngày 01/06 chỉ mô tả **ngày khởi động**. Nếu mục tiêu so tác động trong giai đoạn chiến dịch, hãy vẽ **dải thời gian**:

\[
\text{Campaign window}=[\text{01/06/2026};\ \text{07/06/2026}].
\]

Quy tắc:

- Đầu và cuối dải lấy từ **lịch chạy được xác minh**, không từ thời điểm conversion tăng/giảm.
- Nếu chiến dịch chạy theo giờ, cân nhắc grain theo ngày/giờ hoặc event-level.
- Nếu có hai sự kiện chồng lấn, dùng nhiều track hoặc chú giải để người xem thấy cả hai.
- Sự cố được phát hiện ngày 11/05 không nhất thiết bắt đầu chính xác 00:00 hôm đó; nhãn **theo tuần** là cách biểu đạt phù hợp với nguồn giả định.
- Không mở rộng dải tới ngày hiện tại chỉ vì chưa xác nhận ngày kết thúc; ghi **“đang diễn ra / chưa xác minh ngày kết thúc”** nếu đúng.

Một dải nền quá đậm có thể che đường KPI hoặc tạo cảm giác cả vùng đã được chứng minh chịu tác động. Dùng alpha nhỏ và caption.

## 23. Phân biệt annotation sự kiện với cảnh báo dữ liệu

Hai loại chú thích có quy trình xác nhận khác nhau:

**Sự kiện nghiệp vụ:** release, campaign, thay đổi giá, chính sách, điều chỉnh thuật toán. Cần owner nghiệp vụ xác nhận **mốc, phạm vi và rollout thực tế**.

**Cảnh báo chất lượng dữ liệu:** thiếu source, sai schema, lag, data duplication, metric chưa trưởng thành. Cần data owner xác nhận **cohort nào bị ảnh hưởng**, tỷ lệ thiếu, kế hoạch backfill và as-of.

Trong ví dụ, E02 **DATA_ISSUE** cùng tồn tại với một giá trị 17% observed-to-date. Việc ghi “giảm 17%” là không đúng: 17% là **mức tỷ lệ tạm**, không phải giảm **17% so baseline**, cũng không phải KPI cuối. Chú thích đúng là **“Tuần 11/05 thiếu confirmed; chưa kết luận biến động”**.

**E03 DATA_RECOVERY** chỉ xác nhận rằng ghi nhận hoạt động lại cho cohort mới. Nếu tuần 11/05 chưa backfill, vẫn để điểm đó thiếu trên đường chính dù các tuần sau đã COMPLETE.

## 24. Chú thích một phát hiện cần có cửa sổ và phép so sánh rõ

Một callout tốt trả lời:

1. **Đại lượng nào?** confirmed per eligible user, không phải số booking event.
2. **Khoảng thời gian nào?** 3 tuần pre, 5 tuần post đủ nguồn.
3. **Phép tính nào?** tổng tử số/tổng mẫu số, có loại tuần không publishable.
4. **Mức thay đổi?** 20,31%→25,54%, +5,23 điểm phần trăm mô tả.
5. **Các cảnh báo nào?** không có counterfactual; campaign và incident cùng giai đoạn; volume/cơ cấu đổi.
6. **Người xem cần làm gì?** kiểm tra effect trong thử nghiệm có control hoặc dùng thiết kế nhận diện phù hợp; xử lý nguồn 11/05.

Ví dụ nhãn ngắn trên hình:

> “Các tuần COMPLETE sau 27/04 có tỷ lệ cao hơn giai đoạn trước; **mô tả, chưa quy kết release**.”

Ví dụ ghi chú dài dưới hình:

> “Rate gộp trước mốc 27/04 là 650/3.200 = 20,31%. Rate gộp các tuần COMPLETE từ 27/04 tới 01/06 là 1.558/6.100 = 25,54%, chênh +5,23 đpt. Tuần 11/05 bị loại vì nguồn chưa đủ và tuần 08/06 chưa đủ follow-up. Trong post còn có chiến dịch marketing, nên kết quả không xác nhận tác động nhân quả của release.”

## 25. Tránh selection bias trong những điểm được tô đậm

Nhà phân tích có thể vô thức chỉ đánh dấu những mốc có câu chuyện hay:

- Chọn tuần tăng nhất mà bỏ tuần giảm.
- Ghi release khi KPI tăng nhưng không ghi campaign cùng kỳ.
- Xóa marker nguồn thiếu mà vẫn kể câu chuyện “ổn định”.
- Chỉ vẽ market có hiệu quả tốt sau khi đã nhìn kết quả.
- Tự chỉnh cửa sổ so sánh để uplift lớn.

Hậu quả là **narrative cherry-picking**: biểu đồ vẫn sử dụng số liệu đúng nhưng người đọc nhận một bức tranh không đầy đủ.

Cách phòng ngừa:

1. Xác định **nguyên tắc chọn event** trước khi quan sát mọi nhánh của kết quả.
2. Lưu toàn bộ event catalogue, có trạng thái đưa lên/không đưa lên chart và lý do.
3. Có một **lớp cảnh báo dữ liệu bắt buộc**, không ẩn vì bất tiện.
4. Chọn mốc và cửa sổ theo **nghiệp vụ**, không theo ngày làm hiệu ứng đẹp nhất.
5. Nếu biểu đồ chỉ hiển thị top-3 event, chỉ rõ bản đầy đủ ở bảng phụ.

## 26. Chú thích mức độ chắc chắn và tính thống kê

Một chart có thể có một điểm tăng rõ ràng nhưng không đủ để nói “tăng có ý nghĩa thống kê”. Nếu có ước lượng bất định, cần báo:

- Phương pháp ước lượng, đơn vị quan sát/ngẫu nhiên hóa.
- **CI** với mức tin cậy và điều kiện sử dụng, hoặc uncertainty band khác được ghi đúng tên.
- Cỡ mẫu và tần suất theo từng thời điểm.
- Cấu trúc phụ thuộc (nhiều quan sát một user, nhiều user một market).
- Thử nhiều metric/segment, repeated looks và vấn đề multiple comparisons.

Với các tuần có denominator khác nhau, mức nhiễu tỷ lệ cũng có thể khác. Một đường smooth là **phương pháp làm mượt**, không là quan sát thật; nếu dùng rolling average, ghi độ dài cửa sổ, quy tắc missing và không đưa tuần PARTIAL vào.

**Không tạo CI giả từ số đếm tổng hợp bằng cách coi mọi user độc lập** nếu dữ liệu thực có market-level rollout hoặc spillover. Bài này tập trung vào annotation, nên **không giả định đã xác minh cấu trúc phương sai**.

## 27. So sánh nhiều phân khúc: chú thích phải đúng phạm vi

Nếu release chỉ áp dụng cho **App** mà chart gộp cả App và Web, mốc release trên đường tổng có thể bị hiểu là tác động lên mọi traffic. Khi ấy cần:

- Thể hiện phạm vi event ngay trong nhãn: **“Release: App only”**.
- Cân nhắc **facet App/Web** hoặc separate panel cùng thang đo.
- Giữ cùng định nghĩa KPI và thời gian ở các phân khúc.
- Kiểm tra thành phần App/Web đổi theo tuần: rate tổng có thể tăng/giảm chỉ vì traffic mix.
- Không gán thay đổi ở Web cho một release chỉ ở App nếu không có cơ chế spillover hợp lý.

**Một chú thích không đúng phạm vi còn tệ hơn không chú thích:** nó làm người xem liên tưởng sai đường nhân quả. Metadata scope của event nên được dùng để lọc panel tương ứng, không chỉ là một trường ghi rồi bỏ qua.

## 28. Thiết kế sự kiện cho nhiều biểu đồ và dashboard

Trong một dashboard gồm conversion, eligible traffic, confirmed count, refund và latency, cùng một event có thể xuất hiện ở nhiều panel:

- **E01 release:** trực tiếp có thể liên quan funnel conversion và latency, nhưng không mặc định với refund đã trưởng thành khác cửa sổ.
- **E02 incident confirmed source:** xuất hiện trên panel conversion/confirmed, **không nhất thiết** ảnh hưởng traffic nếu nguồn traffic khác.
- **E04 campaign:** có thể xuất hiện trên panel traffic và conversion, đặc biệt cần chú thích **thành phần khách**.

Nên định nghĩa **event scope → metric scope**, để tránh tô mọi sự kiện lên mọi biểu đồ gây nhiễu. Các bộ lọc thời gian/market trên dashboard phải đồng bộ sự kiện; không hiển thị marker tại ngày **ngoài phạm vi** mà người xem đang xem.

Với biểu đồ tương tác, tooltip có thể chứa nguồn và chi tiết, nhưng **export PDF/PNG hoặc người dùng không hover** vẫn cần thông tin thiết yếu qua caption và bảng sự kiện. Không dựa hoàn toàn vào tooltip để truyền cảnh báo chất lượng.

## 29. Khả năng truy cập: nhãn vẫn rõ khi in đen trắng

Nguyên tắc tối thiểu:

1. Có tiêu đề nêu **metric, grain, cửa sổ** và trạng thái dữ liệu.
2. Trục X/Y có **đơn vị**, trục Y là % hay count ghi chính xác.
3. Sử dụng **kiểu nét**, hình marker và từ khóa ngoài màu.
4. Cỡ chữ dễ đọc ở kích thước xem thực tế; không chồng lên đường quan trọng.
5. Có **alt text hoặc phần mô tả văn bản** cho người không xem được biểu đồ.
6. Nhãn chứa **giá trị và ngữ cảnh**, không chỉ biểu tượng “!”.
7. Không dùng animation nhấp nháy hoặc báo động đỏ ở mọi điểm.
8. Kiểm tra ở phiên bản **dark mode, light mode, đen trắng và khung hình nhỏ** nếu dashboard phục vụ nhiều thiết bị.

**Mô tả văn bản mẫu cho biểu đồ ví dụ:**

> “Đường tỷ lệ confirmed theo cohort tuần của nền tảng giả định bắt đầu ở 20–21% trong ba tuần 06–20/04, đạt 24–25% ở hai tuần sau 27/04. Tuần 11/05 không có dữ liệu cuối vì nguồn confirmed thiếu, nên đường bị ngắt. Các tuần 18/05, 25/05 và 01/06 ghi nhận 25%, 26%, 27%. Tuần 08/06 chỉ có tỷ lệ tạm tính 6% và không được nối vào đường chính. Các mốc release 27/04, incident 11/05, recovery 18/05 và campaign 01/06 được chú thích; không khẳng định nhân quả.”

Đây là cách mang nội dung chính của hình sang môi trường văn bản **mà không cần đoán màu hoặc hình dáng**.

## 30. Những lỗi dễ khiến biểu đồ đúng số nhưng sai câu chuyện

| Sai lầm | Tác hại | Cách phòng tránh |
| --- | --- | --- |
| Gọi mốc release là nguyên nhân của tăng trưởng | Ngộ nhận tương quan là nhân quả | “Sau mốc release”, kèm yêu cầu nhận diện |
| Chỉ chú thích sự kiện thuận chiều kết quả | Cherry-picking | Event catalogue đầy đủ và quy tắc ưu tiên |
| Nối tuần nguồn thiếu vào đường chính | Làm giả sự liên tục | NaN, đường ngắt, marker trạng thái |
| Dùng PARTIAL observed-to-date như tỷ lệ cuối | Tạo giảm giả | Maturity gate theo cohort/as-of |
| Dùng một event marker cho chiến dịch nhiều ngày | Sai thời lượng | Dải thời gian, end date đúng nguồn |
| Quên timezone/tuần bắt đầu | Dời mốc một tuần | Chuẩn hóa timestamp, week start |
| Chỉ hiển thị count confirmed | Quên denominator | Rate + volume khi cần |
| Tính mean các tỷ lệ tuần không trọng số | KPI gộp sai khi mẫu số khác | Tổng confirmed/tổng eligible |
| Nhãn che điểm quan trọng | Khó đọc, rối | Giới hạn callout, dùng event lane |
| Dùng màu đỏ là dấu hiệu duy nhất | Không truy cập được | Label, marker/line pattern, legend |
| Không ghi phạm vi App/Web của event | Quy kết sai toàn hệ thống | Scope trong event registry và panel |
| Sự kiện không có nguồn xác minh | Tạo câu chuyện suy đoán | Source_ref, verification, owner |
| Gọi đường mục tiêu tự đặt là benchmark | Thao túng mức so | Nguồn mục tiêu và ngày phê duyệt |
| Vẽ smooth qua NA không giải thích | Tạo dữ liệu không quan sát | Phân biệt fitted/observed |
| Gọi tương quan tuần là “significant” | Chưa có inference đúng | CI/test đúng đơn vị và giả định |
| Không cập nhật annotation sau backfill | Nhãn và chart mâu thuẫn | QA tự động, snapshot/version |
| Dùng tooltip thay toàn bộ ghi chú | Người xem ảnh tĩnh bị thiếu context | Caption và bảng sự kiện |

## 31. Quy trình biên tập biểu đồ từ dữ liệu tới quyết định

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và KPI contract"] --> B["Kiểm tra grain, numerator, denominator, maturity"]
    B --> C["Tách COMPLETE, INCOMPLETE, PARTIAL"]
    C --> D["Tính rate và các bảng kiểm chứng"]
    D --> E["Thu thập event registry có ngày, scope và nguồn"]
    E --> F["Chọn event thực sự liên quan và findings có căn cứ"]
    F --> G["Vẽ KPI chuẩn, để gap ở dữ liệu chưa tin cậy"]
    G --> H["Đánh dấu mốc, khoảng, ngưỡng và callout"]
    H --> I{"QA dữ liệu, phép tính, ngữ nghĩa và accessibility đạt?"}
    I -->|"Không"| J["Sửa nguồn, chú thích hoặc thiết kế"]
    J --> G
    I -->|"Có"| K["Đọc lại như người ra quyết định, kiểm tra causal claims"]
    K --> L["Báo mô tả, giả thuyết, hạn chế, hành động tiếp theo"]
    L --> M["Lưu snapshot, event log, code và phiên bản báo cáo"]
~~~

Trong một báo cáo có yêu cầu nhân quả, giai đoạn **K** cần xác nhận có thiết kế nhận diện phù hợp. Không đưa kết luận “release gây tăng” chỉ vì chất lượng biểu đồ đạt QA.

## 32. Mẫu báo cáo một trang cho người ra quyết định

**Tiêu đề:** Tỷ lệ user có booking confirmed trong 7 ngày — cohort tuần, snapshot 17/06/2026.

| Mục | Nội dung nên ghi |
| --- | --- |
| KPI | Confirmed users / eligible users, đơn vị % |
| Dữ liệu công bố | 8/10 tuần COMPLETE và trưởng thành |
| Trước mốc release | 650/3.200 = **20,31%** |
| Các tuần COMPLETE sau mốc | 1.558/6.100 = **25,54%** |
| Chênh mô tả | **+5,23 điểm phần trăm**, **không phải tác động nhân quả đã xác định** |
| E01 | Release ngày **27/04** |
| E02 | Tuần **11/05** nguồn confirmed INCOMPLETE, observed tạm **17%**, không dùng làm KPI cuối |
| E03 | Hệ thống ổn định cho cohort mới từ **18/05**, chưa xác nhận backfill 11/05 |
| E04 | Campaign từ **01/06**; traffic tăng từ **1.200 lên 1.600 eligible** so với tuần trước |
| Tuần PARTIAL | **08/06**, 90/1.500 = **6% tạm**, chưa đủ 7 ngày |
| Hạn chế | Chưa có nhóm đối chứng, còn thay đổi marketing và thiếu nguồn một tuần |
| Khuyến nghị | Hoàn tất backfill, theo dõi sau maturity, dùng thiết kế đối chứng/experiment để kiểm định tác động |

**Đoạn kết luận phù hợp:**

> “Ở chuỗi số liệu giả định, tỷ lệ confirmed các tuần có dữ liệu hoàn chỉnh cao hơn ở giai đoạn sau 27/04. Tuy nhiên tuần 11/05 thiếu nguồn và tuần 08/06 chưa trưởng thành, nên không đưa hai tỷ lệ tạm vào đường KPI chính. Mốc release và campaign được chú thích như **bối cảnh thời gian**, chưa thể quy chênh +5,23 điểm phần trăm mô tả cho một sự kiện cụ thể. Nhóm cần xử lý chất lượng nguồn và thiết kế phép so sánh có đối chứng trước quyết định rollout.”

## 33. Bài tập thực hành độc lập

### Tình huống

Một sản phẩm **giả định khác**, không thuộc dữ liệu 10 tuần ở trên, theo dõi KPI **confirmed users / eligible users** ở các tuần:

| Tuần bắt đầu | Eligible | Confirmed hiện có | Source | Sự kiện |
| --- | ---: | ---: | --- | --- |
| **06/07/2026** | 1.000 | 180 | COMPLETE | — |
| **13/07/2026** | 1.000 | 190 | COMPLETE | — |
| **20/07/2026** | 1.000 | 220 | COMPLETE | **Release B** |
| **27/07/2026** | 1.000 | 230 | COMPLETE | **Campaign** |
| **03/08/2026** | 1.000 | 80 | INCOMPLETE | **Incident confirmed logging** |
| **10/08/2026** | 1.000 | 40 | PARTIAL | Chưa trưởng thành |

Snapshot **17/08/2026**. Một cohort tuần bắt đầu Thứ Hai, kết thúc Chủ Nhật, và người cuối cần đủ **7 ngày** từ t0 để xác nhận outcome. Giả định chỉ có những tuần COMPLETE đã trưởng thành mới được công bố.

**Yêu cầu:**

1. Tính tỷ lệ observed của từng tuần, phân loại tuần **publishable**.
2. Chọn kiểu chú thích cho **release 20/07**, **campaign 27/07**, **incident 03/08** và **cohort PARTIAL 10/08**.
3. Đề xuất cách vẽ đường KPI qua 03/08 và 10/08.
4. Tính gộp **hai tuần COMPLETE trước release** và **hai tuần COMPLETE từ release**. Ghi đúng đơn vị chênh lệch.
5. Viết một câu annotation **không quá 20 từ** cho chart, rồi một caption dài hơn có giới hạn nhân quả.
6. Nêu ít nhất **ba gate QA** để phòng ngừa nhãn sai sau khi pipeline backfill.
7. Nếu người quản lý nói “campaign làm tăng conversion từ 22% lên 23%”, câu trả lời đúng là gì?

### Gợi ý

Giữ riêng số của bài tập với ví dụ chính; không dùng 1.000 user của các tuần bài tập để cộng vào 10 tuần trước. Phải kiểm tra độ trưởng thành cho **người dùng cuối tuần**, không chỉ tính bảy ngày từ Thứ Hai.

## 34. Tự đối chiếu bài tập

**1. Tỷ lệ observed:**

| Tuần | Tỷ lệ observed | Dùng làm KPI cuối? |
| --- | ---: | --- |
| 06/07 | 180/1.000 = **18%** | **Có** |
| 13/07 | 190/1.000 = **19%** | **Có** |
| 20/07 | 220/1.000 = **22%** | **Có** |
| 27/07 | 230/1.000 = **23%** | **Có** |
| 03/08 | 80/1.000 = **8% tạm** | **Không**, INCOMPLETE dù đã qua thời gian theo dõi |
| 10/08 | 40/1.000 = **4% tạm** | **Không**, PARTIAL và chưa đủ follow-up tới khoảng 23/08 |

Với as-of 17/08, cohort kết thúc 09/08 đã đủ khoảng bảy ngày từ người cuối vào **16/08**, nhưng **source 03/08 vẫn INCOMPLETE**. Cohort kết thúc 16/08 chưa trưởng thành cho tới khoảng **23/08**.

**2. Kiểu đánh dấu:**

- **20/07 release:** đường dọc mảnh + nhãn “Phát hành B”; không gắn từ “gây tăng”.
- **27/07 campaign:** đường dọc hoặc dải nếu có ngày kết thúc được xác minh, khác kiểu nét với release.
- **03/08 incident:** dải cảnh báo hoặc marker rỗng + nhãn **“Nguồn thiếu — không so sánh”**.
- **10/08 PARTIAL:** marker rỗng và caption **“Chưa trưởng thành ở snapshot 17/08”**; không phải một release.

**3. Đường chính:** chỉ nối bốn tuần COMPLETE đầu tiên. **Ngắt** ở 03/08 và không nối sang 10/08; có thể hiển thị observed-to-date 8% và 4% bằng ký hiệu tạm riêng với nhãn rõ.

**4. Tỷ lệ gộp và chênh:**

\[
\text{Trước}=\frac{180+190}{1.000+1.000}
=\frac{370}{2.000}=\boxed{18,5\%},
\]

\[
\text{Sau}=\frac{220+230}{1.000+1.000}
=\frac{450}{2.000}=\boxed{22,5\%},
\]

\[
\text{Chênh mô tả}=22,5\%-18,5\%
=\boxed{+4,0\ \text{điểm phần trăm}}.
\]

**5. Nhãn ngắn mẫu:**

> “Tỷ lệ các tuần COMPLETE tăng sau release; chưa thể tách ảnh hưởng chiến dịch.”

**Caption mẫu:**

> “Trong ví dụ, tỷ lệ gộp hai tuần COMPLETE trước release là 18,5%, hai tuần COMPLETE từ release là 22,5%, chênh mô tả +4,0 đpt. Campaign bắt đầu 27/07, incident nguồn 03/08 và cohort PARTIAL 10/08. Do thiếu đối chứng và có sự kiện đồng thời, không gán toàn bộ thay đổi cho release hay campaign.”

**6. Ba gate QA tối thiểu:** (a) cùng **snapshot/as-of** và logic maturity; (b) source_status đúng theo từng tuần, không nối source INCOMPLETE vào line; (c) các chú thích lấy ngày từ event registry và giữ đúng loại; thêm (d) tỷ lệ bằng confirmed/eligible, không dùng mean thiếu trọng số; (e) kiểm tra backfill làm thay đổi status, count và caption cùng phiên bản.

**7. Phản biện:** conversion quan sát tăng **22%→23% giữa hai tuần**, tương ứng **+1 điểm phần trăm**, và campaign bắt đầu tuần sau release. Sự gần nhau theo thời gian **chưa chứng minh campaign gây ra mức tăng**; có thể có hiệu ứng trễ của release, mùa vụ hoặc thay đổi cơ cấu khách. Cần thiết kế đối chứng để kiểm định cơ chế.

## 35. Checklist trước khi công bố biểu đồ chú thích sự kiện

- [ ] Câu hỏi kinh doanh và **metric contract** đã được định nghĩa rõ.
- [ ] Tử số, mẫu số, đơn vị %, grain và cửa sổ thời gian đúng.
- [ ] Timestamp cohort và event đã chuẩn hóa cùng timezone/week start.
- [ ] Có snapshot/as-of, maturity logic và source completeness.
- [ ] Các giá trị **INCOMPLETE/PARTIAL** không bị nối vào đường KPI chính.
- [ ] Zero được phân biệt với missing, không lấp thiếu dữ liệu bằng 0.
- [ ] Có bảng đối soát các số dùng làm annotation/callout.
- [ ] Nếu tính tỷ lệ gộp, dùng tổng numerator/tổng denominator đúng estimand.
- [ ] Event ID, ngày, loại, phạm vi, trạng thái xác minh và nguồn đã được kiểm tra.
- [ ] Sự kiện một thời điểm khác sự kiện kéo dài; không tự bịa end date.
- [ ] Phạm vi event được khớp với panel metric (App/Web/market).
- [ ] Mốc release không bị trình bày như bằng chứng nhân quả.
- [ ] Có ghi sự kiện đồng thời và thay đổi volume/cơ cấu nếu liên quan.
- [ ] Annotation không xóa mất ngoại lệ bất lợi hoặc tuần chất lượng kém.
- [ ] Có quy tắc chọn event/nhấn mạnh để tránh cherry-picking.
- [ ] Trục X/Y đúng thang đo, đơn vị và phạm vi.
- [ ] Không dùng màu là kênh cảnh báo duy nhất; có nhãn, marker và kiểu nét.
- [ ] Nhãn không che đường, mốc thời gian hoặc vùng dữ liệu quan trọng.
- [ ] Có caption và mô tả văn bản để đọc khi không hover/không xem hình.
- [ ] Không ghi “significant” nếu chưa có uncertainty/test đúng thiết kế.
- [ ] Event catalogue được cập nhật đồng bộ khi có release rollback hoặc backfill.
- [ ] Có kiểm tra tự động grain, counts, status, event ID và annotation values.
- [ ] Báo cáo tách rõ **sự kiện, phát hiện, giả thuyết và quyết định**.
- [ ] Có lưu dữ liệu phiên bản, code, event source, ngày xuất bản và người duyệt.

**Ghi nhớ:** Chú thích không phải để khiến một đường biểu đồ trông có câu chuyện hơn. Nó phải giúp người xem trả lời chính xác: **chuyện gì đã xảy ra, điều gì thực sự quan sát được, phần nào chưa đáng tin, và điều gì vẫn chỉ là giả thuyết**. Khi mốc sự kiện, chất lượng dữ liệu và phép tính cùng được thể hiện trung thực, biểu đồ trở thành công cụ thảo luận và quyết định thay vì một hình minh họa dễ gây hiểu nhầm.
