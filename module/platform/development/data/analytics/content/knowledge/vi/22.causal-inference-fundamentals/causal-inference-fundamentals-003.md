# Potential outcomes và vấn đề không quan sát đồng thời hai kết quả

## 1. Câu hỏi nhân quả khác câu hỏi mô tả ở điểm nào?

Trong **DATA_ANALYTICS**, doanh nghiệp thường quan sát thấy người dùng được tiếp cận một tính năng có tỷ lệ hoàn tất booking cao hơn người không tiếp cận. Kết quả mô tả đó có thể có ích, nhưng chưa trả lời câu hỏi mà người quản lý thực sự quan tâm: **“Nếu chúng ta bật tính năng cho một người dùng thay vì không bật, khả năng hoàn tất booking của chính người đó thay đổi thế nào?”**

Hai câu sau không tương đương:

- **Mô tả/association:** Người thấy gợi ý tìm sản phẩm có tỷ lệ booking confirmed cao hơn người không thấy gợi ý **15 điểm phần trăm**.
- **Nhân quả/causal effect:** Nếu áp dụng chính sách hiển thị gợi ý thay vì không hiển thị cho **cùng quần thể mục tiêu**, xác suất booking confirmed **do chính chính sách** sẽ thay đổi bao nhiêu?

Để trả lời câu thứ hai cần tưởng tượng **hai kết quả tiềm năng** của cùng một đối tượng: kết quả **nếu được can thiệp** và kết quả **nếu không được can thiệp**. Đây là khung **potential outcomes**, còn gọi là khung Neyman–Rubin.

Trở ngại nền tảng: ở một thời điểm và với một can thiệp được định nghĩa rõ, **mỗi người chỉ trải qua một trạng thái can thiệp**, nên ta không thể quan sát cả hai kết quả tiềm năng cho cùng người trong cùng điều kiện. Vấn đề này được gọi là **fundamental problem of causal inference**.

Sau bài học, bạn có thể:

1. Định nghĩa treatment, unit, outcome, thời điểm và hai kết quả tiềm năng \(Y_i(1),Y_i(0)\).
2. Phân biệt **kết quả được quan sát** với **counterfactual không quan sát được**.
3. Tính ATE, ATT, ATC từ một mô phỏng mà người biên soạn biết cả hai kết quả; giải thích vì sao dữ liệu thật không cho làm như vậy.
4. Phân rã chênh lệch quan sát thành tác động và sai lệch chọn nhóm trong một ví dụ.
5. Hiểu điều kiện nhận diện nhờ ngẫu nhiên hóa hoặc, thận trọng hơn, các giả định dữ liệu quan sát.
6. Dùng Python/R để tự đối chiếu phép tính, kiểm tra các hạn chế và viết kết luận kinh doanh phù hợp.

## 2. Đặt “hợp đồng nhân quả” trước khi nhìn dữ liệu

Tình huống học tập **hoàn toàn giả định**: một nền tảng đặt thuê cân nhắc hiển thị một **khối gợi ý danh mục phù hợp** ngay đầu phiên tìm kiếm. Mục tiêu là tăng xác suất người dùng có **ít nhất một booking confirmed trong 7 ngày** sau phiên đủ điều kiện.

| Thành phần | Định nghĩa trong ví dụ |
| --- | --- |
| **Đơn vị** | Một người dùng đủ điều kiện, xác định bằng user_id; một lần gia nhập nghiên cứu/người |
| **Can thiệp \(Z=1\)** | Hiển thị khối gợi ý theo một phiên bản giao diện và quy tắc phân phối đã chốt |
| **Đối chứng \(Z=0\)** | Giữ giao diện gốc, không có khối gợi ý |
| **Thời điểm \(t_0\)** | Trước khi phiên đủ điều kiện bắt đầu và trước khi can thiệp được gán |
| **Kết quả \(Y\)** | 1 nếu người dùng có ≥1 booking confirmed hợp lệ trong 7 ngày từ \(t_0\); ngược lại 0, khi đã đủ cửa sổ |
| **Population / target** | Người dùng đủ điều kiện mà chính sách định áp dụng; ví dụ nhỏ là một quần thể hữu hạn giả định gồm 8 người |
| **Estimand chính** | Chênh lệch xác suất confirmed nếu **tất cả** được hiển thị so với nếu **tất cả** không được hiển thị: ATE |
| **Dữ liệu phụ trợ** | Các đặc điểm **trước can thiệp** như nguồn truy cập, mức hoạt động trước phiên, khách mới/cũ |
| **Giới hạn** | Không tự suy kết quả cho mọi thị trường, mọi phiên bản giao diện, hoặc tác động lên doanh thu chưa đo |

**Tại sao phải chốt cửa sổ 7 ngày?** Người dùng chưa đủ bảy ngày theo dõi không được tự gán **Y=0** vì chưa thấy booking. Cần phân biệt *chưa xảy ra kết quả đã được xác minh* với *chưa đủ thời gian/nguồn để quan sát kết quả*. Nếu một người có ba booking confirmed, outcome nhị phân ở đây vẫn là **1**, không phải **3**.

**Tại sao phải nói “hiển thị”, không nói mơ hồ “tiếp xúc tính năng”?** Một chính sách **được gán hiển thị** khác với việc người dùng **thực sự nhìn thấy, bấm vào hoặc sử dụng** khối gợi ý. Hai loại treatment có cơ chế tuân thủ, chọn lọc và estimand khác nhau; phải chọn rõ ngay từ đầu.

## 3. Hai kết quả tiềm năng của mỗi người dùng

Với người dùng \(i\), đặt:

\[
Y_i(1)=\text{kết quả trong 7 ngày nếu hiển thị khối gợi ý},
\]

\[
Y_i(0)=\text{kết quả trong 7 ngày nếu giữ giao diện gốc}.
\]

Vì outcome là nhị phân, \(Y_i(1),Y_i(0)\in\{0,1\}\). **Tác động nhân quả cá thể** được định nghĩa:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

| Kiểu kết quả tiềm năng | \(Y_i(0)\) | \(Y_i(1)\) | \(\tau_i\) | Cách diễn giải |
| --- | ---: | ---: | ---: | --- |
| Chỉ confirmed khi có gợi ý | 0 | 1 | **+1** | Gợi ý có lợi cho kết quả nhị phân của người này |
| Confirmed trong cả hai trạng thái | 1 | 1 | **0** | Không thay đổi outcome nhị phân |
| Chưa confirmed ở cả hai trạng thái | 0 | 0 | **0** | Không thay đổi outcome nhị phân |
| Chỉ confirmed khi không có gợi ý | 1 | 0 | **−1** | Gợi ý có hại cho outcome của người này |

Tác động cá thể không nhất thiết cùng dấu. Một gợi ý có thể giúp người đang phân vân, nhưng lại khiến một người đã có chủ đích mua bị phân tâm. **Không tự áp đặt giả định monotonicity \(Y_i(1)\ge Y_i(0)\)** nếu không có lý do vững chắc.

Một người có \(\tau_i=0\) trong biến kết quả nhị phân **không có nghĩa trải nghiệm, giá trị đơn hay thời gian đặt thuê không đổi**. Nó chỉ nói về outcome cụ thể “có ít nhất một booking confirmed trong 7 ngày”.

## 4. Fundamental problem: không thể nhìn cả \(Y_i(1)\) và \(Y_i(0)\)

Gọi \(Z_i\in\{0,1\}\) là trạng thái **thực tế được gán**. Với giả định **consistency** và định nghĩa can thiệp rõ ràng, kết quả quan sát:

\[
\boxed{
Y_i^{\mathrm{obs}}
=Z_iY_i(1)+(1-Z_i)Y_i(0).
}
\]

Kết quả **không quan sát được** (counterfactual):

\[
Y_i^{\mathrm{mis}}
=(1-Z_i)Y_i(1)+Z_iY_i(0).
\]

| Nếu người dùng… | Quan sát được | Không quan sát được |
| --- | --- | --- |
| **Được gợi ý** \(Z_i=1\) | \(Y_i(1)\) | \(Y_i(0)\): cùng người ấy sẽ làm gì **nếu không gợi ý** |
| **Không được gợi ý** \(Z_i=0\) | \(Y_i(0)\) | \(Y_i(1)\): cùng người ấy sẽ làm gì **nếu có gợi ý** |

Đây **không phải lỗi thiếu cột do pipeline**: ngay cả hệ thống log hoàn hảo cũng không cho thấy trạng thái phản thực của cùng một người trong cùng một thế giới, cùng thời điểm và điều kiện khác đều giữ nguyên. Phỏng vấn lại người đó, nhìn hành vi hôm sau hoặc cho họ trải nghiệm phiên bản khác ở thời điểm sau **không tự tạo lại** kết quả phản thực của lần đầu.

