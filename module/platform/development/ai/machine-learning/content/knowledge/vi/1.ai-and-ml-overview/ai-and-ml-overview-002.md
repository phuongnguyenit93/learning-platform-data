# Ba hướng giải quyết bài toán bằng tìm kiếm, suy luận và học từ dữ liệu

Trong trí tuệ nhân tạo (AI), cùng một yêu cầu thực tế có thể dẫn đến những cách giải rất khác nhau. **Tìm kiếm** khám phá các phương án để đạt mục tiêu; **suy luận** rút ra kết luận từ tri thức đã biểu diễn; **học từ dữ liệu** xây dựng mô hình dự đoán hoặc phát hiện quy luật từ ví dụ quan sát được. Không có cách nào luôn tốt nhất: lựa chọn phụ thuộc vào điều ta đã biết, dữ liệu sẵn có và kết quả cần tạo ra.

Trong mô-đun **AI_MACHINE_LEARNING**, đây là bước đầu của việc chuyển một vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy. Với nhánh học máy, các bước tiếp theo gồm chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và kiểm tra khả năng khái quát hóa.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu một vấn đề thành **không gian trạng thái và mục tiêu**, **sự kiện và quy tắc**, hoặc **đặc trưng và nhãn/đầu ra**.
2. Phân biệt vai trò, đầu vào, đầu ra và cách đánh giá của ba hướng giải.
3. Chọn một hướng giải cho từng phần việc và nhận ra khi nào cần kết hợp nhiều hướng.
4. Nhận diện những lỗi thường gặp: tối ưu sai hàm chi phí, suy diễn từ dữ kiện thiếu, rò rỉ dữ liệu và đánh giá mô hình thiếu khách quan.

## 1. Một tình huống, ba câu hỏi khác nhau

Giả sử một đơn vị giao hàng muốn xây dựng hệ thống hỗ trợ điều phối. Hệ thống phải trả lời:

| Câu hỏi nghiệp vụ | Kết quả mong muốn | Hướng giải phù hợp |
| --- | --- | --- |
| Từ kho A tới điểm D nên đi qua những điểm nào để tốn ít thời gian nhất? | Một lộ trình khả thi có tổng thời gian nhỏ nhất | **Tìm kiếm** trên đồ thị tuyến đường |
| Đơn hàng này có cần kiểm tra đóng gói hoặc đổi loại phương tiện theo quy định nội bộ không? | Kết luận kèm điều kiện/quy tắc làm căn cứ | **Suy luận** từ sự kiện và quy tắc |
| Với thông tin biết trước lúc nhận đơn, khả năng giao trễ là bao nhiêu? | Điểm rủi ro hoặc xác suất dự đoán | **Học từ dữ liệu** giao hàng trước đây |

Điểm quan trọng là **câu hỏi cần trả lời**, chứ không chỉ tên miền ứng dụng. “Giao hàng” không mặc định là bài toán học máy; một hệ thống giao hàng có thể dùng cả ba hướng.

## 2. Hướng thứ nhất: tìm kiếm trong không gian trạng thái

### 2.1. Bản chất và cách mô hình hóa

Tìm kiếm trong AI là quá trình **xét các trạng thái và phép chuyển trạng thái** để tìm đường đi đến mục tiêu. Nó khác với thao tác tìm từ khóa trong tài liệu hoặc truy vấn bản ghi trong cơ sở dữ liệu.

Một bài toán tìm kiếm thường được mô tả bởi:

- **Tập trạng thái** \(S\): các vị trí hoặc cấu hình có thể xuất hiện.
- **Trạng thái đầu** \(s_0\): nơi bắt đầu.
- **Hành động/phép chuyển** \(A\), \(T\): từ một trạng thái có thể chuyển sang trạng thái nào.
- **Điều kiện đích** \(G\): khi nào xem là giải xong.
- **Chi phí** \(c\): thời gian, quãng đường, tiền hoặc nguồn lực cần tối ưu.
- **Ràng buộc**: đường cấm, giới hạn phương tiện, tải trọng hoặc thời gian.

Trong ví dụ giao hàng, trạng thái có thể đơn giản là vị trí hiện tại, hành động là đi theo một tuyến đường, mục tiêu là đến D. Nếu thời gian phụ thuộc vào giờ xuất phát, trạng thái có thể cần thêm **thời điểm**; nếu xe có giới hạn pin, có thể cần thêm **mức pin**. Mô hình thiếu biến quan trọng có thể cho lời giải không dùng được.

