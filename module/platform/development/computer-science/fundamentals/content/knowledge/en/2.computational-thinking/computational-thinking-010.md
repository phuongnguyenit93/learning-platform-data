# Phân biệt tương quan, quan hệ nhân quả và giả thuyết cần kiểm chứng

Trong phân tích dữ liệu, việc hai hiện tượng xảy ra cùng nhau **chưa đủ để kết luận hiện tượng này gây ra hiện tượng kia**. Một hệ thống chạy chậm vào lúc CPU hoạt động nhiều; một phiên bản giao diện có tỷ lệ chuyển đổi cao hơn; một mô hình AI dự đoán đúng trên tập dữ liệu đã thu thập — mỗi quan sát đều có ích, nhưng cần đặt câu hỏi: **Đây là mối liên hệ thống kê, tác động nhân quả hay chỉ là một giả thuyết chưa được kiểm tra?**

Bài thuộc chương **Tư duy tính toán** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Kỹ năng phân biệt ba khái niệm giúp người học mô hình hóa vấn đề, thiết kế thuật toán và thí nghiệm, hiểu giới hạn dữ liệu, đồng thời giải thích các quyết định kỹ thuật khi làm việc với chương trình, hệ điều hành, mạng, cơ sở dữ liệu và AI.

## 1. Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Định nghĩa **tương quan**, **quan hệ nhân quả** và **giả thuyết có thể kiểm chứng**, chỉ ra sự khác biệt giữa chúng.
2. Phân biệt ba lời giải thích thường gặp của một tương quan: tác động trực tiếp, chiều nhân quả ngược và **nguyên nhân chung**.
3. Nhận diện biến gây nhiễu, thiên lệch chọn mẫu, sự trùng hợp và hiện tượng đảo chiều khi tổng hợp dữ liệu.
4. Viết giả thuyết có biến đo được, tiêu chí đánh giá rõ ràng và kết quả có khả năng bác bỏ giả thuyết.
5. Phác thảo một thử nghiệm đối chứng, diễn giải kết quả và nêu giới hạn của kết luận.
6. Dùng cấu trúc dữ liệu, thuật toán và công cụ thống kê đơn giản để kiểm tra quan sát mà không nhầm phép tính với bằng chứng nhân quả.

## 2. Ba khái niệm cốt lõi

| Khái niệm | Câu hỏi nó trả lời | Đặc điểm | Ví dụ |
| --- | --- | --- | --- |
| **Tương quan (correlation)** | Hai đại lượng có biến thiên cùng nhau trong dữ liệu quan sát không? | Mô tả sự liên hệ; chưa xác định nguyên nhân | Khi lượng truy cập tăng, thời gian phản hồi máy chủ cũng thường tăng |
| **Quan hệ nhân quả (causation)** | Nếu chủ động thay đổi **X**, những yếu tố khác được kiểm soát phù hợp, **Y** có thay đổi vì X không? | Đòi hỏi lập luận và bằng chứng về tác động | Bật một cơ chế nén làm giảm lượng byte truyền, với cùng dữ liệu và điều kiện đo |
| **Giả thuyết cần kiểm chứng (testable hypothesis)** | Ta dự đoán điều gì, và quan sát nào có thể ủng hộ hoặc bác bỏ dự đoán đó? | Một mệnh đề rõ ràng, có thể đo và đối chiếu bằng chứng | “Bật nén phản hồi giảm ít nhất 10% kích thước trung bình của phản hồi JSON trong tập yêu cầu xác định” |

**Tương quan là một kết quả mô tả; nhân quả là một kết luận về tác động; giả thuyết là phát biểu đưa ra trước hoặc trong quá trình điều tra để tiếp tục kiểm tra.**

Một giả thuyết có thể nói về **liên hệ** (“X và Y có tương quan dương”) hoặc về **nhân quả** (“thay đổi X làm Y tăng”). Cả hai đều phải có cách kiểm chứng phù hợp. Việc kiểm tra một giả thuyết không tự động chứng minh quan hệ nhân quả.

### 2.1. Diễn đạt chính xác theo mức độ bằng chứng

Xét số liệu từ một hệ thống:

- **Quan sát:** “Trong tuần qua, những phút có CPU trên 80% thường có thời gian phản hồi cao hơn.”
- **Giả thuyết:** “CPU bão hòa là một nguyên nhân khiến phản hồi chậm.”
- **Phương án kiểm chứng:** “So sánh độ trễ trong thử nghiệm được thiết kế để thay đổi năng lực CPU, đồng thời kiểm soát tải và cấu hình liên quan.”
- **Kết luận có điều kiện:** “Trong điều kiện thử nghiệm đã nêu, việc bổ sung năng lực CPU đã làm giảm độ trễ đo được.” Kết luận này chỉ có phạm vi trong các cấu hình và lượng tải đã kiểm tra.

Không nên nhảy trực tiếp từ câu quan sát sang câu “CPU cao **gây ra** độ trễ” khi chưa biết cách dữ liệu được tạo ra.

## 3. Hiểu tương quan: đo được điều gì?

### 3.1. Tương quan dương, âm và gần bằng không

Khi so sánh hai biến số **X** và **Y**:

- **Tương quan dương:** X cao thường đi với Y cao, chẳng hạn kích thước tệp tăng thường kéo dài thời gian truyền trong điều kiện mạng tương đương.
- **Tương quan âm:** X cao thường đi với Y thấp, chẳng hạn tỷ lệ cache hit cao thường đi cùng số truy vấn cơ sở dữ liệu thấp hơn trong các điều kiện phù hợp.
- **Tương quan tuyến tính gần bằng không:** Không quan sát thấy mối liên hệ **tuyến tính** đáng kể. Điều đó **không có nghĩa** hai biến hoàn toàn độc lập hay không có quan hệ phi tuyến.

Đồ thị phân tán (scatter plot) giúp nhìn độ trải rộng, điểm ngoại lai, nhóm dữ liệu và dạng quan hệ trước khi chọn phép đo.

### 3.2. Hệ số tương quan Pearson

Với các cặp quan sát \((x_i,y_i)\), hệ số tương quan tuyến tính Pearson được tính bằng:

\[
r=\frac{\sum_{i=1}^{n}(x_i-\bar{x})(y_i-\bar{y})}
{\sqrt{\sum_{i=1}^{n}(x_i-\bar{x})^2\sum_{i=1}^{n}(y_i-\bar{y})^2}}
\]