**Mấu chốt:** ta có thể **định nghĩa** \(\tau_i\) nhưng thường **không nhận diện được \(\tau_i\) riêng lẻ** từ một lần quan sát. Suy luận nhân quả tìm cách ước lượng **trung bình hoặc phân bố của tác động trong quần thể** dưới một thiết kế và những giả định đủ mạnh, thay vì cố “điền” kết quả phản thực thật của từng người.

## 5. Bảng “thấy cả hai thế giới” chỉ dành cho mô phỏng minh họa

Để học phép tính, giả sử người biên soạn có **quyền nhìn toàn bộ hai kết quả tiềm năng** trong một vũ trụ mô phỏng gồm tám người. Đây là **bảng oracle giả định**, **không phải bảng có thể trích xuất từ dữ liệu thực**.

| Người | \(Y_i(0)\) | \(Y_i(1)\) | \(\tau_i\) | Gán thực tế \(Z_i\) | \(Y_i^{obs}\) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **R01** | 0 | 1 | **+1** | 1 | **1** |
| **R02** | 0 | 1 | **+1** | 1 | **1** |
| **R03** | 1 | 1 | **0** | 1 | **1** |
| **R04** | 1 | 0 | **−1** | 1 | **0** |
| **R05** | 0 | 1 | **+1** | 0 | **0** |
| **R06** | 1 | 1 | **0** | 0 | **1** |
| **R07** | 0 | 0 | **0** | 0 | **0** |
| **R08** | 0 | 1 | **+1** | 0 | **0** |
| **Tổng** | **3** | **6** | **+3** | **4 được gợi ý** | **4 confirmed** |

**Ba lưu ý:**

1. Hai cột \(Y_i(0),Y_i(1)\) được **tác giả bài học dựng sẵn**. Trong nghiên cứu thật, người phân tích chỉ có **Z và Y_obs**, không được phép dùng cột tiềm năng không quan sát để huấn luyện/đánh giá như đó là nhãn sự thật.
2. Bốn người đầu được gán treatment, bốn người cuối ở control. **Ví dụ gán nhóm ban đầu không được giả định ngẫu nhiên**; chúng ta sẽ dùng chính nó để phân biệt chênh lệch quan sát và tác động thật của vũ trụ mô phỏng.
3. Bảng chỉ có 8 người nên nhằm dạy **logic**, không phải tạo một ước lượng đáng tin cho quần thể khách hàng thật. Không suy rộng từ bảng giả định tới người dùng Rental App.

## 6. Những gì một analyst thực sự nhìn thấy

Nếu không có quyền truy cập hai thế giới mô phỏng, dữ liệu phân tích có dạng:

| Người | Được gợi ý \(Z\) | Confirmed trong 7 ngày \(Y^{obs}\) | Kết quả phản thực |
| --- | ---: | ---: | --- |
| R01 | 1 | 1 | **Không quan sát được** |
| R02 | 1 | 1 | **Không quan sát được** |
| R03 | 1 | 1 | **Không quan sát được** |
| R04 | 1 | 0 | **Không quan sát được** |
| R05 | 0 | 0 | **Không quan sát được** |
| R06 | 0 | 1 | **Không quan sát được** |
| R07 | 0 | 0 | **Không quan sát được** |
| R08 | 0 | 0 | **Không quan sát được** |

Từ bảng quan sát, ta tính được:

\[
\bar Y^{obs}_{Z=1}=\frac34=75\%,\qquad
\bar Y^{obs}_{Z=0}=\frac14=25\%,
\]

\[
\boxed{\Delta_{\mathrm{quan\ sát}}=75\%-25\%
=\mathbf{+50\ điểm\ phần\ trăm}.}
\]

**Không được tự gọi +50 điểm phần trăm là ATE.** Tử số/mẫu số đều đúng, nhưng bảng quan sát không cho biết **nếu R01–R04 không nhận gợi ý thì họ sẽ thế nào**, hoặc **nếu R05–R08 được gợi ý thì họ sẽ thế nào**.

Các kiểm tra dữ liệu cần làm ngay cả trước câu hỏi nhân quả: user_id duy nhất, trạng thái gán tại \(t_0\), outcome đủ 7 ngày, nguồn complete, không có hai phiên bản treatment lẫn nhau, không có các event confirmed lặp được tính như nhiều người thành công.

## 7. Các đại lượng nhân quả: ATE, ATT, ATC và CATE

Khung potential outcomes phân biệt **đối tượng mà ta muốn lấy trung bình tác động**:

| Estimand | Ký hiệu | Định nghĩa | Câu hỏi |
| --- | --- | --- | --- |
| **Average Treatment Effect** | ATE | \(E[Y(1)-Y(0)]\) | Trung bình nếu **toàn bộ quần thể mục tiêu** nhận treatment so với không nhận |
| **Average Treatment Effect on the Treated** | ATT | \(E[Y(1)-Y(0)\mid Z=1]\) | Trung bình tác động đối với **những người đã được gán treatment** |
| **Average Treatment Effect on Controls** | ATC | \(E[Y(1)-Y(0)\mid Z=0]\) | Trung bình tác động nếu những người đang ở control được nhận treatment |
| **Conditional ATE** | CATE(x) | \(E[Y(1)-Y(0)\mid X=x]\) | Tác động trung bình trong **nhóm có đặc điểm X trước can thiệp** |
| **Individual Treatment Effect** | ITE | \(Y_i(1)-Y_i(0)\) | Tác động đối với **chính người i**, thường không quan sát trực tiếp được |

Với quần thể hữu hạn \(N\) người, ATE là:

\[
\tau_{\mathrm{ATE}}=
\frac1N\sum_{i=1}^{N}[Y_i(1)-Y_i(0)].
\]

Nếu outcome nhị phân, ATE có đơn vị **chênh lệch xác suất** hay **điểm phần trăm**. Ví dụ ATE = 0,10 nghĩa là xác suất confirmed trung bình tăng **10 điểm phần trăm**, không phải tăng 10% tương đối.

### Khi nào estimand cần đổi?

- Nếu chính sách được triển khai cho **mọi người dùng đủ điều kiện**, ATE của quần thể ấy thường sát câu hỏi.
- Nếu nhóm chỉ muốn biết hiệu quả trên **những người thực sự đã nhận lời mời**, ATT hay ITT theo tập được gán có thể hữu ích hơn.
- Nếu muốn mở rộng từ nhóm đang chưa được hiển thị sang nhóm mới, ATC hoặc CATE của nhóm mục tiêu có thể phù hợp.
- Nếu chính sách tương lai áp cho một **quần thể khác** dữ liệu nghiên cứu, phải giải quyết bài toán **transportability/khả năng chuyển kết quả**, không tự gán ATE của mẫu hiện tại cho quần thể mới.

## 8. Tính tay estimand trong vũ trụ mô phỏng

Vì tác giả biết toàn bộ oracle table, có thể tính **tác động thật của tám người giả định**:

\[
\tau_i=(1,1,0,-1,1,0,0,1).
\]

**ATE:**

\[
\tau_{\mathrm{ATE}}
=\frac{1+1+0-1+1+0+0+1}{8}
=\frac38=\boxed{37,50\ \text{điểm phần trăm}}.
\]

**ATT cho R01–R04 (bốn người được gán treatment):**

\[
\tau_{\mathrm{ATT}}
=\frac{1+1+0-1}{4}
=\frac14=\boxed{25,00\ \text{điểm phần trăm}}.
\]

**ATC cho R05–R08 (bốn người ở control):**

\[
\tau_{\mathrm{ATC}}
=\frac{1+0+0+1}{4}
=\frac24=\boxed{50,00\ \text{điểm phần trăm}}.
\]

ATE là trung bình có trọng số của ATT và ATC theo tỷ trọng nhóm trong **chính quần thể hữu hạn**:

\[
\tau_{\mathrm{ATE}}
=\frac48\times0,25+\frac48\times0,50
=0,375.
\]

Trong mô phỏng này **ATE = +37,5 đpt**, trong khi chênh lệch nhóm quan sát **+50 đpt**. Như vậy, một bảng chéo có tử/mẫu số chính xác vẫn **chưa tự bằng** câu trả lời nhân quả.

**Đừng nhầm đây là cách tính trên dữ liệu thực:** các cột \(Y(0)\) và \(Y(1)\) của cùng người là kiến thức **oracle mô phỏng**. Nếu không có giả định nhận diện, các tác động thật trên không thể rút ra từ bảng chỉ có \(Z,Y^{obs}\).

## 9. Phân rã chênh lệch quan sát: ATT và selection bias

Với dữ liệu quan sát thỏa **consistency**, ta có đồng nhất thức:

\[
\begin{aligned}
E[Y\mid Z=1]-E[Y\mid Z=0]
&=E[Y(1)\mid Z=1]-E[Y(0)\mid Z=0]\\
&=\underbrace{E[Y(1)-Y(0)\mid Z=1]}_{\mathrm{ATT}}\\
&\quad+\underbrace{
E[Y(0)\mid Z=1]-E[Y(0)\mid Z=0]
}_{\mathrm{chênh\ lệch\ nền\ /\ selection\ bias}}.
\end{aligned}
\]

Trong oracle table:

- Tỷ lệ **nếu không treatment** của nhóm đang được gán treatment: \((0+0+1+1)/4=\mathbf{50\%}\).
- Tỷ lệ **nếu không treatment** của nhóm control: \((0+1+0+0)/4=\mathbf{25\%}\).
- **Selection bias theo baseline phản thực:** 50% − 25% = **+25 đpt**.
- **ATT thật:** +25 đpt.

Vậy:

\[
\boxed{\Delta_{\mathrm{quan\ sát}}
=50\ \mathrm{đpt}
=ATT\ (25\ \mathrm{đpt})
+\mathrm{selection\ bias}\ (25\ \mathrm{đpt}).}
\]

Trong bảng này, những người được gán treatment đã có **khả năng xác nhận cao hơn khi không có gợi ý**. Một phần chênh lệch quan sát đến từ **ai được chọn**, không phải chỉ từ gợi ý.

### Vì sao không nói chênh lệch trừ ATE cũng bằng 25 đpt?

Selection-bias decomposition trên lấy **ATT** làm mục tiêu. Ở ví dụ:

\[
\Delta_{\mathrm{quan\ sát}}-ATE=50-37,5
=\mathbf{12,5\ đpt},
\]

khác **25 đpt** vì **ATT = 25 đpt** còn **ATE = 37,5 đpt**. Viết đầy đủ:

\[
\Delta_{\mathrm{quan\ sát}}-ATE
=(ATT-ATE)+\mathrm{selection\ bias}
=(-12,5)+25=12,5\ \mathrm{đpt}.
\]

Một nghiên cứu quan sát thật **không có hai cột tiềm năng để tính trực tiếp phần selection bias**. Phân rã là công cụ tư duy; để nhận diện các thành phần, cần thiết kế và giả định bổ sung.

## 10. Không giả định thêm thì dữ liệu quan sát cho biết được đến đâu?

Với outcome nhị phân và **chỉ tám người cố định** trong bảng quan sát ở mục 6, ta biết:

- **3 người** được treatment và có \(Y(1)=1\).
- **1 người** ở control và có \(Y(0)=1\).
- **4 kết quả \(Y(1)\)** của nhóm control và **4 kết quả \(Y(0)\)** của nhóm treatment hoàn toàn không quan sát được.

Nếu **không áp đặt giả định về giá trị các phản thực** ngoài việc chúng là 0 hoặc 1:

\[
\frac38\le \bar Y(1)\le\frac78,
\]

vì 3 thành công điều trị đã quan sát, 4 kết quả điều trị phản thực chưa biết.

Tương tự:

\[
\frac18\le\bar Y(0)\le\frac58.
\]

Do đó, **bounds không giả định thêm** cho ATE của đúng tám người là:

\[
\boxed{
-\frac14\le ATE\le\frac34,
\quad\text{tức }[-25;\,+75]\ \mathrm{đpt}.
}
\]

Độ rộng rất lớn và chứa cả tác động âm, không tác động và tác động dương. ATE oracle thật của mô phỏng **+37,5 đpt** nằm trong khoảng này. Đây không phải một **95% confidence interval**; nó là **khoảng giá trị hợp logic** với dữ liệu thiếu phản thực và kết quả nhị phân, không đưa ra xác suất phủ.

**Giới hạn quan trọng:** bounds chỉ là minh họa cho **tám người hữu hạn**. Nếu muốn suy ra quần thể lớn hơn, còn cần xét cơ chế chọn mẫu, độ bất định lấy mẫu và điều kiện chuyển kết quả. Bounds cũng thay đổi khi có thêm những giả định được biện hộ, chẳng hạn giả định tác động không âm — nhưng không được tự thêm giả định chỉ để khoảng hẹp.

## 11. Ngẫu nhiên hóa giải quyết được vấn đề gì?

Trong một A/B test hợp lệ, gán can thiệp \(Z\) bằng cơ chế ngẫu nhiên **trước khi outcome phát sinh**. Khi thiết kế đúng, tình trạng treatment **không phụ thuộc có hệ thống** vào các kết quả tiềm năng:

\[
Z\ \perp\!\!\!\perp\ (Y(0),Y(1))
\]

theo phân phối ngẫu nhiên hóa, hoặc phiên bản có điều kiện khi randomize theo block/stratum.

Với **complete randomization** cố định số người ở hai nhánh, chênh lệch trung bình quan sát giữa treatment và control là **ước lượng không chệch theo ngẫu nhiên hóa** của ATE hữu hạn:

\[
\boxed{
E_Z[
\bar Y^{obs}_{Z=1}-\bar Y^{obs}_{Z=0}
]=ATE.
}
\]

Chữ \(E_Z\) ở đây là **kỳ vọng qua các lần gán nhóm có thể xảy ra**, giữ nguyên hai kết quả tiềm năng của từng người. Điều đó **không nói** rằng chênh lệch của **một lần thử nghiệm cụ thể chắc chắn bằng ATE**.

### Vì sao A/B test vẫn có chênh lệch ngẫu nhiên?

Nếu lấy đúng tám người trong bảng mô phỏng và **gán ngẫu nhiên đúng bốn người vào treatment**, có \(\binom84=\mathbf{70}\) cách gán đồng xác suất. Chênh lệch quan sát có thể khác nhau giữa các cách gán. Trung bình của **70 chênh lệch** đúng bằng ATE hữu hạn **0,375**; chênh lệch của cách gán R01–R04 treatment **0,50** không bằng ATE, dù một cách gán đó *cũng có thể* xuất hiện khi randomize.

**Bài học:** randomization loại bỏ selection bias **theo kỳ vọng của thiết kế**, không làm mất biến động mẫu hay trả lại counterfactual cho từng người.

### Những gì ngẫu nhiên hóa không tự sửa

- Kết quả bị mất theo nhóm hoặc cửa sổ quan sát chưa hoàn tất.
- Người dùng tương tác và ảnh hưởng lẫn nhau (interference).
- Nhiều phiên bản treatment bị trộn lẫn, tracking được triển khai khác hai nhánh.
- Một người xuất hiện ở cả nhóm vì hệ thống identity hoặc phân bổ sai.
- Vi phạm tuân thủ: được gán treatment nhưng không thực sự nhận/nhìn thấy.
- Phân tích nhiều lần, dừng thử nghiệm theo p-value không có kế hoạch hoặc chuyển primary metric hậu nghiệm.

## 12. ITT: được gán treatment khác với thực sự sử dụng

Trong thử nghiệm sản phẩm, nên phân biệt ba biến:

- **\(Z\):** người dùng được **gán** hiển thị gợi ý.
- **\(D\):** người dùng **thực sự nhận/tiếp xúc/sử dụng** gợi ý, tùy định nghĩa.
- **\(Y\):** outcome sau khi gán.

**Intention-to-treat (ITT)** thường là tác động của **chính sách gán/đề nghị treatment**, so outcome giữa các nhóm theo **Z ban đầu**, kể cả có người không sử dụng. Trong một RCT phù hợp, so sánh theo Z bảo toàn đặc tính ngẫu nhiên hóa.

Không nên chỉ chọn những người thực sự **bấm gợi ý** rồi so với người không bấm: hành vi bấm xảy ra **sau gán nhóm** và có thể liên quan mạnh tới ý định mua. Cách so “clickers vs non-clickers” thường không còn là so hai nhóm được randomize.

Nếu mục tiêu là tác động của **thực sự tiếp nhận treatment** (treatment-on-the-treated/complier effect), cần thêm giả định hoặc thiết kế đặc thù, chẳng hạn phân tích **instrumental variables** khi có điều kiện phù hợp. Không tự gọi tỷ lệ chênh lệch clickers là ATT nhân quả.

Trong ví dụ chính, \(Z\) được hiểu là **đã hiển thị theo chính sách** và tuân thủ giả định; không có cột click. Mọi phép tính ở đây bám đúng định nghĩa ấy.

## 13. SUTVA, consistency và thời điểm: định nghĩa để \(Y(1),Y(0)\) có nghĩa

**Stable Unit Treatment Value Assumption (SUTVA)** thường gắn với hai ý chính:

1. **Không có phiên bản ẩn của treatment** làm kết quả thay đổi mà ta lại dùng chung nhãn “có gợi ý”. Nếu màu sắc, vị trí, logic gợi ý và quyền truy cập khác nhau, có thể đang có nhiều treatment.
2. **Không có interference giữa đơn vị:** treatment của người A không làm kết quả của B thay đổi trong cách định nghĩa \(Y_i(z)\) chỉ phụ thuộc vào \(z_i\).

