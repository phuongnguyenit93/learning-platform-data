# Theo dõi sự dịch chuyển giữa phân khúc theo thời gian

Tháng trước, một sản phẩm SaaS cộng tác có 900 tài khoản thuộc nhóm **đang cộng tác đều**; tháng này có 910. Có phải 10 tài khoản đã được cải thiện nhờ hướng dẫn sử dụng? **Không thể kết luận từ hai tổng đó.** Trong thực tế, một số tài khoản chuyển từ nhóm đang cộng tác sang nhóm giảm nhịp, một số nhóm khác quay lại, vài tài khoản không còn thuộc quần thể đang đo, và khách mới gia nhập. Một nhóm tăng về **số lượng** có thể đồng thời giảm về **tỷ trọng**, hoặc tăng nhờ người mới chứ không nhờ khách hiện hữu chuyển lên.

Bài này thuộc chương **Phân khúc dữ liệu** của module **DATA_ANALYTICS**. Mục đích là biến yêu cầu kinh doanh “các phân khúc thay đổi thế nào và nên làm gì?” thành một phân tích có **định nghĩa nhất quán, dữ liệu ghép đúng đơn vị, ma trận chuyển dịch, đối soát dòng vào/ra, chỉ số hành động và giới hạn suy luận nhân quả**. Người học sẽ dùng Python/pandas hoặc SQL để theo dõi snapshot, kiểm tra cohort và xem cách kiểm chứng một đề xuất bằng thí nghiệm.

Ví dụ xuyên suốt dùng **tài khoản team trả phí giả định** được chia thành bốn nhóm **A/B/C/D** dựa trên hoạt động cốt lõi và mức độ cộng tác. Tại thời điểm đầu có **2.400 tài khoản**; đến kỳ sau có **2.530 tài khoản**. Trong đó **2.270 tài khoản có mặt ở cả hai kỳ**, **130 rời quần thể** và **260 gia nhập**. Từ các dòng chuyển nhóm ở cấp tài khoản, ta sẽ chứng minh vì sao **một dòng tổng tăng** không nói lên số khách hàng đã tiến bộ.

> **Quy ước quan trọng:** mọi dữ liệu, ngày chốt, bảng chuyển dịch, số tiền và thử nghiệm trong bài đều là **tình huống học tập giả định**, không phải dữ liệu thực của Rental App hay bất kỳ đơn vị nào. Các nhóm được định nghĩa để **mô tả hành vi tại snapshot**, không mang ý nghĩa xếp hạng giá trị con người hoặc xác suất churn được kiểm định. Không suy nhân quả chỉ từ việc một tài khoản đổi nhóm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Diễn đạt câu hỏi chuyển dịch phân khúc thành **mục tiêu, quần thể, grain, snapshot và hành động dự kiến**.
2. Phân biệt **thay đổi quy mô/tỷ trọng ở hai thời điểm** (*cross-sectional change*) với **chuyển nhóm của cùng một tài khoản** (*longitudinal transition*).
3. Dùng cùng một **segment definition/version** ở các kỳ hoặc quản lý thay đổi quy tắc bằng cách tính lại lịch sử.
4. Tạo snapshot **một hàng trên account** và ghép hai kỳ bằng khóa định danh đã đối soát.
5. Dựng ma trận chuyển dịch A/B/C/D, có trạng thái **NEW** và **EXIT** để bảo toàn dòng vào/ra.
6. Tính **row transition rate**, tỷ lệ giữ nguyên nhóm, tỷ lệ chuyển nhóm, tỷ lệ rời quần thể và tỷ lệ hồi phục có mẫu số chính xác.
7. Đối soát phương trình **tồn đầu kỳ + vào − ra + chuyển ròng = tồn cuối kỳ** cho từng nhóm.
8. Phân biệt **EXIT khỏi quần thể phân tích** với **churn thật sự**, và **NEW vào quần thể** với người vừa đăng ký.
9. Giải thích được bias do **chỉ giữ nhóm xuất hiện ở cả hai kỳ**, mất dấu, thay đổi ID, seasonality và thông tin chưa trưởng thành.
10. Theo dõi đường đi nhiều kỳ, thay vì chỉ hai điểm đầu–cuối, và nhận biết dịch chuyển qua lại.
11. Gắn chuyển dịch với **can thiệp, KPI kết quả, guardrail và holdout/A/B**, không dùng migration như bằng chứng causal tự động.
12. Viết báo cáo hành động và kiểm tra tính riêng tư, công bằng, độ ổn định của phân nhóm.

## 2. Từ câu hỏi kinh doanh tới một hợp đồng đo lường

Các câu hỏi tưởng tương tự có thể cần hai bộ số liệu khác nhau:

| Câu hỏi | Đơn vị và phương pháp | Không nên kết luận |
| --- | --- | --- |
| Nhóm A có tăng quy mô tháng này không? | Hai **snapshot count** của A. | Không biết ai đã vào/ra A. |
| Tài khoản thuộc B tháng trước có tiến sang A không? | **Ghép cùng account_id** từ kỳ trước sang kỳ sau. | Không biết thay đổi do can thiệp nào. |
| Tài khoản C có quay lại hoạt động không? | Dòng **C→A/B**, kiểm tra core actions. | Chuyển sang A/B chưa chắc tạo lợi nhuận. |
| Bao nhiêu account không còn trong paid-team population? | Dòng tới **EXIT** và phân loại lý do. | EXIT không mặc định là hủy gói. |
| Có bao nhiêu paid-team account mới vào kỳ này? | **NEW** từ tập ngoài population vào population. | Không mặc định là mới signup. |
| Chiến dịch có làm dịch chuyển tích cực hơn không? | So outcome của tập được gán **tại t0** giữa treatment/control. | Không chỉ so C→B sau gửi thông điệp với nhóm C không được chọn. |

Một câu hỏi hành động mẫu:

> “Trong các account team trả phí thuộc **C — giảm nhịp** vào 01/10/2026, có bao nhiêu account đạt nhóm sử dụng gần đây A/B vào 01/11/2026, bao nhiêu tiếp tục C/D hoặc rời quần thể? Một hỗ trợ quay lại có làm tăng **core action có giá trị** so với holdout không?”

Cần ghi rõ **mốc chụp, đối tượng, hành vi, kết quả và phương án kiểm chứng**; chỉ hỏi “nhóm nào lớn lên?” chưa đủ cho quyết định.

## 3. Chốt định nghĩa phân khúc trước khi so theo thời gian

Trong tình huống chính, quần thể mỗi kỳ là **các `account_id` có gói team đang trả phí, đủ quyền cộng tác và dữ liệu hợp lệ tại mốc chụp**. Mỗi account được gán một nhóm tại một snapshot.

| Nhóm | Điều kiện từ core action backend tính tới snapshot | Diễn giải thận trọng |
| --- | --- | --- |
| **A — Đang cộng tác** | Có core action trong **7 ngày gần nhất** và **≥2 `actor_user_id`** có core action trong 30 ngày | Có hoạt động gần đây và nhiều người tham gia. |
| **B — Chủ yếu một người** | Có core action trong 7 ngày, nhưng **<2 người** có core action trong 30 ngày | Active gần đây nhưng chưa có ≥2 contributor quan sát được. |
| **C — Giảm nhịp** | Không active trong 7 ngày nhưng có core action trong 30 ngày | Có hoạt động gần đây hơn 30 ngày, không active tuần vừa qua. |
| **D — Không ghi nhận active 30 ngày** | Không có core action trong 30 ngày gần nhất | Không có hoạt động cốt lõi **được quan sát** trong cửa sổ; chưa chắc churn. |

Các cửa sổ đều là **nửa mở** `[snapshot_at − N ngày, snapshot_at)`, timestamp UTC. Core action là một sự kiện nghiệp vụ **đã thành công** do backend xác nhận, không phải click hoặc mở trang.

### 3.1. Các mốc biên

- Recency **6,9 ngày**, có 2 contributors ⇒ A.
- Recency **6,9 ngày**, có 1 contributor ⇒ B.
- Recency đúng **7 ngày**, có 3 contributors ⇒ **C** theo hợp đồng `<7`.
- Recency **29,9 ngày** ⇒ C; recency đúng **30 ngày** ⇒ D.
- Không có sự kiện được ghi nhận trong thời gian lưu vết đủ để tính ⇒ D **nếu nguồn đã qua kiểm tra**. Nếu pipeline thiếu dữ liệu, tạm để trạng thái **UNKNOWN / data-quality hold**, không ép D.

**Không** đổi ngưỡng 7/30 ngày giữa hai snapshot rồi gọi chuyển nhóm là hành vi thay đổi. Nếu quy tắc đổi thành 14/45 ngày, cần version mới và, khi có thể, **tính lại cả hai kỳ bằng cùng một định nghĩa** trước khi so.

### 3.2. Nhóm nào “tốt hơn”?

A và B là nhóm **có core action gần đây**; C và D là nhóm **không có core action trong 7 ngày**. Trong bài, ta gọi tạm A/B là **active gần đây**, C/D là **ít active gần đây**, chỉ nhằm so dòng giữa hai tập.

Không coi **B→A luôn là tiến bộ**, vì có tài khoản hợp lệ chỉ một người có nhu cầu. Không coi **A→B luôn là suy giảm**, vì dự án có thể kết thúc bình thường. Trạng thái nhóm là **biến mô tả**, cần thêm nhu cầu, giá trị và outcome để xác định tốt/xấu.

## 4. Chọn thời điểm snapshot và quần thể

Hai ảnh chụp minh họa:

- **T0:** `2026-10-01T00:00:00Z`, có **2.400** account đủ điều kiện.
- **T1:** `2026-11-01T00:00:00Z`, có **2.530** account đủ điều kiện.
- **Khoảng cách:** 31 ngày, nhưng mỗi snapshot tính recency 7/30 ngày **riêng theo mốc tương ứng**.
- **Grain:** một hàng duy nhất trên `account_id` trong mỗi snapshot.
- **Tiêu chí eligible:** gói team đang trả phí và được quyền cộng tác **tại thời điểm snapshot đó**; không xét trạng thái “hiện tại” khi truy vấn lịch sử.
- **Định danh:** `account_id` ổn định giữa kỳ; thay mã phải có bảng ánh xạ được kiểm chứng.
- **Nguồn active:** core event backend có `event_time`, `actor_user_id`, `event_id` và version hợp lệ.
- **Chất lượng:** dữ liệu của hai cửa sổ đã chốt theo SLA ingestion/backfill, không có thiếu hụt chưa xử lý.

### 4.1. Vì sao phải phân biệt hai quần thể?

Một account ở T0 có thể không còn thuộc **paid team eligible population** tại T1 vì:

- Hủy gói thực sự.
- Chuyển từ team sang gói khác, trong khi vẫn dùng sản phẩm.
- Đổi cấu trúc hợp đồng hoặc được di chuyển tài khoản.
- Tạm bị khóa hoặc chưa đồng bộ trạng thái thanh toán.
- Lỗi snapshot/danh tính mà hệ thống phải điều tra.

Vì vậy **EXIT** ở ma trận chính chỉ có nghĩa **“không còn trong quần thể đang theo dõi tại T1”**, chưa đủ để kết luận là churn, rời sản phẩm hay mất doanh thu. **NEW** chỉ có nghĩa **“không thuộc quần thể ở T0 nhưng thuộc ở T1”**, có thể là khách cũ nâng gói chứ không phải signup mới.

## 5. Khác biệt giữa ảnh chụp ngang và chuyển dịch theo dõi từng tài khoản

Một báo cáo chỉ chứa:

| Nhóm | T0: account | T1: account | Thay đổi count |
| --- | ---: | ---: | ---: |
| A | **900** | **910** | **+10** |
| B | **600** | **695** | **+95** |
| C | **540** | **575** | **+35** |
| D | **360** | **350** | **−10** |
| **Tổng** | **2.400** | **2.530** | **+130** |

Bảng này nói được **tồn cuối kỳ** nhưng không nói được **luồng**. Ví dụ A tăng 10 account không có nghĩa chỉ 10 account đã chuyển vào A; có thể hàng trăm account đã vào và ra cùng lúc.

### 5.1. Tỷ trọng đôi khi đi ngược số lượng

Tại T0, A chiếm:

\[
\frac{900}{2400}=\boxed{37{,}50\%}.
\]

Tại T1, A chiếm:

\[
\frac{910}{2530}\approx\boxed{35{,}97\%}.
\]

**A tăng 10 account nhưng giảm khoảng 1,53 điểm phần trăm tỷ trọng** vì quần thể toàn bộ tăng nhanh hơn. Nếu dashboard chỉ báo tăng count hoặc chỉ báo giảm %, cả hai đều đúng nhưng chưa đủ để quyết định.

## 6. Ma trận chuyển dịch đầy đủ với NEW và EXIT

Giả sử đã ghép chính xác `account_id` giữa T0 và T1. Bảng sau ghi **số account** theo **nhóm T0 trên hàng, trạng thái T1 trên cột**:

| T0 → T1 | **A** | **B** | **C** | **D** | **EXIT** | **Tổng hàng** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **620** | 135 | 85 | 25 | 35 | **900** |
| **B** | 130 | **310** | 95 | 40 | 25 | **600** |
| **C** | 55 | 115 | **245** | 85 | 40 | **540** |
| **D** | 15 | 40 | 95 | **180** | 30 | **360** |
| **NEW** | 90 | 95 | 55 | 20 | — | **260** |
| **Tổng cột** | **910** | **695** | **575** | **350** | **130** | **2.660** |

**Đọc đúng bảng:**

- Dòng **A** gồm 900 account từng thuộc A ở T0. Chỉ **620** vẫn là A; **245** chuyển sang B/C/D; **35** ra khỏi quần thể.
- Ô **C→B = 115** nghĩa là có 115 account thuộc C tại T0 nhưng B tại T1.
- Dòng **NEW = 260** không có nhãn A/B/C/D ở T0 vì **không thuộc quần thể T0**; ở T1 được chia 90/95/55/20.
- Cột **EXIT = 130** gồm account có mặt T0 nhưng không đủ điều kiện tại T1.
- Ô **NEW→EXIT** không áp dụng trong mô hình hai snapshot này.

### 6.1. Vì sao tổng góc phải là 2.660 chứ không phải 2.530?

Đây là **số account duy nhất thuộc hợp của hai quần thể T0 hoặc T1**, không phải quy mô population của riêng T1:

\[
|P_0\cup P_1|
=|P_0|+|P_1\setminus P_0|
=2400+260
=\boxed{2660}.
\]

Nó cũng bằng \(2530+130=2660\), vì bên T1 cộng thêm các account ở T0 đã EXIT. **Không dùng 2.660 làm mẫu số tỷ trọng các nhóm T1**, và **không dùng 2.530 làm mẫu số cho mọi tỷ lệ chuyển nhóm từ T0**.

### 6.2. Phương trình tổng quần thể

\[
\boxed{
N_1=N_0-N_{\mathrm{EXIT}}+N_{\mathrm{NEW}}.
}
\]

Thay số:

\[
2530=2400-130+260.
\]

Số account có mặt cả hai snapshot:

\[
N_{\mathrm{matched}}
=2400-130
=2530-260
=\boxed{2270}.
\]

Đây là tập phù hợp để hỏi **“trong những account tồn tại cả hai kỳ, bao nhiêu chuyển nhóm?”**, nhưng khi tính **tỷ lệ theo tập T0** không được tự loại EXIT nếu mục tiêu cần phản ánh cả người rời quần thể.

## 7. Hai góc nhìn của ma trận: tuyệt đối và tỷ lệ theo hàng

Một ô count lớn có thể do nhóm nguồn lớn; tỷ lệ chuyển nhóm theo hàng giúp so các nhóm khác cỡ mẫu.

Gọi \(M_{ij}\) là số account **thuộc nhóm i tại T0** và **thuộc j tại T1**. Với nhóm nguồn i:

\[
\boxed{
p_{ij}
=\frac{M_{ij}}{N_{0,i}},
\quad j\in\{A,B,C,D,\mathrm{EXIT}\}.
}
\]

Mẫu số là **mọi account ở nhóm i tại T0**, bao gồm cả account sau đó rời quần thể. Tỷ lệ các đích trong cùng hàng phải cộng về **100%**.

| Nhóm T0 | → A | → B | → C | → D | → EXIT |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A: 900** | **68,89%** | 15,00% | 9,44% | 2,78% | 3,89% |
| **B: 600** | 21,67% | **51,67%** | 15,83% | 6,67% | 4,17% |
| **C: 540** | 10,19% | 21,30% | **45,37%** | 15,74% | 7,41% |
| **D: 360** | 4,17% | 11,11% | 26,39% | **50,00%** | 8,33% |

Số phần trăm được làm tròn **hai chữ số**, nên từng hàng có thể lệch 0,01 điểm phần trăm khi cộng số hiển thị. Kiểm tra bằng **phân số gốc**, không bằng giá trị đã làm tròn.

### 7.1. Tỷ lệ B→A

\[
\frac{130}{600}\approx\boxed{21{,}67\%}.
\]

Đây là **21,67% của tất cả account B tại T0**, không phải 130/910 account A tại T1. Nếu muốn biết **A ở T1 đến từ đâu**, cần dùng **tỷ trọng theo cột**, một câu hỏi khác.

### 7.2. Tỷ lệ C→A hoặc B

\[
\frac{55+115}{540}
=\frac{170}{540}
\approx\boxed{31{,}48\%}.
\]

Đó là tỷ lệ **account C ban đầu xuất hiện ở nhóm có core action gần đây A/B vào T1**. Nó không có nghĩa 31,48% đã tăng doanh thu hay được chiến dịch tác động.

Nếu chỉ xét **500 account C vẫn thuộc quần thể T1**:

\[
\frac{170}{540-40}
=\frac{170}{500}
=\boxed{34{,}00\%}.
\]

**31,48% và 34,00% không mâu thuẫn:** chúng khác **mẫu số và đối tượng mục tiêu**. Đừng chỉ báo 34% mà không nói đã **loại 40 EXIT**.

### 7.3. Tỷ lệ D→A/B/C

\[
\frac{15+40+95}{360}
=\frac{150}{360}
\approx\boxed{41{,}67\%}.
\]

Trong số 360 account D tại T0, **150** được ghi nhận có hoạt động theo các nhóm A/B/C tại T1. Một số có thể chỉ quay lại theo chu kỳ công việc, hoặc do việc gán nhóm được tính lại; không đủ căn cứ để quy kết do chính sách reactivation.

## 8. Giữ nguyên nhóm khác với giữ chân khách hàng

Các ô đường chéo của ma trận là account **không đổi nhãn**:

\[
620+310+245+180
=\boxed{1355\text{ account}}.
\]

Trong **2.270 account xuất hiện ở cả hai kỳ**:

\[
\mathrm{SameSegment}_{\mathrm{matched}}
=\frac{1355}{2270}
\approx\boxed{59{,}69\%}.
\]

Số account **chuyển giữa A/B/C/D** trong tập matched:

\[
2270-1355
=\boxed{915}.
\]