Trong đó \(\bar{x}\) và \(\bar{y}\) là trung bình của các giá trị tương ứng. Khi hai biến đều có phương sai khác 0, \(r\) nằm trong khoảng từ **−1 đến 1**:

- **+1:** Quan hệ tuyến tính dương hoàn hảo trong các điểm quan sát.
- **−1:** Quan hệ tuyến tính âm hoàn hảo trong các điểm quan sát.
- **Gần 0:** Quan hệ tuyến tính yếu hoặc không rõ trong dữ liệu quan sát.

Ví dụ, các cặp \((1,2),(2,4),(3,6),(4,8)\) cho **r = 1** vì tất cả nằm trên đường thẳng \(y=2x\). Hệ số này **không cho biết** liệu X gây ra Y, Y gây ra X, hay cả hai được tạo ra bởi quy tắc hoặc biến thứ ba.

Tương quan Pearson chỉ phản ánh quan hệ **tuyến tính** và có thể bị ảnh hưởng mạnh bởi điểm ngoại lai. Với quan hệ đơn điệu nhưng không tuyến tính, hệ số theo thứ hạng như **Spearman** có thể mô tả thích hợp hơn. Việc chọn hệ số phụ thuộc loại biến và câu hỏi phân tích.

### 3.3. Ví dụ Python: tính tương quan theo luồng

Một cách nhìn bằng tư duy tính toán là đặt bài toán: “Duyệt các cặp số liệu, cập nhật thống kê và trả về hệ số tương quan”. Mã sau dùng cách cập nhật trực tuyến để không phải sao chép toàn bộ mẫu vào các mảng trung gian.

~~~python
from math import isfinite, sqrt

def pearson_online(cac_cap):
    n = 0
    trung_binh_x = 0.0
    trung_binh_y = 0.0
    sxx = 0.0
    syy = 0.0
    sxy = 0.0

    for x, y in cac_cap:
        x, y = float(x), float(y)
        if not (isfinite(x) and isfinite(y)):
            raise ValueError("Mau phai la hai so huu han")

        n += 1
        dx = x - trung_binh_x
        trung_binh_x += dx / n
        dy = y - trung_binh_y
        trung_binh_y += dy / n

        sxx += dx * (x - trung_binh_x)
        syy += dy * (y - trung_binh_y)
        sxy += dx * (y - trung_binh_y)

    if n < 2 or sxx <= 0 or syy <= 0:
        return None  # Không xác định: quá ít mẫu hoặc biến hằng.

    return sxy / sqrt(sxx * syy)

mau = [(1, 2), (2, 4), (3, 6), (4, 8)]
print(round(pearson_online(mau), 6))  # 1.0
~~~

Với **n** cặp, thuật toán duyệt **O(n)** thời gian và chỉ dùng **O(1)** bộ nhớ bổ sung, chưa kể dữ liệu đầu vào. Nó kiểm tra trường hợp không đủ mẫu hoặc không có độ biến thiên; những trường hợp này **không thể** coi hệ số là 0. Nếu dữ liệu thật có bản ghi thiếu hoặc sai kiểu, phải định nghĩa rõ chính sách làm sạch **theo cặp** trước khi tính; không xóa các phần tử của X và Y độc lập rồi ghép lệch các thời điểm.

Mã cho biết **mức độ liên hệ tuyến tính**, không kiểm định mức ý nghĩa, không xử lý phụ thuộc theo thời gian, cũng không suy ra nhân quả. Những dữ liệu như nhiệt độ được lấy mỗi giây có thể có sự phụ thuộc giữa các mẫu liên tiếp, nên không mặc định rằng mọi mẫu đều độc lập.

## 4. Tại sao tương quan không đồng nghĩa với nhân quả?

Một tương quan có thể xuất hiện vì nhiều cơ chế khác nhau. Nên vẽ các khả năng trước khi viết kết luận.

### 4.1. Khả năng thứ nhất: X ảnh hưởng tới Y

~~~mermaid
flowchart LR
    X["X: Bật nén dữ liệu"] --> Y["Y: Số byte truyền qua mạng"]
~~~

Nếu bật nén thực sự làm thay đổi số byte truyền với cùng dữ liệu và điều kiện đo, đây là một quan hệ nhân quả có thể kiểm chứng. Hướng mũi tên là **giả thuyết về cơ chế**, không phải điều có thể suy ra từ hệ số tương quan một cách tự động.

### 4.2. Khả năng thứ hai: chiều nhân quả ngược

Nhận thấy các máy chủ có bộ nhớ đệm lớn thường xử lý được nhiều yêu cầu, ta có thể đoán “tăng cache sẽ làm tăng số yêu cầu”. Nhưng cũng có thể hệ thống có nhiều yêu cầu được mở rộng cache **vì** nhu cầu cao. Tương quan quan sát không tự phân biệt được hai chiều.

Trong dữ liệu kinh doanh, một biến có thể vừa là nguyên nhân vừa là kết quả qua các thời điểm khác nhau. Muốn đánh giá chiều tác động, cần xem **thứ tự thời gian** và thiết kế phép thử.

### 4.3. Khả năng thứ ba: nguyên nhân chung, hay biến gây nhiễu

Giả sử CPU và độ trễ đều tăng khi lượng yêu cầu đến lớn:

~~~mermaid
flowchart TD
    Z["Z: Lưu lượng yêu cầu"] --> X["X: Mức sử dụng CPU"]
    Z --> Y["Y: Độ trễ phản hồi"]
~~~

Một tương quan giữa X và Y có thể được tạo ra ít nhất một phần vì **Z cùng ảnh hưởng tới cả hai**. Z là ví dụ về **biến gây nhiễu (confounder)** khi ta muốn ước lượng tác động của X đối với Y. Không cần khẳng định CPU không ảnh hưởng độ trễ; cần nhận ra rằng chỉ từ dữ liệu quan sát này ta chưa tách được tác động riêng của CPU.

Ví dụ đời thường: lượng kem bán ra và số sự cố đuối nước có thể cùng tăng vào mùa nóng. Thời tiết và lượng người xuống nước là những biến cần xem xét; không thể kết luận việc bán kem gây ra các sự cố.

### 4.4. Các khả năng khác: ngẫu nhiên, chọn mẫu và đo lường