**Consistency** nối kết quả quan sát với kết quả tiềm năng tương ứng nếu treatment thực nhận khớp định nghĩa: khi \(Z_i=z\), \(Y_i^{obs}=Y_i(z)\).

### Ví dụ interference trong nền tảng đặt thuê

Khối gợi ý có thể làm nhiều khách tập trung vào cùng một sản phẩm có số lượng giới hạn. Nếu người A đặt hết hàng, người B có thể **không còn hàng để booking**, kể cả B được gán control. Khi đó kết quả của B phụ thuộc không chỉ vào \(Z_B\) mà còn vào cách gán treatment cho người khác.

Trong tình huống này, có thể cần **potential outcomes theo vector gán treatment** \(Y_i(\mathbf Z)\), hoặc thiết kế **cluster randomization / saturation design / exposure mapping** phù hợp. Không dùng mô hình hai thế giới \(Y_i(1),Y_i(0)\) đơn giản rồi bỏ qua sự phụ thuộc chỉ vì dữ liệu rất lớn.

### Tính thời gian

Can thiệp phải được gán **trước** khi kết quả phát sinh; các biến dùng để điều chỉnh confounding phải được quan sát **trước treatment** nếu mục tiêu là hiệu ứng tổng. Không dùng số sản phẩm đã xem sau khi hiện gợi ý làm “đặc điểm ban đầu” để giải thích vì sao một người được gợi ý.

## 14. DAG: nhìn thấy confounder, mediator và collider

**Directed Acyclic Graph (DAG)** là cách mô tả giả thuyết về quan hệ nhân quả, giúp quyết định biến nào nên/không nên điều chỉnh. Nó **không tự chứng minh** giả thuyết nhân quả là đúng.

Giả sử:

- \(X\): mức hoạt động hoặc ý định mua đo **trước phiên**.
- \(Z\): chính sách được gán hiển thị gợi ý.
- \(M\): số sản phẩm người dùng xem **sau khi thấy gợi ý**.
- \(Y\): có booking confirmed trong 7 ngày.

~~~mermaid
flowchart LR
    X["Ý định mua trước phiên (X)"] --> Z["Hiển thị gợi ý (Z)"]
    X --> Y["Confirmed trong 7 ngày (Y)"]
    Z --> Y
    Z --> M["Sản phẩm xem sau gợi ý (M)"]
    M --> Y
~~~

Trong một **nghiên cứu quan sát** mà Z phụ thuộc X, đường \(Z\leftarrow X\rightarrow Y\) tạo **confounding**. Nếu \(X\) được đo đầy đủ và giả định còn lại hợp lệ, điều chỉnh X có thể giúp nhận diện hiệu ứng của Z.

Ngược lại, \(M\) nằm **sau Z** trên con đường \(Z\rightarrow M\rightarrow Y\). Nếu muốn **tổng tác động của gợi ý**, điều chỉnh M một cách máy móc có thể chặn một phần hiệu ứng thật hoặc tạo sai lệch khác; muốn ước lượng **direct effect** cần một estimand và những giả định trung gian riêng.

### Collider: “chỉ giữ người đã bấm gợi ý” có thể gây sai lệch

Giả sử một chỉ báo \(C\) là “đã mở trang sản phẩm”, chịu ảnh hưởng **cả từ Z lẫn một yếu tố ẩn U** (ví dụ nhu cầu có sẵn). U cũng ảnh hưởng Y:

~~~mermaid
flowchart LR
    Z["Hiển thị gợi ý (Z)"] --> C["Đã mở trang sản phẩm (C)"]
    U["Nhu cầu tiềm ẩn (U)"] --> C
    U --> Y["Confirmed (Y)"]
~~~

Ở đây C là **collider** trên đường \(Z\rightarrow C\leftarrow U\). Lọc hoặc điều chỉnh C có thể mở một liên hệ giả giữa Z và U, rồi từ U tới Y, **ngay cả khi Z ban đầu ngẫu nhiên hóa**.

**Không có danh sách “biến kiểm soát càng nhiều càng tốt”.** Biến trước/sau treatment, giả thuyết DAG, mục tiêu **total effect** hay một hiệu ứng khác quyết định tập điều chỉnh phù hợp.

## 15. Dữ liệu quan sát: điều kiện nào cho phép nhận diện hiệu ứng?

Nếu không randomize, người dùng có thể được gợi ý theo kênh, lịch sử mua, thiết bị hay mức quan tâm. Một cách nhận diện ATE từ dữ liệu quan sát cần các giả định:

### 15.1. Conditional exchangeability / ignorability

\[
(Y(0),Y(1))\ \perp\!\!\!\perp\ Z\mid X.
\]

Sau khi đã điều kiện trên một bộ biến **trước treatment \(X\)** đủ để khử confounding, việc nhận gợi ý không còn liên hệ với hai kết quả tiềm năng. Đây là một **giả định mạnh, thường không thể kiểm chứng đầy đủ** chỉ từ bảng quan sát, vì có thể có confounder không đo.

### 15.2. Positivity / overlap

\[
0<P(Z=1\mid X=x)<1
\]

với các giá trị x thuộc quần thể mục tiêu cần nhận diện hiệu ứng. Nếu tất cả khách VIP luôn được gợi ý còn tất cả khách mới không bao giờ được gợi ý, dữ liệu không có nhóm so sánh trong cùng phân khúc; hồi quy hoặc propensity score không thể tự “tạo” bằng chứng ở vùng thiếu overlap.

### 15.3. Consistency và no interference

Biến Z phải chỉ tới một can thiệp đủ rõ, outcome quan sát đúng khi nhận can thiệp, và treatment giữa các đơn vị không tác động chéo theo cách mô hình đã bỏ qua.

### 15.4. Chất lượng đo lường và cơ chế chọn mẫu

X và outcome cần đúng định nghĩa, được đo đủ và không có sai lệch chọn vào bộ dữ liệu. Ví dụ nếu chỉ lưu người **đã có booking** thì không thể ước lượng xác suất có booking của mọi người dùng đủ điều kiện — người không booking đã bị loại khỏi mẫu.

**Điều chỉnh bằng regression, matching hay propensity score không chứng minh ignorability đúng.** Các phương pháp là cách tính sau khi đã đặt giả định nhận diện; chúng không loại bỏ được confounding không quan sát chỉ nhờ thuật toán.

## 16. Công thức g-formula: điều chỉnh đúng phân bố biến trước can thiệp

Khi consistency, conditional exchangeability và positivity phù hợp, có thể nhận diện:

\[
E[Y(z)]=E_X\big[E[Y\mid Z=z,X]\big].
\]

Do đó:

\[
\boxed{
ATE=
E_X\big[
E[Y\mid Z=1,X]-E[Y\mid Z=0,X]
\big].
}
\]

Công thức nói: so hai trạng thái treatment/control **tại cùng mức X**, rồi lấy trung bình theo **phân phối X của quần thể mục tiêu**. Nếu thiếu một trạng thái trong một nhóm X hoặc kết quả quan sát có các confounder ẩn, công thức vẫn có thể được viết nhưng **không đủ cơ sở áp dụng**.

Một cách triển khai đơn giản với X phân loại là **direct standardization**. Nếu X liên tục, có thể dùng mô hình outcome hoặc phương pháp linh hoạt khác; phải xét overfitting, vùng overlap và cách đánh giá mô hình.

## 17. Ví dụ độc lập: tỷ lệ thô khác tỷ lệ chuẩn hóa theo phân khúc

Xét một dữ liệu **hoàn toàn giả định khác**, không cộng vào bảng 8 người. Quần thể trong ví dụ có hai nhóm **ý định mua trước phiên: cao/thấp**. Mỗi người chỉ có một outcome quan sát, không biết kết quả tiềm năng còn lại.

| Ý định trước phiên \(X\) | Z | Số người | Confirmed | Tỷ lệ confirmed |
| --- | --- | ---: | ---: | ---: |
| **Cao** | Có gợi ý | **90** | **72** | **80%** |
| **Cao** | Không gợi ý | **10** | **7** | **70%** |
| **Thấp** | Có gợi ý | **10** | **2** | **20%** |
| **Thấp** | Không gợi ý | **90** | **9** | **10%** |

### Nếu chỉ so hai nhóm Z

- Treatment: \(72+2=74\) confirmed trên \(90+10=100\) người → **74%**.
- Control: \(7+9=16\) confirmed trên \(10+90=100\) người → **16%**.
- **Chênh lệch thô = 74% − 16% = +58 đpt**.

Nhưng **90% người treatment thuộc nhóm ý định cao**, còn **90% người control thuộc nhóm ý định thấp**. Hai nhóm có cơ cấu người dùng rất khác nhau.