\[
\mathrm{SwitchRate}_{\mathrm{matched}}
=\frac{915}{2270}
\approx\boxed{40{,}31\%}.
\]

Nếu dùng **toàn bộ T0** làm mẫu số:

\[
\frac{1355}{2400}
\approx\boxed{56{,}46\%}
\]

là tỷ lệ account ban đầu **vẫn trong cùng phân khúc ở T1**; 130 EXIT được tính là **không còn cùng phân khúc**. Chỉ số này khác **paid-account survival 2270/2400 = 94,58%**.

**Không gọi “same segment 59,69%” là “retention 59,69%”** mà không định nghĩa: account **C→D** vẫn ở trong population nhưng đổi nhãn; account **D→B** có thể là khách quay lại; account **A→A** chưa chắc tạo doanh thu thêm.

## 9. EXIT rate và lý do không thể mặc định churn

Tỷ lệ rời quần thể phân tích từ T0:

\[
\mathrm{PopulationExitRate}
=\frac{130}{2400}
\approx\boxed{5{,}42\%}.
\]

Theo nhóm nguồn:

| Nhóm nguồn | EXIT | T0 count | Tỷ lệ EXIT |
| --- | ---: | ---: | ---: |
| A | 35 | 900 | **3,89%** |
| B | 25 | 600 | **4,17%** |
| C | 40 | 540 | **7,41%** |
| D | 30 | 360 | **8,33%** |

Nhóm D có tỷ lệ EXIT cao hơn A trong bảng học tập. Điều đó có thể **gợi ý cần xem churn/billing**, nhưng không nói nguyên nhân vì D có thể khác A về độ tuổi, nhu cầu và lịch thanh toán. Thông tin **EXIT có thể bao gồm chuyển gói, thay contract hoặc mất ID**, nên phải nối thêm bảng lý do để tính **true cancellation**.

### 9.1. Một cửa sổ 31 ngày không đo được toàn bộ vòng đời

Một account có thể EXIT ở ngày 15/10 rồi quay lại paid-team trước 01/11: ở **cả hai snapshot** vẫn xuất hiện và không bị gọi EXIT. Một account ở T0 và T1 có thể đổi nhóm nhiều lần giữa kỳ. Vì vậy ma trận hai snapshot chỉ mô tả **trạng thái ở hai mốc**, không phải toàn bộ lịch sử chuyển dịch.

Để giám sát churn và reactivation theo ngày, nên kết hợp **event-level eligibility history** hoặc snapshot thường xuyên hơn, với định nghĩa hợp đồng riêng.

## 10. Đối soát dòng vào và ra của từng nhóm (*stock–flow reconciliation*)

Với nhóm g:

\[
\boxed{
\mathrm{Stock}_{g,1}
=\mathrm{Stock}_{g,0}
-\mathrm{MoveOut}_{g}
-\mathrm{Exit}_{g}
+\mathrm{MoveIn}_{g}
+\mathrm{New}_{g}.
}
\]

`MoveOut` chỉ là chuyển sang **A/B/C/D khác**, không tính EXIT; `MoveIn` là từ **nhóm khác ở T0**, không tính NEW.

### 10.1. Đối soát nhóm A

Ở T0 có **900 account A**:

- **Giữ A:** 620.
- **Chuyển từ A sang B/C/D:** \(135+85+25=\boxed{245}\).
- **EXIT từ A:** 35.
- **Đi từ B/C/D sang A:** \(130+55+15=\boxed{200}\).
- **NEW vào A:** 90.

Đối soát:

\[
900-245-35+200+90
=\boxed{910}.
\]

**A tăng ròng 10, nhưng có tới 200 account cũ từ nhóm khác chuyển vào A và 245 account A cũ chuyển sang nhóm khác.** Đây là điểm mà chỉ hai tổng đầu/cuối không thể hiện.

### 10.2. Đối soát nhóm B

\[
600-(130+95+40)-25
+(135+115+40)+95
=\boxed{695}.
\]

### 10.3. Đối soát nhóm C

\[
540-(55+115+85)-40
+(85+95+95)+55
=\boxed{575}.
\]

### 10.4. Đối soát nhóm D

\[
360-(15+40+95)-30
+(25+40+85)+20
=\boxed{350}.
\]

Một dashboard tốt nên tự chạy bốn phép đối soát này mỗi kỳ. Nếu dòng vào, ra và tồn không khớp, cần điều tra **khóa account, dữ liệu snapshot, retry, trùng dòng hoặc thay đổi quy tắc**, không tự điền “other” để làm tổng đẹp.

## 11. Khi tỷ trọng active tăng nhưng account cũ chưa chắc cải thiện

Gộp tạm:

- **H = A hoặc B:** có core action trong 7 ngày.
- **L = C hoặc D:** không có core action trong 7 ngày.

Tại T0:

\[
\mathrm{H}_0=900+600
=1500,\qquad
\mathrm{HShare}_0=1500/2400=\boxed{62{,}50\%}.
\]

Tại T1:

\[
\mathrm{H}_1=910+695
=1605,\qquad
\mathrm{HShare}_1=1605/2530
\approx\boxed{63{,}44\%}.
\]

Tỷ trọng nhóm active gần đây tăng **khoảng 0,94 điểm phần trăm**. Nhưng hãy nhìn chuyển dịch của **tài khoản cũ**:

- **H→L:** A→C/D có \(85+25=110\), B→C/D có \(95+40=135\). Tổng **245**.
- **L→H:** C→A/B có \(55+115=170\), D→A/B có \(15+40=55\). Tổng **225**.
- **Net H↔L trong account cũ:** \(225-245=\boxed{-20}\).
- **H→EXIT:** A 35 + B 25 = **60**.
- **NEW→H:** A 90 + B 95 = **185**.

Đối soát:

\[
1500-245+225-60+185
=\boxed{1605}.
\]

**Kết luận đúng:** tỷ trọng H trên quần thể hiện tại tăng, **nhưng chuyển dịch ròng giữa H và L của account cũ là −20**, còn NEW góp thêm 185 account H và EXIT lấy đi 60 H. Không thể gọi tăng +0,94 pp là **“chương trình chăm sóc đã làm 0,94 pp khách cũ hoạt động tích cực hơn”**.

### 11.1. Phân biệt nhiều mẫu số

Tại T1, matched accounts thuộc H là:

\[
820+600=1420.
\]

- **Trong matched 2.270:** \(1420/2270\approx62,56\%\).
- **Trên toàn tệp T0 2.400:** \(1420/2400\approx59,17\%\).
- **Trong toàn population T1 2.530:** \(1605/2530\approx63,44\%\).

Ba tỷ lệ trả lời **ba câu hỏi khác nhau**. Chỉ dùng một mà không ghi mẫu số có thể đánh lừa người đọc.

## 12. Đọc theo cột: nguồn gốc của một nhóm ở T1

**Tỷ lệ theo hàng** là: từ nhóm T0 này, account đi đâu?

**Tỷ lệ theo cột** là: account thuộc nhóm T1 này **đến từ đâu?**

Ví dụ A ở T1 có 910 account:

| Nguồn của A tại T1 | Account | Tỷ trọng trong A tại T1 |
| --- | ---: | ---: |
| A→A | 620 | **68,13%** |
| B→A | 130 | **14,29%** |
| C→A | 55 | **6,04%** |
| D→A | 15 | **1,65%** |
| NEW→A | 90 | **9,89%** |
| **Tổng** | **910** | **100,00%** |

Nếu muốn thiết kế **onboarding cho account mới vào A**, tỷ lệ theo cột giúp nhận diện nguồn. Nếu muốn tìm cơ hội cải thiện **account B cũ**, hãy dùng **B→A / tổng B ở T0**. Không hoán đổi 130/910 và 130/600 rồi cùng gọi là “conversion B→A”.

### 12.1. Với nhóm lớn, cần hiển thị cả count

Một chuyển đổi 10% trên 5.000 account tạo **500 account**; chuyển đổi 40% trên 20 account chỉ tạo **8 account**. Khi ưu tiên điều tra, xem **mức độ ảnh hưởng theo số, tỷ lệ, chi phí và giá trị**, không lấy tỷ lệ cao nhất làm thứ tự công việc duy nhất.

## 13. Chuyển nhóm không nhất thiết là “chuyển đổi” kinh doanh

Một tài khoản B→A vì thành viên thứ hai hoàn thành core action có thể thể hiện giá trị cộng tác. Nhưng cũng có tình huống:

- Thành viên thứ hai chỉ thực hiện một tác vụ thử, không dùng tiếp.
- Account đang trong giai đoạn triển khai dự án ngắn hạn.
- Đếm nhiều contributors do cùng người có **hai ID khác nhau**.
- Core action được thay đổi định nghĩa hoặc trở thành event dễ phát hơn.

Tương tự A→C có thể là giảm hoạt động không mong muốn, nhưng cũng có thể đội dự án vừa hoàn thành công việc theo mùa. Cần quan sát:

1. **Hành vi giá trị ở kỳ sau**: số task/công việc hợp lệ, active weeks, giá trị kinh doanh.
2. **Nhu cầu và kỳ sử dụng**: theo ngày, tuần, tháng hay dự án.
3. **Tình trạng gói và doanh thu**: paid status, renewal, support, churn đúng định nghĩa.
4. **Tính bền vững**: chuyển nhóm có duy trì thêm hai hay ba kỳ không?

Hãy ghi rõ câu mô tả **“C→B”** khác với câu đánh giá **“đã phục hồi bền vững”**, vốn cần thêm tiêu chí.

## 14. Theo dõi ba kỳ trở lên: đường đi quan trọng hơn điểm đầu–cuối