### 2.2. Ví dụ đường đi ngắn nhất

Giả sử đồ thị có các tuyến đường một chiều với thời gian ước tính như sau:

| Tuyến | A → B | A → C | C → B | B → D | C → D |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thời gian (phút) | 4 | 2 | 1 | 5 | 8 |

Các lộ trình hợp lệ từ A đến D gồm:

- A → B → D: **4 + 5 = 9 phút**.
- A → C → D: **2 + 8 = 10 phút**.
- A → C → B → D: **2 + 1 + 5 = 8 phút**.

Vì vậy, với các chi phí đã cho, lộ trình tối ưu là **A → C → B → D, tổng 8 phút**. Câu trả lời này đúng cho mô hình đồ thị và thời gian giả định, chưa bảo đảm đúng khi ùn tắc hoặc điều kiện thực tế thay đổi.

Ví dụ Python sử dụng **Dijkstra**, phù hợp khi trọng số các cạnh không âm:

~~~python
from heapq import heappop, heappush

graph = {
    "A": {"B": 4, "C": 2},
    "B": {"D": 5},
    "C": {"B": 1, "D": 8},
    "D": {},
}


def shortest_path(graph, start, goal):
    queue = [(0, start)]
    best = {start: 0}
    previous = {}

    while queue:
        cost, node = heappop(queue)
        if cost != best[node]:  # Bỏ bản ghi cũ trong hàng đợi
            continue
        if node == goal:
            path = [goal]
            while path[-1] != start:
                path.append(previous[path[-1]])
            return list(reversed(path)), cost

        for neighbor, weight in graph[node].items():
            new_cost = cost + weight
            if new_cost < best.get(neighbor, float("inf")):
                best[neighbor] = new_cost
                previous[neighbor] = node
                heappush(queue, (new_cost, neighbor))

    return None, float("inf")  # Không có đường đến đích


print(shortest_path(graph, "A", "D"))
# (['A', 'C', 'B', 'D'], 8)
~~~

### 2.3. Chọn thuật toán và đánh giá

| Thuật toán | Dùng khi | Lưu ý |
| --- | --- | --- |
| BFS (tìm kiếm theo chiều rộng) | Các bước đi có cùng chi phí và cần ít bước nhất | Không tối ưu tổng thời gian khi trọng số khác nhau |
| DFS (tìm kiếm theo chiều sâu) | Muốn duyệt/thử các khả năng, bộ nhớ có thể hạn chế | Không bảo đảm tìm lời giải ngắn nhất |
| Dijkstra | Đồ thị có trọng số không âm, cần đường đi chi phí thấp nhất | Không sử dụng trực tiếp với cạnh có trọng số âm |
| A* | Có hàm ước lượng chi phí còn lại tới đích | Tính tối ưu cần điều kiện thích hợp đối với heuristic |

Đánh giá lời giải tìm kiếm bằng **tính hợp lệ**, **khả năng đến đích**, **tổng chi phí** và **thời gian/bộ nhớ tính toán**. Một thuật toán trả về tuyến 8 phút chỉ có ý nghĩa nếu đồ thị, ràng buộc và định nghĩa “phút” phản ánh đúng yêu cầu.

## 3. Hướng thứ hai: suy luận từ tri thức và quy tắc

### 3.1. Bản chất và cách mô hình hóa

Suy luận sử dụng những gì đã biết để xác định kết luận nào được phép rút ra. Thành phần cơ bản gồm:

- **Sự kiện (facts):** dữ liệu được xác nhận, chẳng hạn “đơn có hàng dễ vỡ”.
- **Quy tắc (rules):** quan hệ có điều kiện, chẳng hạn “nếu dễ vỡ mà chưa có đóng gói bảo vệ thì cần kiểm tra”.
- **Cơ chế suy luận:** áp dụng quy tắc vào các sự kiện để tìm kết luận.
- **Lời giải thích:** chỉ ra sự kiện và quy tắc nào dẫn đến kết luận.

Ví dụ, đơn vị giao hàng đặt **hai quy định giả định chỉ để minh họa**, không phải quy định pháp luật hay tiêu chuẩn chung:

1. Nếu hàng **dễ vỡ** và **chưa đóng gói bảo vệ**, chuyển đơn sang kiểm tra thủ công.
2. Nếu đơn **nặng hơn 20 kg**, chuyển đơn sang kiểm tra loại phương tiện phù hợp.

Với đơn số 101 có hàng dễ vỡ, chưa có đóng gói bảo vệ và nặng 8 kg, quy tắc thứ nhất được kích hoạt. Hệ thống kết luận **cần kiểm tra thủ công**, kèm lý do “hàng dễ vỡ chưa có đóng gói bảo vệ”. Không cần huấn luyện mô hình từ dữ liệu lịch sử để đưa ra kết luận này.

### 3.2. Minh họa bằng mã

~~~python
def evaluate_order(order):
    required = ("fragile", "protective_packaging", "weight_kg")
    if any(order.get(field) is None for field in required):
        return "THIEU_DU_LIEU", ["Chưa đủ dữ kiện để áp dụng quy tắc"]

    reasons = []
    if order["fragile"] and not order["protective_packaging"]:
        reasons.append("Hàng dễ vỡ chưa có đóng gói bảo vệ")
    if order["weight_kg"] > 20:
        reasons.append("Cần kiểm tra phương tiện cho đơn trên 20 kg")

    return ("CAN_KIEM_TRA" if reasons else "KHONG_KICH_HOAT_QUY_TAC"), reasons


order_101 = {
    "fragile": True,
    "protective_packaging": False,
    "weight_kg": 8,
}
print(evaluate_order(order_101))
# ('CAN_KIEM_TRA', ['Hàng dễ vỡ chưa có đóng gói bảo vệ'])
~~~

Đây là một **hệ quy tắc nhỏ**, chưa phải công cụ suy luận tổng quát. Cơ chế **suy diễn tiến** bắt đầu từ dữ kiện và áp dụng quy tắc để tạo thêm kết luận; **suy diễn lùi** bắt đầu từ kết luận muốn kiểm chứng rồi tìm các điều kiện làm cho kết luận đúng. Trong các hệ thống phức tạp hơn, tri thức có thể được biểu diễn bằng logic mệnh đề, logic vị từ, ontology hoặc các luật có ưu tiên.

### 3.3. Điểm mạnh và giới hạn

Suy luận phù hợp khi chính sách tương đối rõ, yêu cầu **giải thích và kiểm tra tuân thủ** cao. Tuy nhiên, cần xử lý ba tình huống thường gặp:

- **Thiếu sự kiện:** chưa biết đã đóng gói bảo vệ hay chưa không đồng nghĩa với “chưa đóng gói”; ví dụ mã trả về trạng thái thiếu dữ liệu.
- **Quy tắc xung đột:** hai luật có thể đưa ra hành động trái ngược; cần quy định ưu tiên hoặc chuyển kiểm tra thủ công.
- **Tri thức lỗi thời:** chính sách thay đổi thì luật phải được cập nhật; hệ thống không tự học quy định mới từ những lần áp dụng trước.

Đánh giá hệ suy luận bằng độ đúng của quy tắc so với chính sách đã phê duyệt, mức bao phủ tình huống, khả năng giải thích, xử lý xung đột và các ca có dữ kiện thiếu. **“Suy luận” ở đây là suy luận trên tri thức biểu diễn tường minh**; không nên nhầm với bước “inference” dùng mô hình học máy đã huấn luyện để tạo dự đoán.

## 4. Hướng thứ ba: học từ dữ liệu

### 4.1. Bản chất và cách mô hình hóa

Khi không thể viết quy tắc chính xác cho mọi tình huống nhưng có dữ liệu quan sát đủ phù hợp, ta có thể huấn luyện mô hình để tìm quy luật thống kê. Trong **học có giám sát**, mỗi mẫu thường gồm:

- **Đặc trưng (features, X):** dữ kiện có thể biết lúc dự đoán, ví dụ quãng đường dự kiến, số điểm dừng, có phải giờ cao điểm hay không, dự báo mưa.
- **Nhãn (label, y):** điều muốn dự đoán, ví dụ giao trễ (1) hay đúng giờ (0), được xác định sau khi giao hàng.
- **Mô hình:** hàm học từ dữ liệu để ánh xạ đặc trưng sang dự đoán, ví dụ hồi quy logistic hoặc cây quyết định.
- **Hàm đánh giá:** thước đo cho biết dự đoán trên các đơn chưa thấy tốt đến đâu.