### Nếu so trong từng phân khúc

- Ý định cao: **80% − 70% = +10 đpt**.
- Ý định thấp: **20% − 10% = +10 đpt**.

Giả sử quần thể mục tiêu có **50% ý định cao và 50% ý định thấp**, chuẩn hóa hai trạng thái trên cùng cơ cấu:

\[
\widehat p_{1,\mathrm{std}}
=0,5\times0,80+0,5\times0,20
=0,50,
\]

\[
\widehat p_{0,\mathrm{std}}
=0,5\times0,70+0,5\times0,10
=0,40,
\]

\[
\boxed{\widehat\Delta_{\mathrm{std}}
=50\%-40\%=\mathbf{+10\ đpt}.}
\]

**Chênh lệch thô +58 đpt và chênh lệch chuẩn hóa +10 đpt là hai thống kê khác nhau.** Chênh lệch chuẩn hóa chỉ có thể được **diễn giải nhân quả** nếu \(X\) thực sự đủ để giải quyết confounding, positivity và các giả định liên quan thỏa, đồng thời đây đúng là quần thể đích.

Ngay cả khi mỗi phân khúc có cả hai nhóm, số người control ý định cao chỉ **10** và treatment ý định thấp chỉ **10**; ước lượng trong các ô nhỏ có độ bất định đáng kể. **Có overlap về mặt logic** chưa có nghĩa overlap đủ tốt để ước lượng chính xác.

## 18. IPTW và doubly robust: những cách thực hiện, không phải giấy phép suy nhân quả

Một cách khác dưới các giả định nhận diện là dùng **propensity score**:

\[
e(X)=P(Z=1\mid X).
\]

Với mục tiêu ATE và treatment nhị phân, một ước lượng IPTW có dạng:

\[
\widehat\mu_1=
\frac{\sum_i Z_iY_i/e(X_i)}
{\sum_iZ_i/e(X_i)},
\qquad
\widehat\mu_0=
\frac{\sum_i(1-Z_i)Y_i/[1-e(X_i)]}
{\sum_i(1-Z_i)/[1-e(X_i)]},
\]

\[
\widehat{ATE}_{\mathrm{IPTW}}=\widehat\mu_1-\widehat\mu_0.
\]

Đây là phiên bản **Hajek normalized weighting**; một ước lượng Horvitz–Thompson thường có mẫu số \(N\) thay vì tổng trọng số ước lượng. Hai cách có đặc tính mẫu hữu hạn khác nhau.

**Vấn đề thực hành:**

- Nếu \(e(X)\) gần 0 hoặc 1, trọng số có thể rất lớn và làm ước lượng bất ổn.
- Phải kiểm tra **overlap, phân phối trọng số, effective sample size, standardized mean differences trước/sau trọng số**.
- Không chọn clipping/trimming vì kết quả có lợi; trimming có thể **đổi quần thể mục tiêu** và estimand.
- Propensity score phải chỉ dựa trên **biến trước treatment** phù hợp với DAG, không dùng mediator hay outcome tương lai.
- Một mô hình dự báo Z rất tốt không tự chứng minh mô hình causal adjustment tốt: dự báo phân nhóm và cân bằng confounder là mục tiêu khác nhau.

**Doubly robust estimators** như AIPW kết hợp mô hình kết quả \(E[Y\mid Z,X]\) và propensity score. Dưới các điều kiện lý thuyết thích hợp (trong đó có ignorability/positivity), một số estimator có tính **nhất quán** nếu ít nhất một trong hai **nuisance models** được chỉ định đúng. Điều này **không** có nghĩa phương pháp chống được confounder không đo, lỗi xác định treatment hay vi phạm overlap.

Ở giai đoạn nhập môn, **bảng phân khúc và chuẩn hóa trực tiếp** là cách tốt để hiểu logic trước khi dùng thư viện causal ML.

## 19. Vì sao so “trước và sau” không tự giải quyết phản thực?

Một người dùng có booking ở tuần sau khi bật gợi ý nhưng không có booking tuần trước. Ta chỉ quan sát **hai thời điểm**, không phải hai kết quả tiềm năng **cùng thời điểm**:

\[
Y_{i,\mathrm{sau}}(1)
\quad\text{và}\quad
Y_{i,\mathrm{trước}}(0)
\]

không phải cặp \(Y_i(1),Y_i(0)\) theo định nghĩa giữ bối cảnh cố định. Trong khoảng thời gian ấy có thể có mùa vụ, thay đổi ngân sách quảng cáo, sản phẩm mới, nhu cầu khác hoặc hiệu ứng học tập.

**Before–after difference** có thể hữu ích để mô tả xu hướng nhưng không tự là tác động nhân quả. Các thiết kế như **difference-in-differences, regression discontinuity, interrupted time series, instrumental variables** có thể nhận diện những estimand khác nhau **khi giả định riêng của từng thiết kế có cơ sở**.

Ví dụ DiD đòi kiểm tra và biện hộ **giả định xu hướng song song** phù hợp; không chỉ thêm một biến tương tác “post×treated” vào hồi quy rồi mặc định nhận diện được hiệu ứng.

## 20. Dị biệt tác động: ATE dương không có nghĩa mọi người hưởng lợi

Trong oracle table tám người:

- **4 người** có \(\tau_i=+1\).
- **3 người** có \(\tau_i=0\).
- **1 người** có \(\tau_i=-1\).
- ATE vẫn bằng **+37,5 đpt**.

Do đó, một chính sách có ATE dương vẫn có thể khiến **một phân khúc chịu tác động bất lợi**. Đánh giá tính khả thi có thể cần xem **CATE theo đặc điểm trước can thiệp**, tác động lên mục tiêu khác (doanh thu, khiếu nại, trải nghiệm) và các rủi ro vận hành.

**Không nhầm CATE với ITE.** Một mô hình ước lượng tác động điều kiện trung bình \(E[\tau\mid X=x]\) không chứng minh biết đúng \(\tau_i\) của từng người cụ thể có cùng X. Những người giống nhau về dữ liệu đo được có thể vẫn khác về kết quả phản thực không quan sát.

Với số lượng mẫu ít, ước lượng CATE theo nhiều nhóm rất không ổn định. Nếu thử hàng chục phân khúc rồi chỉ công bố nhóm có hiệu ứng lớn, cần cảnh báo **multiple testing, model selection và overfitting**.

## 21. Thiết kế thực nghiệm: unit, ITT, sai số chuẩn và giả định

Khi có thể triển khai A/B test, một kế hoạch cơ bản nên xác định:

| Vấn đề | Quy tắc cần chốt |
| --- | --- |
| **Randomization unit** | Người dùng, thiết bị, cửa hàng hay cụm? Phải khớp cơ chế spillover và câu hỏi |
| **Eligibility** | Định nghĩa trước khi randomize; không lọc theo outcome sau treatment |
| **Treatment policy** | Phiên bản gợi ý, tiêu chí hiển thị, fallback khi lỗi |
| **Primary outcome** | Confirmed trong 7 ngày với cùng định nghĩa ở hai nhánh |
| **Cửa sổ và thời điểm chốt** | Chỉ đánh giá cohort đủ thời gian; watermark và nhãn đã đối soát |
| **Phân bổ** | Cơ chế ngẫu nhiên hóa, tỷ lệ phân bổ và block/strata nếu có |
| **Compliance** | Ghi cả assignment và exposure, nhưng ITT theo assignment ban đầu |
| **Power/MDE** | Hiệu ứng nhỏ nhất có ý nghĩa kinh doanh, cỡ mẫu và dự kiến nonresponse |
| **Suy luận** | SE/CI theo randomization unit, xét cluster nếu ngẫu nhiên hóa theo cụm |
| **Monitoring** | Sample ratio mismatch, imbalance, lỗi logging, guardrail và can thiệp đồng thời |

Trong RCT đơn vị độc lập, chênh lệch mean có thể ước lượng tác động trung bình của **việc được gán**. Trong thiết kế complete randomization hữu hạn, một ước lượng bảo thủ thông dụng cho phương sai là:

\[
\widehat{\operatorname{Var}}(\widehat\tau)
=\frac{s_1^2}{n_1}+\frac{s_0^2}{n_0},
\]

trong đó \(s_z^2\) là phương sai mẫu của outcome **quan sát** trong nhánh z. Công thức Neyman hữu hạn chính xác còn có thành phần liên quan phương sai của các tác động cá thể \(S_\tau^2/N\) **không thể trực tiếp quan sát**, nên công thức thông dụng thường có tính bảo thủ dưới điều kiện phù hợp.