Hai snapshot không ghi nhận các trạng thái trung gian. Một tình huống nhỏ **độc lập với dữ liệu 2.400/2.530 account**:

| Account | Tháng 1 | Tháng 2 | Tháng 3 | Cách đọc |
| --- | --- | --- | --- | --- |
| X01 | C | B | C | Có hoạt động gần đây rồi lại giảm nhịp. |
| X02 | D | C | B | Trở lại từng bước, tới nhóm active gần đây. |
| X03 | A | B | A | Thay đổi số contributors, chưa chắc xấu/tốt. |
| X04 | B | B | B | Nhãn ổn định ba kỳ, cần xét giá trị của sử dụng một người. |
| X05 | A | D | A | Gián đoạn rồi quay lại, hai đầu kỳ đều A. |

Nếu chỉ so X05 ở **tháng 1→tháng 3**, báo cáo nói **A→A**, bỏ mất một tháng D ở giữa. Nếu chỉ đếm **số lần đổi nhóm**, X01 có hai lần đổi nhưng không “tiến bộ hai bậc”; phải xem cả **đích, thời gian lưu trong nhóm và kết quả giá trị**.

### 14.1. Một số thước đo nhiều kỳ

- **Transition count:** số lần thay nhãn giữa hai mốc liên tiếp.
- **Dwell time:** số ngày/tuần **ở trong trạng thái** nếu có dữ liệu đủ dày; snapshot tháng chỉ cho xấp xỉ, không biết ngày chuyển thật.
- **Return-to-segment:** đã rời nhóm rồi quay lại nhóm đó.
- **Sustained reactivation:** từ C/D tới A/B và **tiếp tục A/B thêm ít nhất một kỳ đầy đủ**.
- **First entry / first exit:** lần đầu vào hoặc rời một nhóm trong lịch sử có thể quan sát.
- **Transition path:** chuỗi A→C→B thay vì chỉ đếm A→B trên hai mốc.

**Không** biến account **thiếu snapshot giữa kỳ** thành “ở nguyên nhóm đến kỳ tiếp” nếu thực tế có thể do thiếu dữ liệu.

## 15. Nhịp snapshot và ngưỡng 7/30 ngày ảnh hưởng tỷ lệ chuyển

Khi nhóm dựa trên **recency**, một tài khoản có thể chuyển **B→C chỉ vì đã qua 7 ngày** từ lần core action gần nhất, dù không có lỗi sản phẩm. Nhãn thay đổi phản ánh **cửa sổ thời gian chạy**, không nhất thiết một sự kiện xấu mới xảy ra.

Chọn cadence phù hợp:

| Nhịp chụp | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Hằng ngày** | Bắt nhanh tín hiệu gần ngưỡng 7 ngày, sự cố tracking. | Nhiều biến động ngắn hạn; có thể gửi quá nhiều hành động. |
| **Hằng tuần** | Khớp phần nào chu kỳ công việc 7 ngày. | Có thể bỏ qua biến động giữa tuần. |
| **Hằng tháng** | Thuận tiện báo cáo vận hành/CRM. | Bỏ qua nhiều lần chuyển nhóm và không biết ngày thay đổi. |
| **Theo sự kiện** | Bắt đầu can thiệp lúc có hành vi quan trọng. | Cần state machine và xử lý retry/late events phức tạp. |

Không so trực tiếp **tỷ lệ B→C sau 7 ngày** với **B→C sau 31 ngày** rồi kết luận tháng sau xấu hơn. Khoảng thời gian dài hơn tạo nhiều cơ hội đổi nhãn; cần **cùng độ dài theo dõi**, hoặc mô hình tốc độ chuyển trạng thái có giả định phù hợp.

### 15.1. Tránh spam do chuyển lên/xuống sát ngưỡng

Một account có recency 6,8 ngày ở B, hôm sau 7,8 ngày ở C, rồi sau một core action trở về B. Nếu mỗi lần chuyển C đều kích hoạt thông báo, người dùng có thể nhận nhiều tin trong thời gian ngắn. Cân nhắc:

- **Cooldown** giữa các liên hệ.
- Ngưỡng xác nhận trạng thái đủ lâu trước khi kích hoạt.
- Không gửi khi đã có ticket hoặc thông báo tương tự.
- Giới hạn tần suất và quyền opt-out.

Các cơ chế đó thuộc **policy thực thi**, cần lưu riêng với nhãn nhóm phân tích để không thay đổi ngầm metric.

## 16. Dữ liệu cần lưu để ghép hai snapshot đúng

Mỗi snapshot nên có các trường tối thiểu:

| Trường | Vai trò |
| --- | --- |
| `account_id` | Khóa ổn định của đơn vị; một hàng/account/snapshot. |
| `snapshot_at` | Mốc UTC mà nhãn nhóm có hiệu lực. |
| `segment_id` | Một trong A/B/C/D, hoặc `UNKNOWN` có nguyên nhân. |
| `definition_version` | Phiên bản ngưỡng, event và điều kiện eligible. |
| `eligible_paid_team` | Tài khoản thuộc population theo **trạng thái as-of**. |
| `last_core_at` | Core event backend cuối cùng trước snapshot. |
| `contributors_30d` | `COUNT(DISTINCT actor_user_id)` trong 30 ngày trước snapshot. |
| `event_watermark_at` | Mốc đã xác nhận dữ liệu nạp đầy đủ. |
| `quality_status` | `PASS`, `PENDING` hoặc `HOLD`, dùng quyết định có thể báo số chưa. |
| `source_version` | Pipeline/schema để điều tra thay đổi tracking. |

**Không** chỉ lưu `segment_id` rồi xóa feature và version. Khi thấy A→D tăng bất thường, cần có khả năng giải thích **do hành vi thật, do tính lại cửa sổ hay do pipeline**.

### 16.1. Khóa danh tính và account merge/split

Nếu một khách đổi `account_id`, hệ thống có thể nhầm họ là **EXIT + NEW**, dù hợp đồng không rời đi. Khi **hai account hợp nhất hoặc một account tách ra**, quan hệ không còn một–một; cần quy tắc lineage và một báo cáo **identity adjustment** riêng, hoặc chọn đơn vị ổn định hơn.

Không tự nối bằng email, tên hay số điện thoại thô trong analytics nếu không có quy trình quyền riêng tư và xác minh danh tính phù hợp.

### 16.2. Snapshot immutable và xử lý late events

Hai cách thường gặp:

1. **Finalized snapshot:** chờ watermark rồi đóng băng version; dễ tái lập.
2. **Restated snapshot:** cho phép backfill và ghi version mới của cùng mốc; phải lưu audit để biết số trước và sau sửa.

Không để dashboard T0 bị thay ngầm trong khi T1 không thay, khiến ma trận chuyển nhóm **không còn khớp** với báo cáo đã giao.

## 17. Python: dựng ma trận chuyển dịch chuẩn từ bảng count

Đoạn Python dưới đây dùng **pandas/NumPy**, tạo dữ liệu giả định trong bộ nhớ để học cách kiểm tra số học; các khối được thiết kế để chạy **tuần tự trong cùng một phiên**. Không tải dữ liệu ngoài hoặc truy cập hệ thống thật.

### 17.1. Khai báo số account tại từng ô

~~~python
import numpy as np
import pandas as pd

t0 = pd.Timestamp("2026-10-01T00:00:00Z")
t1 = pd.Timestamp("2026-11-01T00:00:00Z")

from_segments = ["A", "B", "C", "D"]
to_states = ["A", "B", "C", "D", "EXIT"]

counts = pd.DataFrame(
    [
        [620, 135,  85,  25, 35],
        [130, 310,  95,  40, 25],
        [ 55, 115, 245,  85, 40],
        [ 15,  40,  95, 180, 30],
    ],
    index=from_segments,
    columns=to_states,
)
entrants = pd.Series(
    {"A": 90, "B": 95, "C": 55, "D": 20},
    name="NEW",
)

t0_totals = counts.sum(axis=1)
existing_t1 = counts[from_segments].sum(axis=0)
all_t1 = existing_t1.add(entrants)

np.testing.assert_array_equal(
    t0_totals.to_numpy(), [900, 600, 540, 360]
)
np.testing.assert_array_equal(
    existing_t1.to_numpy(), [820, 600, 520, 330]
)
np.testing.assert_array_equal(
    all_t1.to_numpy(), [910, 695, 575, 350]
)

assert int(t0_totals.sum()) == 2400
assert int(counts["EXIT"].sum()) == 130
assert int(entrants.sum()) == 260
assert int(all_t1.sum()) == 2530
assert int(t0_totals.sum() - counts["EXIT"].sum()
           + entrants.sum()) == int(all_t1.sum())
print(counts)
print("T1 totals:", all_t1.to_dict())
~~~

**Chú ý:** `counts` hiện chỉ là **bảng tổng đã được giả định hợp lệ**. Trong thực tế, phải tái tạo nó từ **các snapshot account**; bước tiếp theo minh họa đúng phép nối từng account.

## 18. Python: sinh snapshot cấp account và FULL OUTER JOIN

### 18.1. Tạo account IDs độc nhất từ ma trận

Để học phép đối soát, ta tạo **2.660 `account_id` duy nhất** tương ứng với hợp hai quần thể. Một account nguồn A/B/C/D ở T0 có thể có trạng thái EXIT ở T1; account NEW chỉ thuộc T1.

~~~python
records = []
counter = 0

for source in from_segments:
    for dest in to_states:
        n = int(counts.loc[source, dest])
        for _ in range(n):
            counter += 1
            records.append({
                "account_id": f"acct_{counter:05d}",
                "segment_t0": source,
                "segment_t1": None if dest == "EXIT" else dest,
            })