Bài toán “đơn này có nguy cơ giao trễ?” là **phân loại nhị phân** nếu nhãn là trễ/không trễ. Bài toán “trễ bao nhiêu phút?” là **hồi quy** nếu đầu ra là một con số liên tục. Khi dữ liệu chưa có nhãn, những phương pháp như phân cụm thuộc **học không giám sát**, đặt ra câu hỏi khác.

| Thuộc tính của một đơn | Giá trị minh họa | Có thể dùng khi nào? |
| --- | --- | --- |
| Quãng đường dự kiến | 12,5 km | Biết trước khi giao |
| Số điểm dừng dự kiến | 3 | Biết khi lập tuyến |
| Giờ cao điểm | Có | Biết khi lên lịch |
| Dự báo mưa | Có | Biết tại thời điểm dự đoán |
| Giao trễ thực tế | Có/không | **Chỉ biết sau khi giao**, dùng làm nhãn |

Đây là **một bản ghi minh họa cấu trúc dữ liệu**, không phải tập dữ liệu đủ để huấn luyện hay chứng minh hiệu năng mô hình.

### 4.2. Quy trình học máy cơ bản

1. **Xác định đầu ra và thời điểm dự đoán.** Ví dụ: đánh giá nguy cơ giao trễ ngay khi chấp nhận đơn; xác định “trễ” là sau thời hạn đã hứa.
2. **Thu thập và kiểm tra dữ liệu.** Xử lý giá trị thiếu, trùng lặp, đơn hủy, nhãn sai và khác biệt giữa chi nhánh/khoảng thời gian.
3. **Tạo đặc trưng đúng thời điểm.** Chỉ dùng thông tin sẵn có trước lúc dự đoán. Tránh sử dụng giờ giao thực tế, trạng thái hoàn thành hoặc số phút trễ làm đầu vào.
4. **Tách dữ liệu huấn luyện/kiểm tra.** Trong dữ liệu giao hàng có diễn tiến theo thời gian, huấn luyện trên đơn cũ và kiểm tra trên đơn mới thường mô phỏng triển khai tốt hơn chia ngẫu nhiên.
5. **Huấn luyện và so sánh với mốc đơn giản.** Ví dụ so hồi quy logistic, cây quyết định với cách luôn đoán “đúng giờ” hoặc quy tắc hiện có.
6. **Phân tích lỗi và khả năng khái quát hóa.** Kiểm tra sai sót theo giờ cao điểm, thời tiết, khu vực; theo dõi hiệu năng sau triển khai khi phân phối dữ liệu thay đổi.

Ví dụ khung mã với **pandas** và **scikit-learn**; cần tệp dữ liệu thực tế có các cột được nêu và đủ quan sát thuộc hai lớp để chạy:

~~~python
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Mỗi dòng là một đơn đã hoàn thành; order_time là lúc nhận đơn.
df = pd.read_csv("delivery_history.csv", parse_dates=["order_time"])
df = df.sort_values("order_time")

features = ["distance_km", "stop_count", "peak_hour", "rain_forecast"]
target = "late"  # 1: trễ, 0: đúng giờ

cut = int(len(df) * 0.8)
train, test = df.iloc[:cut], df.iloc[cut:]

model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(max_iter=1000),
)
model.fit(train[features], train[target])
prediction = model.predict(test[features])
print(classification_report(test[target], prediction, zero_division=0))
~~~

Mã minh họa một **baseline học máy cổ điển**. Trước khi sử dụng trong sản phẩm, còn cần kiểm tra chất lượng nhãn, dữ liệu thiếu, tính đại diện của tập kiểm tra, khả năng có nhiều đơn liên quan cùng một chuyến và cách chọn ngưỡng cảnh báo. Nếu một đặc trưng chỉ hình thành **sau** khi kết quả giao hàng đã biết, đưa nó vào huấn luyện gây **rò rỉ dữ liệu**: điểm kiểm tra có thể cao nhưng hệ thống không dự đoán được ngoài thực tế.

### 4.3. Đo đúng thứ cần đo

Với bài toán phân loại giao trễ, không nên chỉ nhìn **accuracy (độ chính xác tổng thể)**. Nếu 95% đơn đúng giờ, mô hình luôn dự đoán “đúng giờ” cũng đạt accuracy 95% nhưng bỏ sót toàn bộ đơn trễ.

Hai chỉ số thường cần xem thêm:

- **Precision của lớp “trễ”:** trong các đơn được cảnh báo trễ, có bao nhiêu đơn thực sự trễ? Quan trọng khi cảnh báo sai gây tốn chi phí xử lý.
- **Recall của lớp “trễ”:** trong các đơn thực sự trễ, phát hiện được bao nhiêu? Quan trọng khi bỏ sót gây tổn thất lớn.

Ngoài ra có thể dùng F1, ma trận nhầm lẫn, PR-AUC hoặc đánh giá hiệu chuẩn xác suất khi phù hợp. Việc chọn chỉ số và ngưỡng dự đoán phải gắn với **chi phí nghiệp vụ của báo động sai và bỏ sót**. Mô hình học được từ dữ liệu quá khứ cũng có thể giảm hiệu quả khi quy trình giao hàng, mùa vụ hoặc hành vi người dùng thay đổi.

## 5. So sánh ba hướng giải

| Tiêu chí | Tìm kiếm | Suy luận | Học từ dữ liệu |
| --- | --- | --- | --- |
| Đầu vào cốt lõi | Trạng thái, hành động, đích, chi phí | Sự kiện, luật, quan hệ tri thức | Dữ liệu quan sát, đặc trưng, nhãn (nếu có giám sát) |
| Câu hỏi đặc trưng | “Đi thế nào để đạt đích?” | “Từ điều đã biết suy ra gì?” | “Từ ví dụ trước, dự đoán gì cho trường hợp mới?” |
| Đầu ra | Kế hoạch, đường đi, chuỗi hành động | Kết luận và căn cứ | Dự đoán, điểm số, nhóm hoặc mô hình |
| Điều kiện thuận lợi | Mô hình trạng thái/chuyển tiếp rõ | Quy tắc có thể phát biểu tường minh | Dữ liệu đủ, đáng tin và đại diện |
| Rủi ro chính | Không gian tìm kiếm quá lớn, mô hình chi phí sai | Luật thiếu, xung đột hoặc lỗi thời | Thiên lệch dữ liệu, quá khớp, rò rỉ, thay đổi phân phối |
| Kiểm chứng | Tính hợp lệ, chi phí, tài nguyên tính toán | Tính đúng luật, khả năng giải thích, ca biên | Hiệu năng trên dữ liệu chưa thấy, phân tích sai số, khái quát hóa |

**Một dấu hiệu phân biệt nhanh:** nếu đã có các bước đi và chi phí rõ ràng, bắt đầu từ tìm kiếm; nếu đã có luật cần áp dụng nhất quán, bắt đầu từ suy luận; nếu cần dự đoán một đại lượng khó viết thành luật nhưng có nhiều ví dụ lịch sử, cân nhắc học từ dữ liệu.

Đây không phải phép phân loại tuyệt đối. Tìm kiếm có thể dùng heuristic học từ dữ liệu; suy luận có thể cung cấp ràng buộc cho tìm kiếm; đầu ra của mô hình học máy có thể tham gia lập kế hoạch. Quan trọng là chỉ ra **phần nào được giải bằng cơ chế nào**.

## 6. Kết hợp trong một hệ thống

Một hệ thống giao hàng thực tế có thể tổ chức luồng xử lý như sau:

~~~mermaid
flowchart TD
    A[Nhận đơn và dữ kiện tại thời điểm đặt] --> B{Kiểm tra quy tắc}
    B -->|Thiếu dữ liệu hoặc cần kiểm tra| C[Chuyển xử lý thủ công]
    B -->|Hợp lệ| D[Tìm tuyến đáp ứng ràng buộc]
    D --> E[Trích xuất đặc trưng của đơn và tuyến]
    E --> F[Mô hình dự đoán nguy cơ trễ]
    F --> G[Đề xuất lịch giao hoặc cảnh báo]
~~~

Giải pháp kết hợp có những điểm cần thiết kế rõ:

- **Ranh giới trách nhiệm:** quy tắc nội bộ quyết định điều kiện được phép; thuật toán tìm kiếm tạo tuyến hợp lệ; mô hình ước tính rủi ro chưa được luật và đồ thị mô tả hết.
- **Định nghĩa mục tiêu thống nhất:** tuyến nhanh nhất chưa chắc làm giảm tỷ lệ giao trễ nếu còn thời gian chờ tại điểm nhận hàng hoặc những rủi ro khác.
- **Vòng phản hồi:** khi các cảnh báo làm thay đổi cách điều phối, dữ liệu mới phản ánh chính sách điều phối mới; cần theo dõi chất lượng nhãn, sự dịch chuyển dữ liệu và đánh giá lại mô hình.
- **Khả năng kiểm tra:** lưu căn cứ của kết luận theo luật, tuyến và chi phí đã tính, phiên bản mô hình và thời điểm dự đoán để giải thích hoặc kiểm toán kết quả.

Không phải mọi phần việc đều cần dùng AI hay học máy. Nếu một công thức đơn giản hoặc truy vấn dữ liệu đáp ứng tốt yêu cầu, đó có thể là giải pháp dễ kiểm soát hơn. Chỉ bổ sung tìm kiếm, suy luận hay học máy khi cấu trúc bài toán thực sự cần đến chúng.

## 7. Tự luyện tập

**Bài 1 — Xác định hướng giải.** Với mỗi yêu cầu sau, hãy chọn hướng chính và giải thích đầu vào/đầu ra:

a. Từ 20 điểm giao và các tuyến có thời gian đi đã biết, tìm thứ tự giao phù hợp giới hạn 8 giờ làm việc.

b. Nếu khách chưa xác minh danh tính và giá trị đơn vượt ngưỡng nội bộ, đơn phải được kiểm tra trước khi xuất kho.

c. Dựa trên lịch sử giao hàng, dự đoán số phút giao trễ cho đơn vừa nhận.

**Bài 2 — Kiểm tra mô hình tìm kiếm.** Với bảng tuyến A, B, C, D ở mục 2, nếu tuyến C → B bị đóng, lộ trình còn lại nào có thời gian thấp nhất? Nếu thêm điều kiện mọi tuyến đều tốn số phút như nhau, thuật toán nào có thể ưu tiên thay cho Dijkstra?

**Bài 3 — Tư duy dữ liệu.** Một đội huấn luyện mô hình dự đoán trễ dùng các cột: giờ nhận đơn, quãng đường dự kiến, mưa dự báo, giờ giao thực tế, số điểm dừng dự kiến. Cột nào không được dùng nếu dự đoán thực hiện ngay lúc nhận đơn? Vì sao chia ngẫu nhiên toàn bộ đơn quá khứ có thể cho đánh giá lạc quan?

### Gợi ý tự đối chiếu

- **Bài 1:** a là tìm kiếm/lập kế hoạch có ràng buộc; b là suy luận theo quy tắc; c là học có giám sát dạng hồi quy. Các bài phức tạp có thể cần kết hợp thêm hướng khác.
- **Bài 2:** khi bỏ C → B, tuyến A → B → D có chi phí **9 phút**, tốt hơn A → C → D (10 phút). Nếu mọi bước có cùng chi phí, **BFS** tìm đường có ít bước nhất và cũng tối ưu chi phí theo số bước.
- **Bài 3:** không dùng **giờ giao thực tế**, vì nó chưa tồn tại tại thời điểm nhận đơn và có thể tiết lộ kết quả; đây là rò rỉ dữ liệu. Chia ngẫu nhiên có thể trộn đơn của cùng giai đoạn hoặc cùng chuyến giao giữa tập huấn luyện và kiểm tra, khiến kết quả không phản ánh khả năng dự đoán các đơn ở thời điểm tương lai.

## Tổng kết

Ba hướng tiếp cận đặt ra ba loại câu hỏi khác nhau:

- **Tìm kiếm:** biểu diễn trạng thái, hành động, đích và chi phí để tìm chuỗi hành động khả thi hoặc tối ưu.
- **Suy luận:** biểu diễn sự kiện và quy tắc để đưa ra kết luận có căn cứ, đồng thời xử lý dữ kiện thiếu hoặc luật xung đột.
- **Học từ dữ liệu:** biến quan sát thành đặc trưng và mục tiêu học, huấn luyện mô hình, đánh giá trên dữ liệu chưa thấy và phân tích khả năng khái quát hóa.

Khi nhận một yêu cầu mới, hãy thử viết một câu: **“Hệ thống phải trả lời câu hỏi gì, dựa vào thông tin nào và thế nào là câu trả lời tốt?”** Câu trả lời sẽ giúp chọn cách mô hình hóa và hướng giải trước khi chọn thuật toán hoặc thư viện.