- **Trùng hợp thống kê:** Khi thử nhiều cặp biến, một số cặp có thể cho tương quan cao chỉ do ngẫu nhiên.
- **Chọn mẫu lệch (selection bias):** Dữ liệu chỉ chứa người dùng đã mua hàng có thể bỏ qua hành vi của những người rời ứng dụng trước bước mua.
- **Biến chưa đo:** Dữ liệu thiếu thông tin về độ khó yêu cầu, thiết bị đầu cuối, băng thông hay múi giờ có thể dẫn tới kết luận sai.
- **Sai lệch đo lường:** Đồng hồ máy chủ không đồng bộ hoặc gộp log sai thời điểm có thể tạo liên hệ giả.
- **Điểm ngoại lai:** Một vài bản ghi cực đoan có thể chi phối hệ số tương quan.
- **Xu hướng thời gian:** Hai dãy cùng tăng theo tháng có thể tương quan cao dù không có tác động trực tiếp; cần xem mùa vụ, xu hướng nền và độ tự tương quan.

**Quy tắc thực hành:** Với mỗi tương quan thú vị, hãy liệt kê ít nhất một cơ chế nhân quả trực tiếp, một biến gây nhiễu có thể có, một cách giải thích do dữ liệu đo/lấy mẫu và một phép thử để phân biệt các cách giải thích.

## 5. Quan hệ nhân quả: điều gì xảy ra nếu ta can thiệp?

### 5.1. Tư duy phản thực (counterfactual)

Mệnh đề nhân quả “X làm Y thay đổi” hàm ý một so sánh:

> Điều gì sẽ xảy ra với cùng một đối tượng, trong hoàn cảnh phù hợp, **nếu** ta thay đổi X so với khi **không** thay đổi X?

Giả sử một người dùng được hiển thị giao diện A. Ta quan sát họ hoàn tất một giao dịch. Muốn biết liệu giao diện B có làm thay đổi kết quả của **chính** người dùng đó tại đúng thời điểm đó hay không, ta cần kết quả phản thực khi họ thấy B. Nhưng trong cùng một lần tương tác, ta chỉ quan sát được **một** trong hai kết quả. Đây là khó khăn cốt lõi của suy luận nhân quả.

Ký hiệu phổ biến:

- \(Y_i(1)\): Kết quả tiềm năng của đối tượng \(i\) nếu nhận can thiệp.
- \(Y_i(0)\): Kết quả tiềm năng nếu không nhận can thiệp.
- \(Y_i(1)-Y_i(0)\): Tác động nhân quả ở đối tượng \(i\), thường không quan sát trực tiếp được cả hai vế.
- \(\mathbb{E}[Y(1)-Y(0)]\): Tác động trung bình trên quần thể được quan tâm (**ATE**).

Ta không thể đơn giản so sánh hai người dùng vốn đã khác nhau về nhu cầu, thiết bị, kinh nghiệm rồi xem chênh lệch là tác động của giao diện.

### 5.2. Tại sao thử nghiệm ngẫu nhiên có ích?

Một **thử nghiệm đối chứng ngẫu nhiên** phân bổ các đối tượng đủ điều kiện vào nhóm can thiệp hoặc đối chứng theo một cơ chế ngẫu nhiên phù hợp. Nếu được thực hiện tốt, cách này giúp hai nhóm tương đương **về phân bố kỳ vọng** của các yếu tố trước can thiệp, kể cả những yếu tố chưa quan sát được.

Những điều kiện thực hiện vẫn rất quan trọng:

1. Hai nhóm phải được **định nghĩa và phân bổ** đúng, tránh thay đổi nhóm tùy theo hành vi của người dùng.
2. Chỉ khác nhau ở can thiệp đang nghiên cứu trong mức có thể kiểm soát; không tự thay đổi nhiều yếu tố cùng lúc rồi quy toàn bộ chênh lệch cho một yếu tố.
3. Thu thập kết quả theo **cùng quy tắc**, cùng cửa sổ đo và trên tập đối tượng thích hợp.
4. Mẫu đủ để ước lượng tác động với sai số chấp nhận được; phân nhóm ngẫu nhiên **không** bảo đảm hai nhóm cân bằng hoàn hảo trong mỗi thử nghiệm nhỏ.
5. Theo dõi việc người dùng không nhận được can thiệp, chuyển nhóm, rời hệ thống hoặc tác động qua lại giữa các đối tượng.
6. Báo cáo phạm vi áp dụng: hiệu quả trong thí nghiệm trên nhóm người dùng A không đương nhiên áp dụng cho mọi nơi hay mọi thời điểm.

Một thử nghiệm được thiết kế tốt thường cung cấp bằng chứng nhân quả mạnh hơn một tương quan quan sát đơn thuần, nhưng **không phải mọi thử nghiệm đều hợp lệ**, và không phải câu hỏi nào cũng có thể hoặc nên thí nghiệm.

### 5.3. Trường hợp không thể thử nghiệm ngẫu nhiên

Đối với dữ liệu có sẵn, người nghiên cứu có thể dùng phân tầng, điều chỉnh theo biến gây nhiễu, ghép cặp, chuỗi thời gian gián đoạn, khác biệt-trong-khác biệt hoặc những phương pháp suy luận nhân quả khác. Tuy nhiên, mỗi phương pháp cần **giả định** riêng.

Ví dụ, khi so sánh mức độ lỗi trước và sau một lần nâng cấp hệ điều hành, sự cải thiện có thể do nâng cấp, nhưng cũng có thể do lượng truy cập giảm, dữ liệu thay đổi hoặc sự cố mạng chấm dứt. So sánh **trước/sau** một mình chưa đủ để quy kết nguyên nhân.

Phương pháp khác biệt-trong-khác biệt so sánh thay đổi của nhóm nhận tác động với thay đổi của nhóm đối chứng, nhưng thường cần giả định về **xu hướng song song** trong trường hợp không có can thiệp. Nếu không thuyết minh được giả định, kết quả chỉ là một ước lượng dựa trên giả thuyết mạnh.

## 6. Nghịch lý Simpson: dữ liệu tổng hợp có thể đảo ngược kết luận

Nghịch lý Simpson xảy ra khi xu hướng thấy trong **từng nhóm con** có thể khác, thậm chí đảo chiều, so với xu hướng sau khi **gộp các nhóm**. Đây là ví dụ điển hình về việc bỏ qua cơ cấu mẫu.

Giả sử ta so sánh tỷ lệ giải đúng của hai thuật toán **A** và **B**, với hai loại bài toán có độ khó khác nhau:

| Độ khó bài toán | Thuật toán A | Tỷ lệ A | Thuật toán B | Tỷ lệ B |
| --- | --- | ---: | --- | ---: |
| **Dễ** | 18 đúng / 20 | **90%** | 80 đúng / 100 | 80% |
| **Khó** | 30 đúng / 100 | **30%** | 4 đúng / 20 | 20% |
| **Gộp toàn bộ** | 48 đúng / 120 | **40%** | 84 đúng / 120 | **70%** |

Điều đáng chú ý:

- Trong **nhóm dễ**, A cao hơn B **10 điểm phần trăm**.
- Trong **nhóm khó**, A cũng cao hơn B **10 điểm phần trăm**.
- Nhưng khi **gộp**, B đạt **70%**, vượt xa A **40%**.

**Tại sao?** Thuật toán A nhận phần lớn bài khó (100/120), trong khi B nhận phần lớn bài dễ (100/120). Tỷ lệ tổng là **trung bình có trọng số**, và trọng số của mỗi nhóm không giống nhau giữa A và B.

Viết dưới dạng toán học:

\[
p_{\text{tổng}}=\frac{\sum_g s_g}{\sum_g n_g}
=\sum_g\left(\frac{n_g}{\sum_h n_h}\right)p_g
\]

Trong đó \(s_g\) là số lần thành công, \(n_g\) là số lần thử và \(p_g=s_g/n_g\) trong nhóm \(g\). Vì tỷ trọng bài dễ/khó khác nhau, các tỷ lệ tổng có thể đổi thứ tự.

Ví dụ này **không chứng minh** A gây ra kết quả tốt hơn B trong mọi trường hợp. Nó chỉ cho thấy phải xem cách phân bổ mẫu và các biến nền trước khi so sánh. Ngay cả sau khi phân tầng theo độ khó, những biến khác vẫn có thể ảnh hưởng.

### 6.1. Tư duy cấu trúc dữ liệu

Nếu dữ liệu lớn, ta có thể lưu một bảng băm theo khóa **(thuật toán, mức độ khó)**; mỗi giá trị lưu hai số: số lần đúng và số lần thử. Duyệt mỗi bản ghi một lần, cập nhật bộ đếm và tính tỷ lệ theo nhóm.

Với **n** bản ghi và **k** cặp khóa xuất hiện, việc tổng hợp bằng bảng băm thường cần **O(n)** thời gian trung bình và **O(k)** bộ nhớ bổ sung. Phần tính toán dễ; việc chọn **đúng khóa phân nhóm** mới quyết định phép so sánh có ý nghĩa hay không.

Trong SQL, việc tính tỷ lệ theo từng nhóm có thể mô tả như sau:

~~~sql
SELECT
    algorithm,
    difficulty,
    COUNT(*) AS attempts,
    SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS successes,
    AVG(CASE WHEN success = 1 THEN 1.0 ELSE 0.0 END) AS success_rate
FROM attempts
GROUP BY algorithm, difficulty;
~~~

Câu truy vấn giả định mỗi dòng là một lần thử, **success** nhận 0 hoặc 1 và không có giá trị thiếu. Nếu dữ liệu có nhiều bản ghi trùng cho một lần thử, phải giải quyết vấn đề đó trước khi tính. Cấu trúc chỉ mục, kế hoạch thực thi truy vấn và kích thước dữ liệu ảnh hưởng hiệu năng thực tế.

**Bài học:** Đừng vội ra quyết định từ một chỉ số tổng hợp khi các nhóm có đặc điểm và tỷ trọng khác nhau.

## 7. Giả thuyết cần kiểm chứng là gì?

### 7.1. Một giả thuyết tốt phải có khả năng bị bác bỏ

Giả thuyết không phải cảm giác “có lẽ đúng”, cũng không phải kết luận đã được xác nhận. Nó là phát biểu cụ thể về dữ liệu hoặc cơ chế, cho phép thu thập bằng chứng có thể **ủng hộ, không ủng hộ hoặc bác bỏ** theo thiết kế đã đề ra.

Ví dụ:

| Phát biểu | Vấn đề | Cách viết thành giả thuyết kiểm tra được |
| --- | --- | --- |
| “Ứng dụng mới nhanh hơn.” | “Nhanh” chưa có thước đo, đối tượng và điều kiện | “Với tập 10.000 yêu cầu API cố định, phiên bản B làm giảm độ trễ p95 ít nhất 15% so với A trên cùng cấu hình máy chủ.” |
| “Nhiều bài tập thì học tốt.” | Không xác định liều lượng, kết quả và thời gian | “Trong 4 tuần, nhóm làm 3 bài luyện tập/ngày có điểm kiểm tra cuối kỳ trung bình khác nhóm làm 1 bài/ngày.” |
| “AI tốt hơn luật thủ công.” | “Tốt hơn” có thể có nhiều nghĩa | “Trên tập kiểm thử độc lập, mô hình AI đạt recall cao hơn luật ngưỡng ít nhất 5 điểm phần trăm tại cùng mức precision tối thiểu 90%.” |
| “Cache gây giảm tải cơ sở dữ liệu.” | Chưa biết lượng tải và cách đo | “Trong thử nghiệm cùng mẫu truy cập, bật cache làm giảm số truy vấn DB mỗi yêu cầu ít nhất 20%.” |

Một giả thuyết sử dụng các từ như “nhanh”, “hiệu quả”, “đáng kể” cần xác định **cách đo** thay vì để người đọc diễn giải theo ý mình.

### 7.2. Khung viết giả thuyết rõ ràng

Có thể dùng mẫu:

> **Đối tượng/điều kiện:** Ai hoặc hệ thống nào, trong hoàn cảnh nào?  
> **X:** Biến tác động hoặc biến giải thích nào được so sánh?  
> **Y:** Kết quả đo cụ thể là gì, có đơn vị hay thước đo nào?  
> **Mức thay đổi:** Chênh lệch nào đủ có ý nghĩa thực tế?  
> **Thời gian và tiêu chí:** Đo trong bao lâu, quy tắc nào quyết định kết luận?  
> **Yếu tố cần kiểm soát:** Những biến nào có thể làm lệch so sánh?

Ví dụ hoàn chỉnh:

> “Với người dùng mới đủ điều kiện trong một đợt thử nghiệm kéo dài hai tuần, giao diện B làm tăng tỷ lệ hoàn tất đăng ký trong 24 giờ sau lần hiển thị đầu tiên ít nhất **2 điểm phần trăm** so với A, khi phân nhóm ngẫu nhiên theo người dùng và đo bằng cùng một định nghĩa sự kiện.”