for dest in from_segments:
    for _ in range(int(entrants[dest])):
        counter += 1
        records.append({
            "account_id": f"acct_{counter:05d}",
            "segment_t0": None,
            "segment_t1": dest,
        })

lineage = pd.DataFrame.from_records(records)
assert len(lineage) == 2660
assert lineage["account_id"].is_unique
assert lineage["segment_t0"].notna().sum() == 2400
assert lineage["segment_t1"].notna().sum() == 2530
~~~

**Không dùng fixture này để suy ra nhu cầu hay nguyên nhân chuyển nhóm**: account IDs chỉ được tạo để mã kiểm tra phép ghép.

### 18.2. Ghép hai snapshot với validate một–một

~~~python
snapshot_t0 = lineage.loc[
    lineage["segment_t0"].notna(),
    ["account_id", "segment_t0"],
].copy()
snapshot_t0["snapshot_at"] = t0

snapshot_t1 = lineage.loc[
    lineage["segment_t1"].notna(),
    ["account_id", "segment_t1"],
].copy()
snapshot_t1["snapshot_at"] = t1

assert snapshot_t0["account_id"].is_unique
assert snapshot_t1["account_id"].is_unique

bridge = snapshot_t0[["account_id", "segment_t0"]].merge(
    snapshot_t1[["account_id", "segment_t1"]],
    on="account_id",
    how="outer",
    validate="one_to_one",
    indicator=True,
)

assert len(bridge) == 2660
membership = bridge["_merge"].value_counts()
assert membership["both"] == 2270
assert membership["left_only"] == 130
assert membership["right_only"] == 260

bridge["source"] = bridge["segment_t0"].fillna("NEW")
bridge["destination"] = bridge["segment_t1"].fillna("EXIT")
assert not (
    (bridge["source"] == "NEW")
    & (bridge["destination"] == "EXIT")
).any()
~~~

`left_only` là account chỉ ở **T0** nên có đích EXIT; `right_only` là account chỉ ở **T1** nên nguồn NEW. Nếu `validate="one_to_one"` thất bại, **dừng và sửa trùng snapshot**, không chuyển sang JOIN many-to-many rồi đếm các dòng bị nhân.

### 18.3. Dựng lại ma trận từ bridge

~~~python
matrix = pd.crosstab(
    bridge["source"], bridge["destination"]
).reindex(
    index=from_segments + ["NEW"],
    columns=to_states,
    fill_value=0,
).rename_axis(index=None, columns=None)

expected_matrix = counts.copy()
expected_matrix.loc["NEW"] = [
    int(entrants[g]) for g in from_segments
] + [0]

pd.testing.assert_frame_equal(
    matrix, expected_matrix,
    check_dtype=False,
)
assert matrix.loc["NEW", "EXIT"] == 0
assert int(matrix.loc[from_segments, :].to_numpy().sum()) == 2400
assert int(matrix.loc[:, from_segments].to_numpy().sum()) == 2530
assert int(matrix.to_numpy().sum()) == 2660
print(matrix)
~~~

Thao tác `crosstab` chỉ đúng khi `bridge` có **một hàng trên account**. Nếu một account có năm sự kiện, cần tổng hợp **feature → segment** trước rồi mới ghép hai snapshot, không JOIN mọi event tháng 10 với mọi event tháng 11.

## 19. Python: tính tỷ lệ theo hàng, cột và kiểm tra mẫu số

### 19.1. Tỷ lệ chuyển từ mỗi nhóm T0

~~~python
row_rates = (
    matrix.loc[from_segments, to_states]
          .div(matrix.loc[from_segments, to_states].sum(axis=1),
               axis=0)
)
np.testing.assert_allclose(
    row_rates.sum(axis=1).to_numpy(),
    np.ones(4),
)
assert np.isclose(row_rates.loc["B", "A"], 130 / 600)
assert np.isclose(row_rates.loc["C", "EXIT"], 40 / 540)
assert np.isclose(row_rates.loc["D", "D"], 180 / 360)

print("Transition rates, % of t0 source:")
print((100 * row_rates).round(2))
~~~

Ở ví dụ này, EXIT được giữ trong mẫu số nguồn. Nếu mục tiêu khác là **tỷ lệ chuyển nhóm có điều kiện tài khoản vẫn có mặt ở T1**, phải nêu rõ đã loại EXIT và tính riêng.

### 19.2. Tỷ trọng nguồn của nhóm A tại T1

~~~python
into_a = matrix["A"]
source_share_a = into_a / into_a.sum()

assert int(into_a.sum()) == 910
assert np.isclose(source_share_a["A"], 620 / 910)
assert np.isclose(source_share_a["NEW"], 90 / 910)
assert np.isclose(source_share_a.sum(), 1)
print("T1 A members come from:", source_share_a.round(4))
~~~

Đây là tỷ trọng **theo cột**, không phải `P(A at T1 | B at T0)` của tỷ lệ theo hàng. Cần đặt nhãn đúng khi đưa vào dashboard.

## 20. Python: đối soát stock–flow và so tỷ trọng

### 20.1. Bảng tồn đầu, ra, vào, NEW, tồn cuối

~~~python
reconcile_rows = []
for group in from_segments:
    other = [g for g in from_segments if g != group]
    opening = int(matrix.loc[group, to_states].sum())
    move_out = int(matrix.loc[group, other].sum())
    exit_n = int(matrix.loc[group, "EXIT"])
    move_in = int(matrix.loc[other, group].sum())
    new_n = int(matrix.loc["NEW", group])
    ending = int(matrix.loc[from_segments + ["NEW"], group].sum())
    expected_ending = opening - move_out - exit_n + move_in + new_n
    assert expected_ending == ending
    reconcile_rows.append({
        "segment": group,
        "opening": opening,
        "move_out": move_out,
        "exit": exit_n,
        "move_in": move_in,
        "new": new_n,
        "ending": ending,
    })

reconciliation = pd.DataFrame(reconcile_rows).set_index("segment")
np.testing.assert_array_equal(
    reconciliation["ending"].to_numpy(),
    [910, 695, 575, 350],
)
assert reconciliation.loc["A", "move_out"] == 245
assert reconciliation.loc["A", "move_in"] == 200
assert reconciliation["new"].sum() == 260
assert reconciliation["exit"].sum() == 130
print(reconciliation)
~~~

### 20.2. Ổn định nhãn trong matched accounts

~~~python
matched = bridge.loc[bridge["_merge"] == "both"].copy()
matched["same_segment"] = (
    matched["segment_t0"] == matched["segment_t1"]
)

same_n = int(matched["same_segment"].sum())
changed_n = int((~matched["same_segment"]).sum())
assert len(matched) == 2270
assert same_n == 1355
assert changed_n == 915
assert np.isclose(same_n / len(matched), 1355 / 2270)
assert np.isclose(changed_n / len(matched), 915 / 2270)

t0_share = t0_totals / t0_totals.sum()
t1_share = all_t1 / all_t1.sum()
share_change_pp = 100 * (t1_share - t0_share)
assert np.isclose(t0_share["A"], 0.375)
assert np.isclose(t1_share["A"], 910 / 2530)
assert np.isclose(share_change_pp["A"], -1.53, atol=0.01)
print(pd.DataFrame({
    "t0_share": t0_share,
    "t1_share": t1_share,
    "delta_pp": share_change_pp,
}))
~~~

**Mẫu số khác nhau:** `same_segment` chỉ trên **matched**, còn tỷ trọng T0/T1 trên **toàn bộ population tại từng snapshot**. Đừng diễn giải hai thứ như một thống kê.

## 21. Python: dòng chuyển H/L và hai loại KPI

### 21.1. High recent activity vs low recent activity

~~~python
high = ["A", "B"]
low = ["C", "D"]

high_to_low = int(matrix.loc[high, low].to_numpy().sum())
low_to_high = int(matrix.loc[low, high].to_numpy().sum())
high_exit = int(matrix.loc[high, "EXIT"].sum())
high_new = int(matrix.loc["NEW", high].sum())

high_t0 = int(matrix.loc[high, to_states].to_numpy().sum())
high_t1 = int(matrix.loc[from_segments + ["NEW"], high]
              .to_numpy().sum())

assert high_to_low == 245
assert low_to_high == 225
assert high_exit == 60
assert high_new == 185
assert high_t0 == 1500
assert high_t1 == 1605
assert high_t0 - high_to_low + low_to_high - high_exit + high_new \
    == high_t1

share_difference_pp = 100 * (
    high_t1 / 2530 - high_t0 / 2400
)
assert np.isclose(share_difference_pp, 0.94, atol=0.01)
print("Recent-active share change (pp):", share_difference_pp)
~~~

**Không gọi** `high_t1 - high_t0` là “số người do chiến dịch làm active hơn”; nó gồm người mới, EXIT và chuyển tự nhiên. Nếu định đo thay đổi hành vi của **nhóm đã được nhắm ở T0**, cần follow-up chính tập đó, có đối chứng khi muốn chứng minh tác động.

## 22. SQL: ghép hai snapshot theo account bằng FULL OUTER JOIN

Khung SQL sau gần cú pháp PostgreSQL. Giả định bảng `account_segment_snapshots` đã qua QA, **một hàng/account/snapshot**, cùng `definition_version`, và snapshot biểu diễn **eligible population**, không bao gồm account ngoài quần thể.