**Không áp nguyên SE RCT cho dữ liệu quan sát chỉ vì hai nhóm có kích thước bằng nhau.** Với randomization theo cụm, việc dùng số người thay số cụm làm đơn vị độc lập có thể đánh giá thấp SE. Với chỉ 8 người, xấp xỉ chuẩn và khoảng tin cậy dễ rất kém ổn định; ví dụ chính không dùng để phát biểu một “95% CI thực nghiệm” cho doanh nghiệp.

## 22. Python: vũ trụ giả định có hai potential outcomes

Mã sau **tự chứa dữ liệu** và sử dụng hai cột tiềm năng **chỉ vì đây là mô phỏng phục vụ giảng dạy**. Trong dữ liệu nghiên cứu thật, không có cách tự tạo hai cột này từ cùng một lần quan sát rồi kiểm chứng như nhãn sự thật.

~~~python
import numpy as np
import pandas as pd

# ORACLE: chỉ người tạo mô phỏng biết cả y0 lẫn y1.
toy = pd.DataFrame({
    "user_id": [f"R{i:02d}" for i in range(1, 9)],
    "z": [1, 1, 1, 1, 0, 0, 0, 0],
    "y0": [0, 0, 1, 1, 0, 1, 0, 0],
    "y1": [1, 1, 1, 0, 1, 1, 0, 1],
})

assert len(toy) == 8
assert toy["user_id"].is_unique
assert toy[["z", "y0", "y1"]].isin([0, 1]).all().all()

# Outcome quan sát theo trạng thái Z thực tế.
toy["y_obs"] = np.where(
    toy["z"].eq(1), toy["y1"], toy["y0"]
)
toy["ite_oracle"] = toy["y1"] - toy["y0"]

# Bảng có thể được analyst nhìn trong dữ liệu thật:
observed_only = toy[["user_id", "z", "y_obs"]].copy()
assert "y0" not in observed_only.columns
assert "y1" not in observed_only.columns
assert "ite_oracle" not in observed_only.columns

# Chỉ người mô phỏng tính được TRUE ATE/ATT/ATC từ oracle.
ate_oracle = toy["ite_oracle"].mean()
att_oracle = toy.loc[toy["z"].eq(1), "ite_oracle"].mean()
atc_oracle = toy.loc[toy["z"].eq(0), "ite_oracle"].mean()

# Chỉ từ bảng quan sát, tính được CHÊNH LỆCH NHÓM.
rates = observed_only.groupby("z")["y_obs"].agg(
    ["size", "sum", "mean"]
)
naive_diff = rates.loc[1, "mean"] - rates.loc[0, "mean"]

assert rates.loc[1, "size"] == 4
assert rates.loc[0, "size"] == 4
assert rates.loc[1, "sum"] == 3
assert rates.loc[0, "sum"] == 1
assert np.isclose(ate_oracle, 3 / 8)
assert np.isclose(att_oracle, 1 / 4)
assert np.isclose(atc_oracle, 2 / 4)
assert np.isclose(naive_diff, 1 / 2)

print("OBSERVED ONLY:")
print(observed_only)
print("Observed group rates:")
print(rates)
print("Naive observed difference:", naive_diff)
print("ORACLE values, NOT available in real observational data:")
print({
    "ate": ate_oracle,
    "att": att_oracle,
    "atc": atc_oracle,
})
~~~

**Điểm cần đọc:** bảng **observed_only** không thể tự tính ATE vì mỗi người thiếu một kết quả phản thực. Nếu thấy một thư viện cho ra “individual treatment effect” cho mọi người, đó thường là **ước lượng theo mô hình**, không phải nhãn ground truth đã được đo.

### Kiểm tra selection bias trong mô phỏng

~~~python
import numpy as np

# CHỈ ORACLE cho phép nhìn y0 của người đang ở treatment.
baseline_treated = toy.loc[toy["z"].eq(1), "y0"].mean()
baseline_control = toy.loc[toy["z"].eq(0), "y0"].mean()
selection_bias_oracle = baseline_treated - baseline_control

assert np.isclose(baseline_treated, 0.5)
assert np.isclose(baseline_control, 0.25)
assert np.isclose(selection_bias_oracle, 0.25)
assert np.isclose(
    naive_diff, att_oracle + selection_bias_oracle
)
assert np.isclose(
    naive_diff - ate_oracle,
    (att_oracle - ate_oracle) + selection_bias_oracle
)

print("ATT + selection bias = observed difference:",
      att_oracle, "+", selection_bias_oracle, "=",
      naive_diff)
~~~

Chính **baseline_treated** là đại lượng **không quan sát được** trong nghiên cứu thật; không được trình bày selection_bias_oracle như một con số mà pipeline thực tế có thể tính trực tiếp.

## 23. Python: ngẫu nhiên hóa lặp lại trên cùng tám người giả định

Ta có thể **liệt kê tất cả 70 cách gán đúng bốn người vào treatment** để xem tính chất không chệch theo ngẫu nhiên hóa. Cột y0/y1 tiếp tục chỉ tồn tại trong mô phỏng.

~~~python
from itertools import combinations
import numpy as np

y0 = toy["y0"].to_numpy()
y1 = toy["y1"].to_numpy()
N = len(toy)
treated_n = 4
randomization_diffs = []

for treated_indices in combinations(range(N), treated_n):
    z = np.zeros(N, dtype=int)
    z[list(treated_indices)] = 1
    y_observed = np.where(z == 1, y1, y0)
    diff = y_observed[z == 1].mean() \
           - y_observed[z == 0].mean()
    randomization_diffs.append(diff)

randomization_diffs = np.asarray(randomization_diffs)
assert len(randomization_diffs) == 70  # C(8,4).
assert np.isclose(randomization_diffs.mean(), ate_oracle)
assert np.isclose(ate_oracle, 0.375)

print("Số phép gán:", len(randomization_diffs))
print("Kỳ vọng chênh lệch qua ngẫu nhiên hóa:",
      randomization_diffs.mean())
print("ATE oracle:", ate_oracle)
print("Min/max của chênh lệch trong các cách gán:",
      randomization_diffs.min(), randomization_diffs.max())
~~~

**Diễn giải:** không cần nhìn hiệu ứng cá thể trong nghiên cứu thật để randomize; chúng được dùng **chỉ để chứng minh tính chất của thiết kế** trong mô phỏng. Khác biệt quan sát ở mỗi cách gán có thể khác ATE, nhưng kỳ vọng qua tất cả các cách gán bằng ATE dưới các điều kiện thiết kế.

Đoạn code không chứng minh tám người thực sự trong ví dụ chính đã được chọn ngẫu nhiên. Một **kết quả số trùng** với một cách gán ngẫu nhiên có thể vẫn do quy tắc chọn nhóm quan sát; phải xem **cơ chế phân bổ thực tế**.

## 24. Python: chuẩn hóa theo biến trước treatment trên một bảng khác

Ví dụ dưới đây **độc lập với bảng tám người**. Các dòng là **tổng hợp theo ý định trước phiên × treatment**, không phải các potential outcomes cá thể.

~~~python
import numpy as np
import pandas as pd

strata = pd.DataFrame({
    "intent_before": ["high", "high", "low", "low"],
    "z": [1, 0, 1, 0],
    "n_users": [90, 10, 10, 90],
    "n_confirmed": [72, 7, 2, 9],
})
strata["rate"] = (
    strata["n_confirmed"] / strata["n_users"]
)

assert strata["n_users"].sum() == 200
assert strata["n_confirmed"].sum() == 90
assert np.all(strata["n_confirmed"] <= strata["n_users"])

by_z = strata.groupby("z").agg(
    n=("n_users", "sum"),
    confirmed=("n_confirmed", "sum"),
)
by_z["rate"] = by_z["confirmed"] / by_z["n"]
raw_diff = by_z.loc[1, "rate"] - by_z.loc[0, "rate"]
assert np.isclose(by_z.loc[1, "rate"], 0.74)
assert np.isclose(by_z.loc[0, "rate"], 0.16)
assert np.isclose(raw_diff, 0.58)

# So cùng hai trạng thái ở từng mức X, rồi áp trọng số
# của QUẦN THỂ MỤC TIÊU 50% high, 50% low.
within_x = strata.pivot(
    index="intent_before", columns="z", values="rate"
)
target_x = {"high": 0.5, "low": 0.5}
standard_treat = sum(
    weight * within_x.loc[x, 1]
    for x, weight in target_x.items()
)
standard_control = sum(
    weight * within_x.loc[x, 0]
    for x, weight in target_x.items()
)
standard_diff = standard_treat - standard_control

assert np.isclose(standard_treat, 0.50)
assert np.isclose(standard_control, 0.40)
assert np.isclose(standard_diff, 0.10)

print("Raw difference:", raw_diff)
print("Standardized difference:", standard_diff)
print("Within-stratum association:")
print(within_x)
~~~