Giả thuyết này giúp định nghĩa sự kiện, chọn dữ liệu, thiết kế phân nhóm và giới hạn phạm vi kết luận. Nếu tỷ lệ của B thấp hơn A, kết quả đó **không phù hợp** với dự đoán tăng ít nhất 2 điểm phần trăm; cần xem cả độ bất định để xác định có đủ bằng chứng bác bỏ giả thuyết đến mức nào.

### 7.3. Giả thuyết khoa học và giả thuyết thống kê

Trong một phép kiểm định đơn giản về tỷ lệ chuyển đổi:

- **Giả thuyết không (H₀):** Không có chênh lệch tỷ lệ chuyển đổi giữa A và B trong quần thể nghiên cứu, thường được viết \(p_B-p_A=0\).
- **Giả thuyết đối (H₁):** Có chênh lệch, ví dụ \(p_B-p_A\ne0\).

Nếu câu hỏi là “B có cải thiện không?”, có thể định nghĩa kiểm định **một phía** trước khi nhìn kết quả; lựa chọn một hay hai phía phải phù hợp với mục tiêu thực sự. Mệnh đề “B tăng ít nhất 2 điểm phần trăm” là một yêu cầu về **mức tác động có ý nghĩa thực tế**, cần phương pháp suy luận phù hợp để đánh giá ngưỡng 2 điểm này; nó không giống hoàn toàn với kiểm định H₀: chênh lệch bằng 0.

**Phân biệt:** Giả thuyết khoa học mô tả cơ chế hoặc tác động mong đợi; H₀/H₁ là các mô hình thống kê chính xác hơn dùng trong một phép kiểm định. Kết quả kiểm định luôn phụ thuộc giả định về cách thu thập mẫu và cấu trúc dữ liệu.

## 8. Từ giả thuyết đến kế hoạch kiểm chứng

### 8.1. Quy trình tám bước

~~~mermaid
flowchart TD
    A["1. Nêu vấn đề thực tế"] --> B["2. Vẽ các giải thích khả dĩ"]
    B --> C["3. Đặt giả thuyết có thể bác bỏ"]
    C --> D["4. Xác định biến, chỉ số và quần thể"]
    D --> E["5. Chọn thiết kế kiểm chứng"]
    E --> F["6. Thu thập, kiểm tra chất lượng dữ liệu"]
    F --> G["7. Ước lượng tác động và độ bất định"]
    G --> H["8. Kết luận trong đúng phạm vi và lặp lại nếu cần"]
~~~

1. **Xác định bài toán:** Ví dụ tỷ lệ lỗi 5xx tăng sau đợt triển khai.
2. **Liệt kê giải thích:** Thay đổi ứng dụng, lưu lượng, thay đổi dữ liệu, hệ điều hành, mạng hoặc cơ sở dữ liệu.
3. **Phát biểu giả thuyết:** “Bản phát hành mới làm tăng tỷ lệ lỗi 5xx dưới cùng tải.”
4. **Định nghĩa phép đo:** Tỷ lệ lỗi = số yêu cầu 5xx / tổng yêu cầu hợp lệ; tính theo cửa sổ thời gian xác định. Cần thống nhất có tính yêu cầu retry hay không.
5. **Thiết kế phép so sánh:** Ví dụ triển khai thử cho một nhóm máy tương đương và đối chiếu nhóm chưa nâng cấp; lưu ý người dùng và yêu cầu có thể được điều phối không ngẫu nhiên.
6. **Kiểm tra dữ liệu:** Đảm bảo log đầy đủ, timestamp đồng bộ, không gộp lẫn phiên bản.
7. **Phân tích và kiểm định:** Ước lượng chênh lệch tỷ lệ cùng khoảng bất định; kiểm tra các biến nền.
8. **Viết kết luận:** Nêu phạm vi, giả định, độ lớn tác động, mức chắc chắn và vấn đề chưa loại trừ.

### 8.2. Bảng nhận diện vai trò biến

Trong ví dụ đánh giá bật cache:

| Vai trò | Biến | Ghi chú |
| --- | --- | --- |
| **Biến can thiệp X** | Cache bật/tắt | Phải định nghĩa phiên bản và chính sách cache |
| **Kết quả Y** | Độ trễ p95, số truy vấn DB/yêu cầu | Cần đo trên tập yêu cầu phù hợp |
| **Biến gây nhiễu có thể có** | Lưu lượng, loại endpoint, kích thước dữ liệu | Có thể ảnh hưởng quyết định bật cache lẫn độ trễ nếu phân bổ không ngẫu nhiên |
| **Biến trung gian (mediator)** | Tỷ lệ cache hit, số lần truy cập DB | Có thể nằm trên đường tác động từ cache tới độ trễ |
| **Biến kết quả phụ** | Lỗi dữ liệu cũ, mức dùng RAM, chi phí vận hành | Giúp đánh giá đánh đổi khi triển khai |

Nếu muốn đo **tổng tác động** của cache lên độ trễ, việc “kiểm soát” một biến trung gian như cache hit có thể vô tình loại bỏ một phần tác động ta muốn đo. Vì vậy không nên máy móc đưa **mọi** cột dữ liệu vào một mô hình và gọi kết quả là quan hệ nhân quả. Vai trò của biến phụ thuộc **câu hỏi nghiên cứu và giả định về cơ chế**.

### 8.3. Ghi rõ dữ liệu và tiêu chuẩn quyết định

Trước khi thu thập dữ liệu, tối thiểu nên xác định:

- **Đơn vị phân tích:** Người dùng, phiên truy cập, yêu cầu API, thiết bị hay ngày? Nếu một người dùng tạo nhiều yêu cầu, các yêu cầu không mặc nhiên là những quan sát độc lập.
- **Cách lấy mẫu và phân nhóm:** Có ngẫu nhiên hóa được không? Nếu không, dự kiến xử lý biến gây nhiễu thế nào?
- **Điểm bắt đầu và kết thúc:** Cửa sổ đo, thời điểm tiếp xúc can thiệp và xử lý dữ liệu đến muộn.
- **Chỉ số chính và chỉ số bảo vệ:** Chỉ số cần tối ưu cùng giới hạn về lỗi, chi phí, độ trễ, quyền riêng tư.
- **Ngưỡng ý nghĩa thực tế:** Chênh lệch tối thiểu có đủ để thay đổi quyết định kỹ thuật hay không.
- **Phương pháp suy luận:** Cách ước lượng, khoảng tin cậy, tiêu chí dừng, xử lý thử nhiều chỉ số và dữ liệu thiếu.