~~~sql
-- Pseudocode minh họa; cần kiểm tra uniqueness trước.
WITH t0 AS (
    SELECT account_id, segment_id
    FROM account_segment_snapshots
    WHERE snapshot_at = TIMESTAMPTZ '2026-10-01 00:00:00+00'
      AND definition_version = 'v1'
      AND quality_status = 'PASS'
),
t1 AS (
    SELECT account_id, segment_id
    FROM account_segment_snapshots
    WHERE snapshot_at = TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND definition_version = 'v1'
      AND quality_status = 'PASS'
),
bridge AS (
    SELECT
        COALESCE(a.account_id, b.account_id) AS account_id,
        COALESCE(a.segment_id, 'NEW') AS source_segment,
        COALESCE(b.segment_id, 'EXIT') AS destination_segment
    FROM t0 a
    FULL OUTER JOIN t1 b
      ON a.account_id = b.account_id
)
SELECT
    source_segment,
    destination_segment,
    COUNT(*) AS accounts
FROM bridge
GROUP BY source_segment, destination_segment
ORDER BY source_segment, destination_segment;
~~~

### 22.1. Kiểm tra trùng trước khi JOIN

~~~sql
SELECT
    snapshot_at,
    COUNT(*) AS snapshot_rows,
    COUNT(DISTINCT account_id) AS unique_accounts
FROM account_segment_snapshots
WHERE snapshot_at IN (
    TIMESTAMPTZ '2026-10-01 00:00:00+00',
    TIMESTAMPTZ '2026-11-01 00:00:00+00'
)
  AND definition_version = 'v1'
GROUP BY snapshot_at;
~~~

Mỗi kỳ phải có `snapshot_rows = unique_accounts` cho tập đủ điều kiện; cũng cần kiểm tra `segment_id IS NOT NULL` và chỉ thuộc A/B/C/D. Nếu một bản ghi có `quality_status != 'PASS'`, **không âm thầm lọc mất hàng** rồi biến account thành NEW/EXIT; phải xem tỷ lệ thiếu và quyết định có thể chốt snapshot hay không.

### 22.2. Tính tỷ lệ theo hàng sau khi đã có matrix

~~~sql
-- Pseudocode: full_bridge là CTE bridge của ví dụ trước.
WITH transitions AS (
    SELECT
        source_segment,
        destination_segment,
        COUNT(*) AS n
    FROM full_bridge
    GROUP BY source_segment, destination_segment
)
SELECT
    source_segment,
    destination_segment,
    n,
    n::numeric / NULLIF(
        SUM(n) OVER (PARTITION BY source_segment), 0
    ) AS transition_rate
FROM transitions
WHERE source_segment IN ('A', 'B', 'C', 'D');
~~~

Trong triển khai thực tế, `full_bridge` phải được định nghĩa trong cùng câu SQL hoặc materialized view có lineage rõ; đoạn này chỉ là **khung đọc công thức**, không phải một câu lệnh tự chạy nếu chưa có `full_bridge`.

## 23. Nhiều snapshot: lưu lịch sử thay vì chỉ trạng thái mới nhất

Một schema hợp lý:

~~~text
account_segment_snapshots
  account_id
  snapshot_at
  definition_version
  segment_id
  last_core_at
  contributors_30d
  eligible_as_of
  quality_status
  source_watermark

segment_transition_facts
  account_id
  from_snapshot_at
  to_snapshot_at
  from_segment
  to_segment
  transition_definition_version

experiment_assignments
  experiment_id
  account_id
  assignment_at
  baseline_segment
  assigned_arm
  eligible_at_assignment
~~~

Sử dụng bảng chuyển dịch như **một bảng dữ kiện dẫn xuất có version**, có thể tính lại khi snapshot được restate. Dữ liệu cần giữ được provenance, phân quyền, thời gian lưu trữ và lịch sử thay đổi định nghĩa.

### 23.1. Tìm chuỗi chuyển đổi qua nhiều kỳ

Với mỗi account có lịch sử snapshot:

1. Sắp theo `snapshot_at` đã chốt.
2. Dùng `LAG(segment_id)` để biết nhóm kỳ trước.
3. Chỉ gọi là **chuyển giữa hai kỳ liên tiếp** khi khoảng cách snapshot đúng theo lịch và không thiếu kỳ.
4. Đếm lần chuyển C→A/B, số lần rơi về C/D và số kỳ duy trì A/B.
5. Tách mới vào, tạm EXIT, trở lại quần thể khỏi đổi nhãn trong nhóm.

### 23.2. Không giả định ma trận chuyển tiếp không đổi

Mô hình Markov có thể dùng ma trận xác suất để mô phỏng:

\[
\boldsymbol\pi_{t+1}
=\boldsymbol\pi_t P,
\]

nhưng chỉ khi xác định đúng **tập trạng thái, mẫu số, giả định Markov, tính ổn định của xác suất và xử lý entry/exit**. Ma trận A/B/C/D/EXIT của bài có **NEW là nguồn nhập quần thể**, không tự là một ma trận chuyển trạng thái đóng; không được lấy bảng rồi nhân \(P^2\) và coi đó là dự báo chính xác tháng sau.

Nếu cần dự báo, kiểm tra xác suất chuyển theo mùa, tuổi account, gói, thời điểm và tác động chính sách; đánh giá trên các snapshot **chưa dùng để ước lượng**.

## 24. Từ chuyển dịch sang kế hoạch hành động

Theo dõi chuyển nhóm chỉ có ý nghĩa kinh doanh khi gắn với **quyết định và kết quả có giá trị**:

| Phát hiện từ ma trận | Câu hỏi cần điều tra | Hành động dự kiến | KPI chính cần kiểm chứng | Guardrail |
| --- | --- | --- | --- | --- |
| **C→A/B = 170** | Account quay lại vì nhu cầu tự nhiên, dự án mới hay hỗ trợ? | Hướng dẫn quay lại khi có công việc phù hợp | Core action giá trị trong 14/30 ngày của C tại thời điểm gán | Opt-out, complaints, task rác |
| **D→A/B/C = 150** | Có phải dùng theo chu kỳ dài? Có thiếu event? | Khảo sát hoặc CS có consent; có thể không can thiệp | Return to meaningful use trong 30 ngày | Chi phí liên hệ, spam, quyền riêng tư |
| **B→A = 130** | Thành viên thứ hai có thực sự tạo giá trị? | Mẫu dự án và hướng dẫn cộng tác cho B | Account có ≥2 contributor thật trong 21 ngày | Lời mời rác, error, hài lòng |
| **A→C/D = 110** | Dự án hoàn tất bình thường hay gặp ma sát? | Nghiên cứu sau dự án hoặc giải quyết lỗi | Meaningful engagement kỳ sau | Phiền nhiễu, cost, support tickets |
| **EXIT = 130** | Hủy gói hay thay eligibility/ID? | Đối soát billing và lý do EXIT trước hành động | True cancel/renewal theo đúng hợp đồng | Sai liên hệ, xử lý billing |
| **NEW = 260** | Nguồn nào mới vào paid-team và cần onboarding gì? | Hướng dẫn theo giai đoạn hội nhập | Time-to-first-value, retained core usage | Tỷ lệ bỏ onboarding, chi phí |

**Đừng ép mọi dịch chuyển thành xếp hạng “đi lên/đi xuống”**. Ví dụ B→A có thể tốt với nhóm cần cộng tác, nhưng không bắt buộc với khách có use case một người. Cần kiểm tra mục tiêu và nhu cầu cụ thể.

## 25. Thử nghiệm để chứng minh một hành động tạo ra thay đổi

Giả sử nhóm lifecycle muốn thử gửi gợi ý quay lại cho **C tại T0**. Phân khúc C có **540 account**. Cách đánh giá:

- **Randomize** theo `account_id` trong nhóm C **tại thời điểm phân bổ**, ví dụ 270 treatment và 270 control.
- **Primary** chọn trước, nên là **core action có ý nghĩa trong 30 ngày**, hoặc một outcome khách hàng đủ giá trị; không nhất thiết dùng chuyển nhãn A/B.
- **Secondary mechanism:** tỷ lệ C→A/B ở T1, time-to-next-action, số active contributors.
- **Guardrail:** spam, opt-out, số tác vụ rác, khiếu nại, support workload, tỷ lệ EXIT đúng lý do.
- **Intention-to-treat:** phân tích theo **toàn bộ C tại T0 được phân bổ**, kể cả người T1 sang nhóm khác hoặc EXIT.
- **Quality:** assignment cố định, SRM, không nhầm account ID, event đến muộn, quyền liên hệ và sự tuân thủ treatment.

### 25.1. Ví dụ split tương thích tổng C→A/B = 170

Một phép minh họa **giả định riêng** (không phải kết quả thật), được thiết kế sao cho tổng các đích C tại T1 vẫn khớp bảng:

| Nhánh đã gán ở T0 | Account | T1 thuộc A/B | T1 vẫn C | T1 thuộc D | EXIT |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Control** | 270 | **67** | 128 | 55 | 20 |
| **Treatment** | 270 | **103** | 117 | 30 | 20 |
| **Tổng** | **540** | **170** | **245** | **85** | **40** |

Tỷ lệ chuyển C→A/B:

\[
\widehat p_T=103/270\approx38{,}15\%,
\quad
\widehat p_C=67/270\approx24{,}81\%.
\]

\[
\boxed{
\widehat p_T-\widehat p_C
=\frac{103-67}{270}
\approx+13{,}33\text{ điểm phần trăm}.
}
\]

Tăng tương đối so với control:

\[
\frac{103-67}{67}\approx\boxed{+53{,}73\%}.
\]

Với giả định hai nhóm account độc lập, khoảng Wald 95% minh họa cho chênh:

\[
SE\approx\sqrt{
\frac{(103/270)(1-103/270)}{270}
+
\frac{(67/270)(1-67/270)}{270}
}
\approx0{,}03956,
\]

\[
0{,}13333\pm1{,}96(0{,}03956)
\approx\boxed{[+5{,}58;+21{,}09]\text{ điểm phần trăm}}.
\]