**Quan trọng:** code cho **chênh lệch chuẩn hóa**, chưa tự chứng minh đó là hiệu ứng nhân quả. Muốn gọi kết quả +10 đpt là ATE cần giả định không còn confounding sau khi điều chỉnh X, consistency, positivity và quần thể đích phù hợp.

Trong báo cáo thật, nên tính thêm số người và khoảng bất định của từng ô, xem propensity score/overlap và thực hiện kiểm tra độ nhạy với **unmeasured confounding**.

## 25. R tự chứa: đọc potential outcomes và chênh lệch quan sát

Ví dụ sau độc lập về môi trường công cụ nhưng dùng **đúng tám người** của oracle table. R chỉ được phép nhìn cả hai potential outcomes **vì đang tạo mô phỏng dạy học**.

~~~r
toy <- data.frame(
  user_id = sprintf("R%02d", 1:8),
  z = c(1, 1, 1, 1, 0, 0, 0, 0),
  y0 = c(0, 0, 1, 1, 0, 1, 0, 0),
  y1 = c(1, 1, 1, 0, 1, 1, 0, 1)
)

stopifnot(
  nrow(toy) == 8L,
  !anyDuplicated(toy$user_id),
  all(toy$z %in% c(0, 1)),
  all(toy$y0 %in% c(0, 1)),
  all(toy$y1 %in% c(0, 1))
)

toy$y_obs <- ifelse(toy$z == 1, toy$y1, toy$y0)
toy$ite_oracle <- toy$y1 - toy$y0

# Đây là bảng THẬT SỰ QUAN SÁT ĐƯỢC từ một nghiên cứu tương tự:
observed_only <- toy[c("user_id", "z", "y_obs")]
naive_diff <- mean(observed_only$y_obs[observed_only$z == 1]) -
  mean(observed_only$y_obs[observed_only$z == 0])

# Các giá trị sau chỉ tính được vì có ORACLE mô phỏng:
ate <- mean(toy$ite_oracle)
att <- mean(toy$ite_oracle[toy$z == 1])
atc <- mean(toy$ite_oracle[toy$z == 0])
selection_bias <- mean(toy$y0[toy$z == 1]) -
  mean(toy$y0[toy$z == 0])

stopifnot(
  isTRUE(all.equal(naive_diff, 0.5)),
  isTRUE(all.equal(ate, 3 / 8)),
  isTRUE(all.equal(att, 1 / 4)),
  isTRUE(all.equal(atc, 1 / 2)),
  isTRUE(all.equal(selection_bias, 1 / 4)),
  isTRUE(all.equal(naive_diff, att + selection_bias))
)

print(observed_only)
print(c(
  naive = naive_diff,
  ate_oracle = ate,
  att_oracle = att,
  atc_oracle = atc,
  selection_bias_oracle = selection_bias
))
~~~

Sự tương đương về mặt số học giữa R/Python không thay thế việc chứng minh **estimand được nhận diện**. Phần khó nhất của suy luận nhân quả không phải câu lệnh tính mean, mà là **thiết kế và các giả định giúp kết quả quan sát đại diện cho phản thực**.

## 26. Bài tập độc lập: tính tác động thật và chênh lệch quan sát

### Đề bài A

Một nghiên cứu **giả định khác**, không được cộng vào ví dụ tám người, có sáu cá thể. Dữ liệu **oracle chỉ dành cho người học**:

| Người | Gán \(Z\) | \(Y(0)\) | \(Y(1)\) |
| --- | ---: | ---: | ---: |
| **T01** | 1 | 0 | 1 |
| **T02** | 1 | 1 | 1 |
| **T03** | 1 | 1 | 0 |
| **C01** | 0 | 0 | 1 |
| **C02** | 0 | 0 | 0 |
| **C03** | 0 | 1 | 1 |

Yêu cầu:

1. Tính tác động cá thể \(\tau_i\), **ATE, ATT và ATC**.
2. Tạo cột \(Y^{obs}\) theo trạng thái Z thực tế.
3. Tính tỷ lệ quan sát của treatment và control, rồi tính chênh lệch thô.
4. Phân rã chênh lệch thô thành **ATT và selection bias theo baseline \(Y(0)\)**.
5. Nếu người học chỉ nhận bảng \(Z,Y^{obs}\), những đại lượng nào **không thể tính trực tiếp**?
6. Có thể gọi chênh lệch nhóm là tác động của feature nếu Z được phân theo ý định mua trước phiên, không ngẫu nhiên không?

### Đề bài B: xác định estimand và giả định

Một nền tảng muốn bật gợi ý cho **tất cả người dùng đủ điều kiện trong tháng tới**, nhưng nguồn hiện tại chủ yếu gồm **khách thường xuyên**, còn người dùng mới hiếm khi được bật gợi ý.

1. Đâu là **quần thể đích** và estimand hợp lý nếu phải chọn chính sách toàn hệ thống?
2. Vì sao có thể có vấn đề **positivity** ở nhóm khách mới?
3. Nếu dùng lượt **click gợi ý** như treatment sau khi phân bổ A/B, những rủi ro gì xảy ra?
4. Nếu số confirmed được ghi nhận trong bảy ngày nhưng cohort mới chỉ theo dõi hai ngày, có nên mã hóa chưa booking là \(Y=0\) không?
5. Nếu nhiều khách được gợi ý cùng một sản phẩm có một món hàng duy nhất, giả định nào có thể thất bại?

Tự làm trước khi mở phần đối chiếu bên dưới; **không dùng các đáp án để xây giả định mới sau khi xem kết quả**.

## 27. Tự đối chiếu bài tập

### Đáp án A

**1. Tác động cá thể theo thứ tự hàng**:

\[
\tau=(+1,0,-1,+1,0,0).
\]

Tổng = +1, nên:

\[
ATE=\frac16\approx\mathbf{+16,67\ đpt}.
\]

ATT của T01–T03 = \((1+0-1)/3=\mathbf{0}\). ATC của C01–C03 = \((1+0+0)/3=\mathbf{+33,33\ đpt}\). Kiểm tra:

\[
ATE=\frac36 ATT+\frac36 ATC
=0,5\times0+0,5\times\frac13
=\frac16.
\]

**2. Bảng quan sát theo Z:**

| Người | Z | \(Y^{obs}\) | Phản thực không thấy |
| --- | ---: | ---: | --- |
| T01 | 1 | 1 | \(Y(0)\) |
| T02 | 1 | 1 | \(Y(0)\) |
| T03 | 1 | 0 | \(Y(0)\) |
| C01 | 0 | 0 | \(Y(1)\) |
| C02 | 0 | 0 | \(Y(1)\) |
| C03 | 0 | 1 | \(Y(1)\) |

**3. Chênh lệch thô:** treatment **2/3 = 66,67%**, control **1/3 = 33,33%**, chênh **+33,33 đpt**.

**4. Selection bias theo baseline:** trung bình \(Y(0)\) trong nhóm treatment = \((0+1+1)/3=2/3\); trong control = \((0+0+1)/3=1/3\); chênh **+1/3**. ATT = 0, nên:

\[
\Delta_{\mathrm{quan\ sát}}
=ATT+\mathrm{selection\ bias}
=0+\frac13=\frac13.
\]

**5. Từ \(Z,Y^{obs}\) thôi**, không biết tác động thật cá thể, ATE, ATT, ATC hoặc selection bias phản thực. Có thể tính chênh lệch quan sát và dùng thiết kế/giả định để **ước lượng** một estimand; không suy trực tiếp các cột oracle bị ẩn.

**6. Không**. Khi quy tắc gán nhóm liên quan tới ý định mua trước phiên, các nhóm có thể khác ở baseline, nên chênh lệch quan sát **không tự là tác động nhân quả**.

### Đáp án B

1. Quần thể đích là **toàn bộ người dùng đủ điều kiện của chính sách tháng tới** theo định nghĩa đã chốt; estimand thường là **ATE của chính sách trên quần thể ấy**, có thể cần hiệu ứng riêng theo khách mới/cũ và cân nhắc khả năng vận chuyển kết quả.
2. Nếu hầu như không có khách mới nhận gợi ý, thiếu nhóm so sánh treatment trong phân khúc ấy; propensity score gần 0, mô hình phải ngoại suy.
3. Click xảy ra sau randomization và chịu ảnh hưởng ý định người dùng; so clickers/non-clickers có thể phá tính ngẫu nhiên và tạo post-treatment selection bias. ITT theo assignment ban đầu là điểm xuất phát tốt hơn cho câu hỏi chính sách.
4. **Không.** Phải đợi đủ bảy ngày và source complete hoặc dùng mô hình phù hợp với dữ liệu chưa trưởng thành/censored theo một estimand khác.
5. **No interference** có thể sai: treatment của người này làm thay đổi tồn kho và outcome của người khác. Cần xem xét đơn vị ngẫu nhiên hóa và mô hình phơi nhiễm theo nhóm.