Định nghĩa trước những điểm này giúp giảm rủi ro “nhìn kết quả rồi chọn cách giải thích có lợi”.

## 9. Ví dụ A/B testing: từ quan sát đến đánh giá tác động

Một nhóm muốn biết giao diện đăng ký mới **B** có cải thiện tỷ lệ đăng ký thành công so với giao diện hiện tại **A** không.

### 9.1. Thiết kế

Giả sử người dùng mới đủ điều kiện được phân nhóm ngẫu nhiên và giữ nhóm cố định. Mỗi người chỉ được tính **một lần** trong số người dùng tham gia; kết quả là “hoàn tất đăng ký trong vòng 24 giờ kể từ lần hiển thị đầu tiên”.

Với các giả định trên, bảng dữ liệu minh họa:

| Nhóm | Số người dùng | Đăng ký thành công | Tỷ lệ |
| --- | ---: | ---: | ---: |
| A | 1.000 | 120 | 12% |
| B | 1.000 | 150 | 15% |

- **Chênh lệch tuyệt đối:** \(15\%-12\%=\mathbf{3}\) **điểm phần trăm**.
- **Chênh lệch tương đối:** \((15\%-12\%)/12\%=\mathbf{25\%}\) so với tỷ lệ A.

Hai cách diễn đạt **không tương đương**: “tăng 3%” thường không rõ là 3% tương đối hay 3 điểm phần trăm. Trong báo cáo nên nêu chính xác.

### 9.2. Độ bất định và ý nghĩa thực tế

Với các giả định đơn giản rằng hai nhóm gồm những người dùng độc lập, phân bổ phù hợp và tỷ lệ là ước lượng từ hai mẫu nhị thức, sai số chuẩn xấp xỉ cho chênh lệch tỷ lệ là:

\[
SE(\hat p_B-\hat p_A)
\approx\sqrt{\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}}
\]

Thay \(\hat p_A=0{,}12\), \(\hat p_B=0{,}15\), \(n_A=n_B=1000\):

\[
SE\approx\sqrt{\frac{0{,}12(0{,}88)}{1000}
+\frac{0{,}15(0{,}85)}{1000}}
\approx 0{,}0153.
\]

Khoảng tin cậy **95% xấp xỉ kiểu Wald** cho chênh lệch là:

\[
0{,}03\pm1{,}96(0{,}0153)
\approx[0{,}0001;\ 0{,}0599],
\]

tức khoảng **0,01 đến 5,99 điểm phần trăm** (do làm tròn). Đây chỉ là **minh họa cách tính** với giả định thống kê đơn giản; ở bài toán thực cần xem cách ngẫu nhiên hóa, phụ thuộc giữa mẫu, theo dõi liên tục và phương pháp ước lượng khoảng tin cậy phù hợp. Khoảng này còn cho thấy dữ liệu **chưa đủ chắc chắn** để khẳng định tác động tăng **ít nhất 2 điểm phần trăm**, dù chênh lệch quan sát là 3 điểm.

**Khoảng tin cậy 95% không có nghĩa rằng với chính khoảng đã tính ra, xác suất tham số thật nằm trong đó là 95% theo cách hiểu tần suất.** Diễn giải chuẩn là quy trình lập khoảng như vậy, nếu lặp lại theo cùng giả định nhiều lần, sẽ bao phủ tham số thật khoảng 95% số lần.

### 9.3. Những lỗi thiết kế dễ gặp

- **Phân nhóm theo lượt xem nhưng tính theo người dùng:** Một người thấy cả A lẫn B, gây nhiễm can thiệp.
- **Không ghi nhận ai thực sự tiếp xúc giao diện:** Người không thấy trang vẫn bị tính như đã xem, khiến diễn giải sai.
- **Thay đổi đồng thời giao diện và chiến dịch quảng cáo:** Không biết kết quả đến từ yếu tố nào.
- **Dừng khi vừa thấy chênh lệch có lợi:** Liên tục xem p-value rồi dừng tại thời điểm thuận lợi làm tăng nguy cơ dương tính giả nếu phương pháp không tính đến việc theo dõi liên tục.
- **Thử nhiều nhóm con/chỉ số rồi chỉ báo cáo kết quả đẹp:** Làm tăng nguy cơ phát hiện tình cờ.
- **Bỏ qua chỉ số bảo vệ:** Tỷ lệ hoàn tất tăng nhưng tỷ lệ lỗi, thời gian tải hoặc số yêu cầu hỗ trợ cũng có thể tăng.

### 9.4. Cách phân nhóm kỹ thuật

Một phép phân nhóm trong ứng dụng cần **ổn định** để cùng người dùng không đổi từ A sang B giữa các lần truy cập. Mã minh họa sử dụng hàm băm xác định:

~~~python
import hashlib

def nhom_thu_nghiem(user_id, experiment_id):
    key = f"{experiment_id}:{user_id}".encode("utf-8")
    byte_dau = hashlib.sha256(key).digest()[0]
    return "A" if byte_dau < 128 else "B"

print(nhom_thu_nghiem("user-42", "signup-2026"))
~~~

Khi đầu vào không đổi, kết quả phân nhóm không đổi. Phân bố gần 50/50 phụ thuộc giả định giá trị băm trải đều trên các mã người dùng trong tập xét. Đây chỉ là **minh họa cơ chế gán nhóm**, không phải một nền tảng A/B testing hoàn chỉnh: hệ thống thực cần quản lý điều kiện đủ tư cách, dữ liệu exposure, thay đổi nhóm, chống trùng, phát hiện mẫu không cân bằng và bảo vệ dữ liệu người dùng.

Thuật toán băm chỉ giúp **triển khai phân nhóm**. Tính hợp lệ của suy luận nhân quả còn phụ thuộc toàn bộ thiết kế, cách thu thập và phân tích dữ liệu.

## 10. Đọc kết quả kiểm định mà không nói quá mức bằng chứng

### 10.1. p-value có và không có nghĩa gì?

Trong kiểm định giả thuyết, **p-value** là xác suất, **giả sử H₀ và các giả định của phép kiểm định đúng**, thu được thống kê kiểm định ít nhất cũng cực đoan như giá trị quan sát được theo hướng được quy định.

Nó **không phải**:

- Xác suất H₀ đúng.
- Xác suất kết luận nhân quả của ta sai.
- Xác suất kết quả lặp lại trong lần thử kế tiếp.
- Độ lớn hay tầm quan trọng thực tế của tác động.