Ngay cả khi bảng được tạo từ một A/B hợp lệ, nó mới là **hiệu ứng của phân bổ lên outcome “thuộc A/B ở T1”**, không tự chứng minh **lợi nhuận, sử dụng bền vững hoặc lợi ích khách hàng** tăng. Phải xem primary core outcome đã chốt và guardrail. Những số ở đây chỉ là **dữ liệu học tập**, không phải kết quả đã chạy.

### 25.2. Vì sao không chỉ so account C “còn ở C” sau can thiệp?

Nếu một treatment đưa nhiều account C thành B, việc lọc “những account hiện vẫn là C” để đánh giá treatment sẽ **loại người thành công khỏi tập điều trị**. Đó là **conditioning on post-treatment outcome**, gây selection bias.

Hãy lưu `baseline_segment = C` tại T0 và phân tích theo tập đó, không cập nhật ngược nhãn baseline sau khi biết kết quả.

## 26. Python: minh họa phép tính treatment/control

Đoạn mã dùng cùng tình huống minh họa ở mục 25 và **không chạy thí nghiệm thật**:

~~~python
pilot = pd.DataFrame({
    "arm": ["control", "treatment"],
    "assigned": [270, 270],
    "to_A_or_B": [67, 103],
    "stayed_C": [128, 117],
    "to_D": [55, 30],
    "EXIT": [20, 20],
})

outcome_cols = ["to_A_or_B", "stayed_C", "to_D", "EXIT"]
assert (pilot[outcome_cols].sum(axis=1) == pilot["assigned"]).all()
np.testing.assert_array_equal(
    pilot[outcome_cols].sum(axis=0).to_numpy(),
    [170, 245, 85, 40],
)

rates = pilot["to_A_or_B"] / pilot["assigned"]
control_rate = float(rates.iloc[0])
treatment_rate = float(rates.iloc[1])
diff = treatment_rate - control_rate
relative_lift = diff / control_rate
se = np.sqrt(
    treatment_rate * (1 - treatment_rate) / 270
    + control_rate * (1 - control_rate) / 270
)
ci = (diff - 1.96 * se, diff + 1.96 * se)

assert np.isclose(diff, 36 / 270)
assert np.isclose(relative_lift, 36 / 67)
assert np.isclose(ci[0], 0.0558, atol=0.0002)
assert np.isclose(ci[1], 0.2109, atol=0.0002)
print({
    "treatment_to_AB": treatment_rate,
    "control_to_AB": control_rate,
    "difference_pp": 100 * diff,
    "relative_lift_percent": 100 * relative_lift,
    "approx_95ci_pp": [100 * x for x in ci],
})
~~~

**Lưu ý:** `assert` đúng số học không thay thế kiểm tra **ngẫu nhiên hóa, sample ratio mismatch, tracking completeness, clustering, multiple testing và hành vi sau đó**. Trong dữ liệu sản xuất, muốn khẳng định tác động phải bảo đảm thiết kế đánh giá đúng và giả định cần thiết.

## 27. Dashboard theo dõi dịch chuyển nên trình bày gì?

Một dashboard tốt có thể gồm:

### 27.1. Tầng tổng quan

- Quy mô và tỷ trọng A/B/C/D tại mỗi snapshot; tách **count** khỏi **%**.
- Tỷ lệ NEW/EXIT của population, có nhãn **“eligibility entry/exit”**, không gắn nhãn “signup/churn” sai.
- Khoảng cách snapshot và ngày chốt, `definition_version`, chất lượng nguồn.

### 27.2. Tầng luồng account

- Ma trận **T0→T1** có hàng A/B/C/D/NEW, cột A/B/C/D/EXIT.
- Mỗi ô có **số account**; chế độ khác có **% theo hàng** hoặc **% theo cột**, ghi rõ mẫu số.
- Đường chéo nhóm ổn định; phân biệt chuyển nhóm và EXIT.
- Bảng đối soát stock–flow cho từng nhóm.

### 27.3. Tầng hành động

- Theo dõi tập **baseline segment tại thời điểm assignment**, không lọc theo nhóm hiện tại.
- Core actions có ý nghĩa, retention/renewal đúng định nghĩa, time-to-value.
- So treatment/control hoặc holdout phù hợp; khoảng bất định và guardrail.
- Tách trạng thái **“chưa đủ ngày theo dõi”** khỏi outcome không xảy ra.

### 27.4. Biểu đồ nào phù hợp?

- **Heatmap transition matrix** khi cần so hàng/cột; ghi nhãn mẫu số.
- **Sankey/alluvial** để xem luồng, nhưng cần có NEW/EXIT và chiều cao tương ứng số account; tránh khiến luồng ảo do cohort thay đổi.
- **Line chart** cho tỷ trọng các nhóm qua các snapshot hoàn chỉnh.
- **Small multiples** cho nhóm nguồn cụ thể để tránh quá nhiều đường chồng lấp.

Chỉ vẽ stacked area A/B/C/D qua thời gian sẽ cho biết cơ cấu, **không cho biết từng account đã đi từ đâu sang đâu**.

## 28. Các kiểm tra chất lượng bắt buộc trước khi báo cáo

| Kiểm tra | Kết quả cần có | Hậu quả nếu sai |
| --- | --- | --- |
| Đúng **one row per account/snapshot** | Uniqueness `(snapshot_at, account_id)` | Nối nhiều–nhiều, thổi phồng chuyển nhóm. |
| Cùng **version quy tắc** | T0/T1 dùng A/B/C/D cùng nghĩa | Đổi logic tạo migration giả. |
| Đúng **as-of features** | Không dùng event sau mốc chụp | Data leakage. |
| Đủ **watermark/backfill** | Event của cửa sổ đã chốt | Account bị chuyển C/D giả vì thiếu log. |
| Khóa định danh ổn định | Merge/split có lineage, không nhầm ID | Một account cũ thành NEW + EXIT. |
| Quần thể đủ điều kiện | Billing/team/consent được tách đúng | EXIT nhầm churn, NEW nhầm signup. |
| Null/unknown có chính sách | UNKNOWN không bị ép D | Sai đánh giá rủi ro. |
| Các tổng khớp | 2400 −130 +260 =2530 | Sai phép JOIN hoặc thiếu dữ liệu. |
| Row rate cộng 1 | Mỗi nhóm nguồn đi đúng một đích | Gán nhiều nhãn hoặc bỏ sót. |
| Số biến động hợp lý | Drift được xem theo source/platform | Gán lỗi tracking thành hành vi thật. |
| Cửa sổ thời gian đồng nhất | T0/T1 cùng 7/30 ngày, UTC, boundary | Account đổi nhóm do cấu hình khác. |
| Theo dõi hành động đúng grain | Assignment lưu theo account và baseline | Lọc theo nhóm hậu can thiệp. |
| Privacy và nhóm nhỏ | Phân quyền, không lộ ID, ngưỡng công bố | Rò rỉ hoặc suy dữ liệu cá nhân. |

### 28.1. Một bất biến không đủ

Tổng dòng và cột khớp **không chứng minh dữ liệu đúng về mặt ngữ nghĩa**. Nếu nhiều account bị thay ID nhưng số NEW/EXIT cân đối, phép đối soát vẫn có thể khớp. Phải bổ sung đối soát **identity, billing, event semantics và thay đổi version**.

## 29. Những lỗi diễn giải thường gặp

1. **So 900 A với 910 A rồi kết luận chỉ 10 account chuyển vào A**, bỏ qua nhiều dòng ra/vào.
2. **Thấy A tăng count rồi khẳng định A tăng tỷ trọng**, dù 37,50% → 35,97%.
3. **Lấy tỷ lệ theo cột làm tỷ lệ theo hàng**, ví dụ dùng B→A / toàn A T1 thay vì / toàn B T0.
4. **Đếm NEW là người đăng ký mới**, dù có khách cũ nâng gói.
5. **Đếm EXIT là churn thật**, dù có đổi gói, mất eligibility hoặc đổi ID.
6. **Bỏ NEW/EXIT khỏi bảng** khiến tổng chỉ còn matched mà báo như toàn population.
7. **Gọi tỷ lệ giữ cùng nhóm là retention trả phí**, mặc dù đổi nhãn không nhất thiết rời sản phẩm.
8. **Xem A/B/C/D là thang tốt–xấu tuyệt đối**, bỏ qua nhu cầu solo, chu kỳ dự án và đặc điểm sử dụng.
9. **Cộng chuyển từ C/D sang A/B rồi cho là tác động của chiến dịch**, không có đối chứng.
10. **Chỉ phân tích account còn xuất hiện ở T1** khi mục tiêu là cả tập T0, bỏ qua EXIT selection bias.
11. **Dùng dữ liệu tương lai để tính segment tại T0**, tạo leakage.
12. **Thay ngưỡng 7/30 ngày hoặc core event giữa kỳ** mà không version.
13. **Ghép theo user_id hoặc email** khi quyết định và billing theo account, tạo trùng danh tính.
14. **So ma trận 7 ngày với 31 ngày** mà bỏ qua độ dài quan sát.
15. **Coi việc ở hai đầu đều nhóm A là chưa từng rời A**, bỏ lỡ các lần đổi nhãn giữa kỳ.
16. **Dùng ma trận tháng này làm xác suất chuyển bất biến mãi mãi** mà chưa kiểm tra stationarity, entry/exit.
17. **Lấy total count của Sankey làm tỷ lệ** khi có NEW/EXIT làm tổng union khác population T1.
18. **Coi chưa đủ ingestion là không có core action**, làm nhóm C/D tăng giả.
19. **Lọc lại nhóm C sau treatment rồi đo hiệu quả nhóm C**, vô tình bỏ các account chuyển lên.
20. **Dùng migration thay cho primary business outcome**, bỏ qua chất lượng hành động, doanh thu và tác dụng phụ.