## 28. Một bản báo cáo nhân quả cần tách bốn lớp

| Lớp báo cáo | Cần nói rõ |
| --- | --- |
| **Quan sát** | Tử số/mẫu số và chênh lệch tỷ lệ giữa nhóm, đủ cửa sổ quan sát |
| **Estimand** | ATE/ATT/ATC/ITT, treatment policy, quần thể và thời điểm |
| **Identification** | Ngẫu nhiên hóa hay giả định exchangeability/positivity/consistency/no interference nào hỗ trợ kết quả |
| **Estimation và uncertainty** | Phương pháp tính, mẫu, SE/CI phù hợp thiết kế, overlap, sensitivity và giới hạn suy rộng |

### Cách viết đúng với bảng tám người giả định

> “Trong **dữ liệu quan sát của tám người giả định**, nhóm được hiển thị gợi ý có 3/4 người confirmed trong 7 ngày (75%), so với 1/4 (25%) ở nhóm không được hiển thị; chênh lệch thô là **+50 điểm phần trăm**. Tuy nhiên, cách gán nhóm ban đầu không được xác định là ngẫu nhiên, và mỗi người thiếu một kết quả phản thực, nên **không thể tự suy ra ATE từ chênh lệch này**. Chỉ trong **oracle table dựng sẵn để dạy học**, ATE thật của tám người là **+37,5 điểm phần trăm**, ATT +25 điểm phần trăm; số liệu oracle không tồn tại trong khảo sát thực.”

Nếu đã có RCT thật, phần báo cáo cần bổ sung thiết kế gán nhóm, ITT, SE/CI và kiểm tra tracking. Nếu là dữ liệu quan sát, cần ghi rõ bộ confounder trước treatment, lý do chọn tập điều chỉnh, overlap, sensitivity với confounding không đo và giới hạn kết luận.

### Khuyến nghị kinh doanh tương xứng

Từ một **chênh lệch quan sát** chưa nhận diện được nhân quả, kết luận phù hợp thường là **đề xuất thử nghiệm ngẫu nhiên hợp lệ, đối soát dữ liệu và đánh giá các phân khúc trọng yếu**, không phải cam kết rằng bật feature sẽ làm conversion tăng đúng 50 đpt.

Ngay cả khi ATE đã được ước lượng tốt, quyết định còn cần tính đến **chi phí, doanh thu/biên lợi nhuận, thời gian triển khai, tác động phụ và heterogeneity**. Một ATE dương không có nghĩa mọi người được lợi hoặc chính sách là lựa chọn tối ưu trong mọi điều kiện.

## 29. Các lỗi thường gặp khi áp dụng potential outcomes

| Lỗi | Vì sao nguy hiểm | Cách phòng tránh |
| --- | --- | --- |
| Gọi mọi chênh lệch nhóm là ATE | Nhầm association với causal effect | Viết estimand, thiết kế và giả định nhận diện |
| Coi \(Y(0)\) của người treatment như cột dữ liệu bị mất do ETL | Phản thực **không thể log** trong cùng điều kiện | Phân biệt missing counterfactual với missing do tracking |
| Lấy outcome trước can thiệp làm \(Y_i(0)\) cho outcome sau can thiệp | Thời gian và bối cảnh khác nhau | Dùng thiết kế trước/sau với giả định phù hợp, không tráo cặp |
| So người click tính năng với người không click | Click là hành vi hậu treatment có chọn lọc | Bắt đầu bằng assignment/ITT trong RCT |
| Lọc chỉ người đã booking | Đã điều kiện trên outcome | Xây cohort trước treatment gồm cả người không booking |
| Điều chỉnh mediator sau Z để tính total effect | Chặn một phần con đường tác động | Xác định DAG và estimand trước khi chọn covariates |
| Điều kiện trên collider | Có thể tạo liên hệ giả giữa treatment và yếu tố ẩn | Kiểm tra DAG, tránh post-treatment selection |
| Tin rằng điều chỉnh nhiều biến sẽ xóa hết bias | Confounder không đo vẫn có thể tồn tại | Biện hộ exchangeability, sensitivity và nguồn ngoài |
| Dùng propensity khi có nhóm luôn/không bao giờ điều trị | Vi phạm positivity, trọng số cực lớn | Xem overlap, cân nhắc quần thể đích khác |
| Gọi “tác động trên từng người” từ causal ML là ground truth | ITE phản thực không quan sát | Báo đây là ước lượng theo mô hình và đánh giá gián tiếp |
| Coi randomization làm chênh lệch mẫu bằng ATE chắc chắn | Cân bằng chỉ **theo kỳ vọng thiết kế** | Báo SE/CI, kiểm tra sample ratio và vận hành |
| Không xét nhiều người cùng nhóm/cùng tồn kho | Vi phạm interference hoặc tính độc lập | Dùng thiết kế cluster/exposure phù hợp |
| Trộn các phiên bản feature trong cùng nhãn Z | Treatment không được định nghĩa ổn định | Versioning, ghi đúng policy, consistency |
| Gán Y=0 khi cohort chưa đủ 7 ngày | Tạo sai lệch kết quả | Cohort trưởng thành hoặc xử lý censoring phù hợp |
| Áp ATE trên khách cũ cho khách mới | Quần thể mục tiêu khác, thiếu overlap | Xem transportability/CATE, bổ sung dữ liệu |
| Chỉ báo p-value | Không cho biết độ lớn và tính thực tiễn | Báo risk difference, CI, tác động phụ, decision costs |

## 30. Checklist trước khi kết luận tác động nhân quả

- [ ] Câu hỏi được viết dưới dạng **“nếu làm A thay vì B”**, không chỉ “hai nhóm khác nhau không”.
- [ ] Treatment, đối chứng, phiên bản và thời điểm **\(t_0\)** đã định nghĩa.
- [ ] Outcome, cửa sổ theo dõi, đơn vị quan sát, nguồn dữ liệu và trạng thái COMPLETE rõ ràng.
- [ ] **Quần thể mục tiêu** và estimand ATE/ATT/ATC/CATE/ITT đã được chọn theo quyết định.
- [ ] Biết rằng mỗi người **chỉ quan sát một** trong hai potential outcomes và không tự gán kết quả phản thực.
- [ ] Có bảng tử số/mẫu số quan sát theo nhóm, không gọi chênh lệch thô là causal effect khi chưa nhận diện.
- [ ] Nếu randomize, đã kiểm tra cơ chế gán, unit, sample ratio, compliance và tracking.
- [ ] Nếu quan sát, đã có DAG/tập confounder **trước treatment**, lý do điều chỉnh và đánh giá positivity.
- [ ] Không điều chỉnh mediator/collider/post-treatment selection một cách tự động.
- [ ] Có xét **consistency, hidden treatment versions và interference**.
- [ ] Có kiểm tra outcome missing, cohort chưa trưởng thành, identity duplication và selection vào mẫu.
- [ ] Có giải thích các giả định nào **không thể kiểm chứng đầy đủ** chỉ từ dữ liệu.
- [ ] Phương pháp ước lượng phù hợp với estimand, thiết kế lấy mẫu, cụm và trọng số nếu có.
- [ ] Có kiểm tra balance, overlap, extreme weights và độ nhạy với mô hình/confounder không đo.
- [ ] Có SE/CI hoặc cách biểu diễn độ bất định phù hợp; không nhầm bounds với CI.
- [ ] Với subgroup/CATE, đã xét sample nhỏ, multiple testing, chọn mẫu hậu nghiệm và giới hạn suy rộng.
- [ ] Không gọi ATE nhóm được chọn là tác động chắc chắn của mọi cá thể.
- [ ] Có phân biệt liên hệ/thống kê, nhân quả và quyết định kinh doanh dựa trên chi phí–lợi ích.
- [ ] Có lưu snapshot, định nghĩa metric, quy tắc eligibility, assignment, code và phiên bản phân tích để tái lập.

**Ghi nhớ:** Suy luận nhân quả hỏi điều gì **sẽ xảy ra với cùng một đối tượng nếu ta thay đổi chính sách**, nhưng thực tế chỉ cho quan sát **một trong hai kết quả tiềm năng**. Đó là vấn đề nền tảng, không phải một ô NULL có thể xử lý bằng cách điền dữ liệu. **ATE/ATT/ATC** khác nhau về quần thể đích; **chênh lệch quan sát** có thể chứa cả tác động lẫn selection bias. Ngẫu nhiên hóa giúp nhận diện hiệu ứng theo kỳ vọng thiết kế; dữ liệu quan sát cần giả định mạnh, kiểm tra overlap và độ nhạy. Chỉ khi treatment, counterfactual, estimand, cách nhận diện và độ bất định được trình bày minh bạch, kết luận mới đủ cơ sở để hỗ trợ quyết định kinh doanh.