Việc p-value thấp có thể là bằng chứng chống lại H₀ trong khuôn khổ mô hình sử dụng; nó **không** cứu được một thí nghiệm có thiên lệch nghiêm trọng. Ngược lại, p-value không thấp **không chứng minh** hai phương án tương đương; có thể nghiên cứu thiếu dữ liệu để phát hiện một hiệu ứng nhỏ.

### 10.2. Phân biệt ba câu hỏi

1. **Có bằng chứng thống kê về khác biệt không?** Xem thiết kế, ước lượng, khoảng bất định và kiểm định.
2. **Khác biệt lớn đến mức nào?** Xem độ lớn tác động, đơn vị và phạm vi có thể xảy ra.
3. **Khác biệt có ý nghĩa trong thực tế không?** So sánh với chi phí, rủi ro, mục tiêu người dùng và yêu cầu hệ thống.

Ví dụ giảm độ trễ trung bình **0,2 ms** có thể đo được rất rõ trên mẫu cực lớn nhưng không cải thiện trải nghiệm người dùng. Ngược lại, giảm **100 ms** với ít mẫu có thể đáng quan tâm nhưng cần thử tiếp để xác nhận.

### 10.3. Thống kê không thay thế hiểu biết hệ thống

Trong khoa học máy tính, các phép đo có thể bị ảnh hưởng bởi:

- **Hệ điều hành:** Lập lịch tiến trình, thu gom bộ nhớ, bộ nhớ đệm tệp, hoạt động nền.
- **Mạng:** Độ trễ, mất gói, thay đổi tuyến, cache CDN.
- **Cơ sở dữ liệu:** Chỉ mục, khóa, warm-up cache, kế hoạch truy vấn và tải cạnh tranh.
- **Dữ liệu đầu vào:** Tỷ lệ yêu cầu dễ/khó, kích thước dữ liệu, thời điểm lấy mẫu.
- **Lập trình và thực nghiệm:** Bộ sinh số ngẫu nhiên, hạt giống, phiên bản phần mềm và tính tái lập.

Một phép đo kỹ thuật thường phải kết hợp **log, chỉ số hệ thống, mô hình nguyên nhân và phương án kiểm chứng**. Chạy thêm phép kiểm định trên dữ liệu đã sai không sửa được lỗi thiết kế ban đầu.

## 11. Mẫu phân tích thực tế trong kỹ thuật phần mềm

Giả sử một dịch vụ gặp lỗi sau khi triển khai, đồng thời mức sử dụng CPU tăng. Có ba loại câu hỏi tương ứng ba cách tiếp cận:

| Cấp độ | Câu hỏi | Việc cần làm |
| --- | --- | --- |
| **Mô tả/tương quan** | CPU và lỗi tăng cùng lúc không? | Ghép log theo khoảng thời gian và phiên bản, lập biểu đồ, tính chỉ số mô tả |
| **Giải thích/nhân quả** | Thay đổi nào khiến lỗi tăng? | Xác định biến thay đổi, xem đường đi yêu cầu, phân tích biến gây nhiễu và kiểm chứng có kiểm soát |
| **Giả thuyết** | “Bản phát hành mới gây tăng lỗi ở endpoint X khi có trên N yêu cầu đồng thời” có đúng không? | Thiết lập tình huống đo có thể lặp lại, định nghĩa N, chỉ số lỗi và kết quả bác bỏ |

Tư duy tính toán thể hiện qua bốn thao tác:

1. **Phân rã:** Chia vấn đề thành mạng, ứng dụng, cơ sở dữ liệu và hệ điều hành để định vị nguồn lỗi.
2. **Nhận diện mẫu:** So sánh chuỗi thời gian, nhóm endpoint, phiên bản và tải.
3. **Trừu tượng hóa:** Dùng một sơ đồ nhân quả có các biến quan trọng thay vì đưa mọi chi tiết vào cùng một mô hình.
4. **Thiết kế thuật toán và kiểm chứng:** Tạo phép thu thập chỉ số, nhóm dữ liệu, chạy thử nghiệm có thể lặp lại và đánh giá độ phức tạp của thao tác xử lý.

Một công cụ giám sát có thể phát hiện các biến cùng biến đổi và tự đề xuất giả thuyết. Tuy nhiên, **cảnh báo của thuật toán không tự chứng minh nguyên nhân**. Kết luận cần có thêm hiểu biết về kiến trúc hệ thống và dữ liệu được thu thập.

## 12. Các sai lầm suy luận thường gặp

| Sai lầm | Ví dụ | Cách khắc phục |
| --- | --- | --- |
| **Đồng thời là nhân quả** | Số người dùng và số lỗi cùng tăng nên “người dùng gây lỗi” | Chuẩn hóa theo số yêu cầu, xem lỗi trên mỗi yêu cầu và yếu tố tải |
| **Nhầm thứ tự thời gian với nguyên nhân** | Lỗi xảy ra sau triển khai, vậy chắc chắn do triển khai | So sánh cấu hình, thời điểm, nhóm đối chứng và thay đổi khác |
| **Bỏ qua biến gây nhiễu** | B có tỷ lệ thành công cao nhưng nhận nhiều bài dễ hơn | Phân tầng, cân bằng nhóm và thiết kế phân bổ phù hợp |
| **Lấy tương quan 0 làm bằng chứng độc lập** | r gần 0 nên X không liên quan Y | Vẽ dữ liệu, thử mô hình quan hệ phi tuyến và kiểm tra nhóm |
| **Chọn chỉ số sau khi thấy kết quả** | Chỉ báo cáo một chỉ số đẹp trong hàng chục phép so sánh | Xác định chỉ số chính trước; báo cáo cả kết quả bất lợi |
| **Nhầm tương quan dự báo với nguyên nhân can thiệp** | Một biến dự đoán bệnh tốt nên sửa biến đó sẽ chữa bệnh | Tách dự báo khỏi suy luận nhân quả, nghiên cứu cơ chế và can thiệp phù hợp |
| **Nhầm không đủ bằng chứng với bằng chứng không có tác động** | p-value cao nên hai phiên bản giống hệt nhau | Xem độ bất định, công suất kiểm định và bài toán tương đương nếu cần |
| **Quên tính độc lập của mẫu** | Coi 100.000 request từ 100 người là 100.000 người độc lập | Phân tích theo đúng đơn vị phân nhóm và phụ thuộc trong dữ liệu |
| **Bỏ qua tính phù hợp khi áp dụng** | Thử ở máy mạnh rồi khẳng định kết quả trên thiết bị nhúng | Kiểm tra thêm phần cứng, tải và điều kiện vận hành mục tiêu |