## 30. Bài tập vận dụng

**Bài 1–16** sử dụng đúng **ma trận 2.400 tài khoản T0 / 2.530 tài khoản T1** trong mục 6. **Bài 17–20** là tình huống độc lập hoặc minh họa thử nghiệm nêu rõ, không cộng thêm người vào ma trận chính.

1. Nêu đơn vị phân tích, hai thời điểm chốt và ý nghĩa bốn nhóm A/B/C/D. Vì sao phải giữ cùng definition version?
2. Tính số account xuất hiện ở cả hai snapshot; xác nhận phương trình tồn đầu + NEW − EXIT = tồn cuối.
3. Tổng góc phải ma trận là 2.660. Tại sao **không** dùng 2.660 làm mẫu số tỷ trọng A tại T1?
4. Tính tỷ trọng A tại T0 và T1, cùng chênh lệch theo điểm phần trăm. Count A thay đổi ra sao?
5. Tính tỷ lệ **B→A** và **C→A/B** với mẫu số là **nhóm tại T0**.
6. Tính tỷ lệ **C→A/B** trên tập C còn đủ điều kiện tại T1. Tại sao khác bài 5?
7. Tính tỷ lệ **D→A/B/C** và số account D vẫn là D.
8. Tính tổng số account giữ nguyên nhóm A/B/C/D và tỷ lệ trên **matched accounts**.
9. Tính tỷ lệ chuyển A/B/C/D trên matched accounts; sao khác tỷ lệ không giữ nhãn khi dùng toàn T0?
10. Tính tỷ lệ EXIT chung và EXIT riêng của A, B, C, D. Có thể gọi tỷ lệ này là churn không?
11. Đối soát số A tại T1 bằng tồn đầu, chuyển ra, EXIT, chuyển vào và NEW.
12. Đối soát số B tại T1, chỉ rõ số NEW vào B.
13. Tính H→L, L→H, H→EXIT và NEW→H với H=A/B, L=C/D; giải thích vì sao H ở T1 nhiều hơn H ở T0.
14. Tính tỷ lệ H trong hai quần thể T0/T1; có chứng minh account cũ được cải thiện không?
15. Trong 910 account A tại T1, bao nhiêu account đến từ **B**, bao nhiêu từ **NEW**, và tỷ lệ của chúng trên toàn A T1?
16. Vì sao dữ liệu hai snapshot không chứng minh một account A tại cả T0 và T1 đã ở A liên tục toàn bộ tháng?
17. **Tình huống độc lập:** account X có chuỗi **C→B→C**, account Y **D→C→B** qua ba tháng. Ai duy trì cải thiện liên tục? Cần đo gì ngoài nhãn?
18. **Tình huống độc lập:** một account vẫn trả phí nhưng chuyển từ team sang gói cá nhân tại T1. Có thể ghi EXIT trong ma trận paid-team không? Có nên gọi churn toàn sản phẩm không?
19. **Tình huống thử nghiệm minh họa ở mục 25:** control 67/270 và treatment 103/270 chuyển C→A/B. Tính hai tỷ lệ, chênh pp, uplift tương đối và nêu hai giới hạn của kết luận.
20. Viết báo cáo 4–6 câu cho quản lý gồm: **stock-flow T0→T1**, tỷ trọng A, tỷ lệ dịch chuyển C→A/B, giới hạn nguyên nhân và hành động kiểm chứng.

### Tự đối chiếu

1. Unit là **account_id** team trả phí. T0 **01/10/2026 00:00 UTC**, T1 **01/11/2026 00:00 UTC**. A/B có core action trong 7 ngày (A ≥2 contributors/30d, B <2); C 7≤recency<30; D recency≥30 hoặc không có event đáng tin trong 30 ngày. Version ổn định để tránh chuyển nhãn do sửa logic.
2. Matched \(2400-130=2530-260=\boxed{2270}\). Tồn cuối \(2400-130+260=\boxed{2530}\).
3. **2.660** là hợp hai population (kể cả EXIT); tỷ trọng A tại T1 dùng **910/2530**, không phải 910/2660.
4. A T0 \(900/2400=\boxed{37,50\%}\); T1 \(910/2530\approx\boxed{35,97\%}\). Count **+10**, share khoảng **−1,53 pp**.
5. B→A \(130/600\approx\boxed{21,67\%}\); C→A/B \((55+115)/540=170/540\approx\boxed{31,48\%}\).
6. Chỉ C còn ở population T1 là \(540-40=500\), nên \(170/500=\boxed{34,00\%}\). Mẫu số **loại 40 EXIT**, khác định nghĩa tỷ lệ trên toàn C đầu kỳ.
7. D→A/B/C \(15+40+95=150\), \(150/360\approx\boxed{41,67\%}\). Có **180** account D→D.
8. Đường chéo \(620+310+245+180=\boxed{1355}\). Trong matched, \(1355/2270\approx\boxed{59,69\%}\).
9. Chuyển nhãn trong matched \(2270-1355=\boxed{915}\), \(915/2270\approx\boxed{40,31\%}\). Nếu toàn T0, còn **130 EXIT**, nhưng không phải thay A/B/C/D; khác mẫu số và loại outcome.
10. Tổng EXIT \(130/2400\approx\boxed{5,42\%}\). A \(35/900\approx3,89\%\), B \(25/600\approx4,17\%\), C \(40/540\approx7,41\%\), D \(30/360\approx8,33\%\). Đây là EXIT **khỏi paid-team eligible**, chưa chắc churn thực.
11. \(900-(135+85+25)-35+(130+55+15)+90=\boxed{910}\).
12. \(600-(130+95+40)-25+(135+115+40)+95=\boxed{695}\). NEW vào B là **95**.
13. H→L: \(110+135=\boxed{245}\). L→H: \(170+55=\boxed{225}\). H→EXIT: \(35+25=\boxed{60}\). NEW→H: \(90+95=\boxed{185}\). \(1500-245+225-60+185=\boxed{1605}\).
14. H T0 \(1500/2400=\boxed{62,50\%}\); T1 \(1605/2530\approx\boxed{63,44\%}\), tăng **0,94 pp**. Không chứng minh hiệu quả với account cũ: net chuyển H↔L **−20**, có NEW/EXIT và thay cơ cấu.
15. B→A **130/910≈14,29%**; NEW→A **90/910≈9,89%** của nhóm A tại T1. Mẫu số khác tỷ lệ B→A trên nguồn B.
16. Account có thể đã vào C/D rồi quay lại A trong tháng; chỉ có trạng thái **ở hai mốc**, thiếu lịch sử giữa kỳ.
17. X quay lại C nên **không duy trì** cải thiện theo nhãn; Y đi D→C→B qua hai lần chụp, nhưng cần kiểm tra core action thật, kỳ sử dụng, độ bền thêm kỳ và tác động kinh doanh, không chỉ thứ tự chữ cái.
18. **Có**, vì không còn thuộc **quần thể team trả phí** tại T1. **Không** mặc định là churn toàn sản phẩm khi vẫn dùng và trả phí gói cá nhân.
19. Control \(67/270\approx\boxed{24,81\%}\); treatment \(103/270\approx\boxed{38,15\%}\); risk difference \(36/270\approx\boxed{+13,33\text{ pp}}\); relative uplift \(36/67\approx\boxed{+53,73\%}\). Giới hạn: dữ liệu giả định, cần kiểm tra randomization/attrition và outcome C→A/B **không tự là lợi nhuận hoặc duy trì giá trị bền vững**.
20. Ví dụ: “Trong dữ liệu giả định, có **2.400 account team trả phí** tại T0, **130 rời quần thể**, **260 mới gia nhập**, nên T1 có **2.530 account**. Nhóm A tăng từ **900 lên 910 account** nhưng tỷ trọng giảm từ **37,50% xuống 35,97%**. Trong 540 account C tại T0, **170 (31,48%)** thuộc A/B tại T1, trong khi 40 đã rời quần thể. Ma trận cho thấy chuyển dịch quan sát chứ **chưa chứng minh can thiệp nào gây ra**, và EXIT không mặc định churn. Đề xuất đối soát data và billing, theo dõi giá trị sử dụng nhiều kỳ, sau đó thử hỗ trợ quay lại cho nhóm C với holdout/A/B, primary core outcome và guardrail.”

## Ghi nhớ

**Theo dõi chuyển dịch phân khúc phải theo dõi chính các đơn vị qua thời gian, không chỉ so hai biểu đồ tỷ trọng.** Hãy khóa **account grain, population as-of, định nghĩa A/B/C/D, feature windows và snapshot version**; ghép bằng khóa ổn định để dựng **T0→T1** có **NEW/EXIT**, sau đó đối soát **tồn đầu − chuyển ra − EXIT + chuyển vào + NEW = tồn cuối**. Trong ví dụ **2.400 account T0**, có **130 EXIT, 260 NEW và 2.530 account T1**; **1.355** trong **2.270 matched account** giữ nguyên nhóm và **915** đổi nhãn. Nhóm A tăng **900→910** nhưng giảm tỷ trọng **37,50%→35,97%**; vì vậy một thay đổi ở snapshot **không đồng nghĩa một hiệu ứng do chính sách**. Khi ra quyết định, luôn ghi **mẫu số, đường chuyển, giới hạn dữ liệu, outcome giá trị, guardrail và phương án đối chứng**; chỉ khi có bằng chứng phù hợp mới diễn giải sự dịch chuyển là kết quả cải thiện thực sự.