## 13. Bài tập vận dụng

### Bài 1 — Phân loại phát biểu

Cho ba câu:

A. “Những ngày có nhiều lượt truy cập, CPU trung bình cao hơn.”  
B. “Nếu tăng số nhân CPU từ 2 lên 4 trong cùng bài đo, độ trễ p95 sẽ giảm ít nhất 20%.”  
C. “Tăng số nhân CPU trong một thử nghiệm được kiểm soát đã làm giảm độ trễ p95 trên tập yêu cầu được kiểm tra.”

Hãy xác định đâu là **quan sát tương quan**, đâu là **giả thuyết nhân quả có thể kiểm chứng**, đâu là **kết luận nhân quả có điều kiện**, và nêu thêm dữ liệu cần có để chấp nhận câu C.

### Bài 2 — Phát hiện biến gây nhiễu

Một trường học nhận thấy học sinh dùng ứng dụng học trực tuyến nhiều giờ thường đạt điểm cao. Hãy đề xuất ít nhất ba lời giải thích khác nhau, trong đó có một biến gây nhiễu. Sau đó đề xuất một thiết kế nghiên cứu để kiểm tra giả thuyết ứng dụng cải thiện điểm kiểm tra.

### Bài 3 — Tính tương quan

Với các cặp (số yêu cầu đồng thời, độ trễ tính bằng ms):

\[
(1,10),(2,20),(3,30),(4,40)
\]

a) Hệ số Pearson bằng bao nhiêu?  
b) Từ dữ liệu này có thể kết luận tăng số yêu cầu đồng thời làm tăng độ trễ không?  
c) Nếu xuất hiện một điểm dữ liệu rất khác, cần kiểm tra gì trước khi tính lại tương quan?

### Bài 4 — Nghịch lý Simpson

Dựa trên bảng thuật toán A/B ở Mục 6:

a) Tính lại tỷ lệ tổng của A và B.  
b) Giải thích tại sao lựa chọn thuật toán chỉ dựa trên tỷ lệ tổng có thể sai.  
c) Nêu một cách thiết kế thí nghiệm giúp so sánh hai thuật toán công bằng hơn.

### Bài 5 — Thiết kế một kiểm chứng

Bạn cần đánh giá giả thuyết:

> “Dùng cache làm giảm số truy vấn cơ sở dữ liệu nhưng không tăng tỷ lệ trả dữ liệu lỗi thời vượt ngưỡng cho phép.”

Hãy xác định biến can thiệp, ít nhất hai chỉ số kết quả, một biến gây nhiễu, cách phân bổ thử nghiệm và dấu hiệu khiến bạn từ chối triển khai.

## 14. Gợi ý trả lời

**Bài 1:** A mô tả tương quan. B là giả thuyết có biến can thiệp, chỉ số p95 và ngưỡng dự đoán, nhưng cần bổ sung đối tượng, bài đo và thời gian. C là kết luận có điều kiện nếu có thử nghiệm đáng tin cậy; phải biết cách phân bổ tải, số lần lặp, độ bất định, cấu hình và các yếu tố thay đổi đồng thời.

**Bài 2:** Có thể vì ứng dụng giúp học sinh học tốt hơn; học sinh vốn chăm học nên dùng ứng dụng nhiều và đạt điểm cao; gia đình có hỗ trợ học tập vừa tạo điều kiện dùng ứng dụng vừa hỗ trợ điểm số; hoặc những học sinh điểm cao được khuyến khích dùng ứng dụng. Có thể thiết kế thử nghiệm với phân nhóm ngẫu nhiên đủ điều kiện, thống nhất nội dung giảng dạy, đo điểm đầu kỳ và cuối kỳ bằng cùng chuẩn, đồng thời bảo vệ quyền lợi học sinh.

**Bài 3:** a) **r = 1**. b) **Chưa**, vì tương quan hoàn hảo trong bốn điểm vẫn không xác định được nguyên nhân. c) Kiểm tra điểm ngoại lai có phải lỗi ghi nhận, khác đơn vị hay tình huống thực; vẽ đồ thị và cân nhắc kết quả có phụ thuộc quá lớn vào một điểm hay không.

**Bài 4:** a) A = 48/120 = **40%**, B = 84/120 = **70%**. b) B nhận nhiều bài dễ trong khi A nhận nhiều bài khó, nên tỷ lệ tổng bị chi phối bởi cơ cấu mẫu. c) Dùng cùng tập bài toán cho cả hai thuật toán với điều kiện tương đương, hoặc phân bổ ngẫu nhiên và cân bằng độ khó; phân tích kết quả theo nhóm cũng như tổng thể.

**Bài 5:** Biến X là chính sách cache bật/tắt; kết quả có thể là số truy vấn DB trên một yêu cầu và tỷ lệ phản hồi lỗi thời. Biến gây nhiễu có thể là loại endpoint, lưu lượng hoặc phân bố yêu cầu theo thời gian. Có thể phân nhóm các yêu cầu/đối tượng phù hợp theo cơ chế ổn định, chú ý cache dùng chung có thể khiến hai nhóm ảnh hưởng lẫn nhau. Không triển khai nếu nguy cơ dữ liệu lỗi thời vượt ngưỡng đã xác định hoặc chỉ số bảo vệ xấu đi nghiêm trọng dù truy vấn DB giảm.

## 15. Tổng kết kiến thức

**Tương quan** là dấu hiệu để đặt câu hỏi; **quan hệ nhân quả** là kết luận về điều gì thay đổi khi ta can thiệp; **giả thuyết cần kiểm chứng** là cách biến một ý tưởng thành dự đoán có thể bị kiểm tra và bác bỏ. Phân biệt chúng giúp tránh nhầm lẫn giữa **mô tả dữ liệu**, **dự đoán kết quả** và **quyết định thay đổi hệ thống**.

Trong khoa học máy tính, một chương trình có thể tính hệ số tương quan rất nhanh, một truy vấn SQL có thể tổng hợp hàng triệu bản ghi và một mô hình AI có thể dự đoán chính xác. Nhưng **thuật toán đúng không bảo đảm diễn giải đúng**: ta vẫn cần hiểu cách dữ liệu được tạo, cơ chế hoạt động của hệ thống, thiết kế phép thử, sai số đo và giới hạn của kết luận. Đó chính là giá trị của tư duy tính toán khi đi từ số liệu tới quyết định kỹ thuật có cơ sở.
