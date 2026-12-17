# Xây dựng hệ luật hoặc Bayesian network cho bài toán suy luận nhỏ

Một hệ thống suy luận nhỏ có thể giúp chuyển các quan sát rời rạc thành kết luận hoặc bước kiểm tra tiếp theo. Ví dụ, khi máy in mạng không in được, người vận hành cần xem xét một số nguyên nhân như mất kết nối, lỗi nguồn, hết giấy, kẹt giấy hoặc hàng đợi in bị treo. Có thể mã hóa kiến thức chẩn đoán bằng **hệ luật** hoặc biểu diễn quan hệ bất định giữa nguyên nhân và dấu hiệu bằng **Bayesian network**.

Hai cách tiếp cận giải quyết những khía cạnh khác nhau. Hệ luật phù hợp khi kiến thức có thể diễn đạt thành điều kiện rõ ràng và hành động kiểm tra cụ thể. Bayesian network phù hợp khi nhiều nguyên nhân có thể đồng thời tồn tại, bằng chứng không chắc chắn và cần cập nhật mức tin cậy khi có quan sát mới. Không nên xem xác suất hậu nghiệm là kết luận chắc chắn hoặc biến một luật nghiệp vụ thành xác suất nếu chưa có dữ liệu hay chuyên gia hiệu chỉnh.

Bài thuộc chương **Dự án thực hành** của module **AI_MACHINE_LEARNING**. Người học sẽ xây dựng một bài toán suy luận nhỏ theo cùng một tình huống, chọn một trong hai nhánh triển khai, kiểm tra kết quả bằng ca thử và ghi rõ giới hạn của hệ thống.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Chuyển một tình huống thực tế thành bài toán suy luận có mục tiêu và phạm vi rõ ràng.
2. Phân biệt fact, rule, hypothesis, evidence và conclusion.
3. Thiết kế hệ luật với điều kiện, kết luận, độ ưu tiên và giải thích.
4. Mô hình hóa biến nguyên nhân và biến quan sát trong Bayesian network.
5. Xây dựng DAG và bảng xác suất có điều kiện (CPT).
6. Thực hiện suy luận tiến trong hệ luật và suy luận xác suất trong Bayesian network.
7. Kiểm tra tính nhất quán, xung đột, dữ kiện thiếu và độ nhạy với giả định.
8. Đánh giá kết quả trên các ca kiểm thử độc lập với ví dụ dùng để xây dựng hệ thống.
9. Ghi nhận nguồn gốc tri thức, giả định xác suất và giới hạn sử dụng.
10. Trình bày kết quả sao cho người dùng hiểu được bằng chứng và bước kiểm tra tiếp theo.

## 2. Chọn bài toán nhỏ và xác định phạm vi

Một dự án suy luận tốt nên có số lượng biến vừa phải, quan hệ đủ rõ để kiểm tra bằng tay và đầu ra có thể đối chiếu. Bài này dùng tình huống:

**Máy in mạng của một văn phòng không in được.** Người hỗ trợ cần xác định nhóm nguyên nhân có khả năng liên quan và đề xuất bước kiểm tra tiếp theo.

### 2.1. Mục tiêu của hệ thống

Hệ thống nhận các quan sát như:

- Máy in hiển thị trạng thái offline;
- Máy tính có kết nối tới gateway;
- Ping tới địa chỉ máy in thất bại hoặc thành công;
- Đèn giấy báo lỗi;
- Lệnh in vẫn nằm trong hàng đợi.

Đầu ra có thể là:

- Các bước kiểm tra nên thực hiện;
- Một hoặc nhiều giả thuyết nguyên nhân;
- Mức xác suất hậu nghiệm của từng giả thuyết nếu dùng Bayesian network;
- Lý do hệ thống đưa ra gợi ý;
- Trạng thái chưa đủ thông tin và yêu cầu thu thập thêm bằng chứng.

### 2.2. Phạm vi không bao gồm

Dự án không tự động sửa cấu hình mạng, xóa hàng đợi, khởi động lại thiết bị hoặc thay linh kiện. Hệ thống chỉ hỗ trợ suy luận và đề xuất kiểm tra. Người vận hành xác minh trước khi thực hiện hành động có thể làm mất dữ liệu hoặc ảnh hưởng người dùng khác.

Không xây dựng mô hình tổng quát cho mọi loại máy in. Ta giả định một máy in mạng văn phòng với các triệu chứng và nguyên nhân đã liệt kê. Nếu thiết bị hoặc môi trường khác, cần bổ sung tri thức và kiểm định lại.

### 2.3. Câu hỏi suy luận

Cần phân biệt hai loại câu hỏi:

- **Chẩn đoán:** nguyên nhân nào có thể giải thích các quan sát hiện tại?
- **Hành động tiếp theo:** nên kiểm tra gì để phân biệt các nguyên nhân còn khả dĩ?

Một hệ thống tốt không chỉ đưa ra nhãn nguyên nhân. Nó cần cho biết quan sát nào hỗ trợ giả thuyết, điều gì chưa biết và bước kiểm tra nào có thể làm giảm bất định.

## 3. Mô tả tri thức của bài toán

Để hai phương pháp có thể so sánh, ta thống nhất một bộ biến và thuật ngữ.

### 3.1. Các giả thuyết nguyên nhân

| Ký hiệu | Biến | Ý nghĩa khi bằng 1 |
|---|---|---|
| N | NetworkFault | Có lỗi đường truyền/kết nối mạng tới máy in |
| D | DeviceFault | Máy in mất nguồn hoặc có lỗi thiết bị khiến không phản hồi |
| Q | QueueStuck | Hàng đợi hoặc dịch vụ in bị treo |
| P | PaperJam | Có kẹt giấy hoặc lỗi đường dẫn giấy |
| E | PaperEmpty | Máy in hết giấy hoặc khay giấy không được nhận diện |

Các biến này được xem là nhị phân để giữ dự án nhỏ. Trong thực tế, “lỗi mạng” có thể gồm sai IP, VLAN, Wi-Fi, cáp hoặc firewall; “lỗi thiết bị” có thể gồm nguồn, card mạng hoặc firmware. Cần tách biến khi dữ liệu và mục tiêu yêu cầu.

### 3.2. Các biến quan sát

| Ký hiệu | Biến | Ý nghĩa khi bằng 1 |
|---|---|---|
| O | PrinterOffline | Giao diện quản lý hiển thị máy in offline |
| W | PaperWarning | Đèn hoặc giao diện báo lỗi giấy |
| J | JobPending | Có lệnh in còn chờ trong hàng đợi |

Các quan sát này không phải nguyên nhân. Ví dụ, máy in offline có thể do lỗi mạng hoặc thiết bị mất nguồn. Một lệnh in pending có thể do queue bị treo, nhưng cũng có thể chỉ là hệ quả của máy in offline.

### 3.3. Dữ kiện có thể thu thập thêm

Trong nhánh hệ luật, có thể dùng các phép kiểm tra bổ sung:

- `gateway_reachable`: máy tính liên lạc được với gateway;
- `printer_ping_ok`: ping tới máy in thành công;
- `printer_web_ui_reachable`: truy cập giao diện quản trị máy in được;
- `paper_path_clear`: đã kiểm tra và xác nhận đường dẫn giấy thông;
- `test_page_printed`: trang thử đã in thành công.

Các dữ kiện này cần được đo hoặc xác nhận. Không suy ra `printer_ping_ok` chỉ từ việc gateway hoạt động.

### 3.4. Phân biệt “false” và “unknown”

Một trường chưa kiểm tra phải có trạng thái **unknown**, không được tự động coi là false.

Ví dụ:

- `paper_warning = false`: đã kiểm tra và không thấy cảnh báo giấy;
- `paper_warning = unknown`: chưa xem đèn hoặc trạng thái trên thiết bị.

Nếu gộp unknown thành false, hệ thống có thể kết luận sai rằng một nguyên nhân đã bị loại trừ. Với hệ luật, có thể biểu diễn fact chỉ khi đã xác nhận. Với Bayesian network, bằng chứng chưa quan sát được thì để biến ở trạng thái chưa biết và marginalize khi suy luận.

## 4. Biểu diễn tri thức bằng hệ luật

Hệ luật biểu diễn tri thức dưới dạng điều kiện–kết luận:

\[
\text{IF condition}_1 \land \text{condition}_2
\quad\text{THEN conclusion.}
\]

Một luật có thể tạo ra fact mới, khuyến nghị kiểm tra hoặc yêu cầu chuyển cấp. Luật nên có mã định danh, nguồn, giải thích và phạm vi áp dụng.

### 4.1. Fact và rule

- **Fact:** thông tin đã được quan sát hoặc xác nhận;
- **Rule:** quan hệ điều kiện–kết luận do chuyên gia hoặc quy trình xác định;
- **Derived fact:** kết luận trung gian được suy ra từ các fact và rule;
- **Action:** bước kiểm tra hoặc xử lý được đề xuất;
- **Unknown:** thông tin chưa có, không phải kết quả phủ định.

Ví dụ, nếu gateway reachable và printer ping fail, hệ thống có thể đề xuất kiểm tra nguồn và liên kết mạng của máy in. Nó không nên kết luận chắc chắn “hỏng card mạng”, vì máy in có thể đang tắt hoặc IP đã thay đổi.

### 4.2. Bộ luật ban đầu

| Rule ID | Điều kiện | Kết luận/khuyến nghị | Giải thích |
|---|---|---|---|
| R1 | gateway_reachable AND printer_ping_failed | inspect_printer_power_and_network_link | Gateway hoạt động nhưng máy in không phản hồi; cần kiểm tra thiết bị và liên kết |
| R2 | printer_web_ui_reachable AND job_pending | inspect_print_queue_and_driver | Máy in có thể truy cập nhưng lệnh vẫn chờ; kiểm tra queue/driver |
| R3 | paper_warning | inspect_paper_path | Có dấu hiệu lỗi giấy; kiểm tra khay và đường dẫn giấy |
| R4 | printer_ping_ok AND job_pending | check_print_service_and_queue | Máy in phản hồi mạng nhưng job vẫn chờ |
| R5 | paper_path_clear AND paper_warning | verify_sensor_or_paper_tray | Đường giấy đã thông nhưng cảnh báo còn; kiểm tra khay/cảm biến |
| R6 | test_page_printed | mark_basic_print_path_working | Trang thử in được; kiểm tra ứng dụng hoặc tài liệu ban đầu |

Các luật đưa ra bước kiểm tra, không khẳng định nguyên nhân vật lý nếu bằng chứng chưa đủ.

### 4.3. Suy luận tiến (forward chaining)

Forward chaining bắt đầu từ các fact đã biết. Hệ thống tìm luật có toàn bộ điều kiện đúng, thêm kết luận vào tập fact hoặc tập action, rồi lặp lại cho tới khi không còn luật mới được kích hoạt.

Ví dụ:

1. Fact ban đầu: `gateway_reachable`, `printer_ping_failed`, `job_pending`, `paper_warning`.
2. R1 kích hoạt: đề xuất kiểm tra nguồn và liên kết mạng.
3. R3 kích hoạt: đề xuất kiểm tra đường dẫn giấy.
4. Nếu có thêm `printer_web_ui_reachable`, R2 kích hoạt: kiểm tra queue và driver.
5. Khi không còn luật mới, trả về các hành động cùng lý do.

### 4.4. Suy luận lùi (backward chaining)

Backward chaining bắt đầu từ một mục tiêu, rồi tìm luật có thể chứng minh mục tiêu đó.

Ví dụ muốn xác định có nên kiểm tra queue:

- Tìm luật kết luận `inspect_print_queue_and_driver`;
- Kiểm tra điều kiện `printer_web_ui_reachable`;
- Kiểm tra điều kiện `job_pending`;
- Nếu một điều kiện unknown, yêu cầu thu thập dữ kiện đó.

Forward chaining phù hợp khi có nhiều fact và muốn sinh mọi hành động liên quan. Backward chaining phù hợp khi người dùng hỏi một mục tiêu cụ thể.

### 4.5. Xử lý nhiều luật cùng kích hoạt

Một tập fact có thể kích hoạt nhiều luật. Không nên chỉ giữ luật chạy đầu tiên vì có thể bỏ sót hành động hữu ích.

Có thể trả nhiều khuyến nghị theo nhóm, ví dụ kiểm tra kết nối và đường giấy song song. Nếu các hành động xung đột hoặc cần thứ tự, bổ sung priority và prerequisite.

Không dùng priority tùy tiện để biến một khuyến nghị thành kết luận chắc chắn. Priority chỉ điều khiển thứ tự thực hiện, không tự chứng minh xác suất nguyên nhân.

### 4.6. Khi luật mâu thuẫn

Ví dụ một rule cho rằng nên kiểm tra queue, rule khác cho rằng cần chuyển chuyên gia. Có thể phân loại:

- Hai hành động tương thích: giữ cả hai;
- Hai kết luận loại trừ nhau: yêu cầu thêm bằng chứng hoặc áp dụng quy tắc ưu tiên đã được duyệt;
- Một fact mới phủ định fact cũ: ghi nhận thời điểm và nguồn, không âm thầm ghi đè;
- Không đủ điều kiện: trả trạng thái chưa kết luận.

Mỗi luật cần có nguồn tri thức và phiên bản để chuyên gia có thể rà soát.


## 5. Cài đặt bộ suy luận luật bằng Python

Ta dùng cấu trúc dữ liệu đơn giản để minh họa forward chaining. Mỗi luật có mã, tập điều kiện, kết luận và giải thích. Fact chỉ được thêm khi đã được quan sát hoặc suy ra hợp lệ.

```python
def make_rule(rule_id, premises, conclusion, explanation):
    return {
        "id": rule_id,
        "premises": set(premises),
        "conclusion": conclusion,
        "explanation": explanation,
    }


RULES = [
    make_rule(
        "R1",
        {"gateway_reachable", "printer_ping_failed"},
        "inspect_printer_power_and_network_link",
        "Gateway hoạt động nhưng máy in không phản hồi.",
    ),
    make_rule(
        "R2",
        {"printer_web_ui_reachable", "job_pending"},
        "inspect_print_queue_and_driver",
        "Máy in truy cập được nhưng lệnh in vẫn đang chờ.",
    ),
    make_rule(
        "R3",
        {"paper_warning"},
        "inspect_paper_path",
        "Thiết bị báo lỗi giấy.",
    ),
    make_rule(
        "R4",
        {"printer_ping_ok", "job_pending"},
        "check_print_service_and_queue",
        "Máy in phản hồi mạng nhưng lệnh chưa được xử lý.",
    ),
    make_rule(
        "R5",
        {"paper_path_clear", "paper_warning"},
        "verify_sensor_or_paper_tray",
        "Đường giấy đã thông nhưng cảnh báo vẫn còn.",
    ),
    make_rule(
        "R6",
        {"test_page_printed"},
        "check_original_application_or_document",
        "Trang thử in được; kiểm tra ứng dụng hoặc tài liệu ban đầu.",
    ),
]


def forward_chain(initial_facts, rules):
    known = set(initial_facts)
    fired = set()
    trace = []

    changed = True
    while changed:
        changed = False

        for rule in rules:
            if rule["id"] in fired:
                continue

            if rule["premises"].issubset(known):
                known.add(rule["conclusion"])
                fired.add(rule["id"])
                trace.append({
                    "rule_id": rule["id"],
                    "conclusion": rule["conclusion"],
                    "explanation": rule["explanation"],
                })
                changed = True

    return known, trace


observed_facts = {
    "gateway_reachable",
    "printer_ping_failed",
    "job_pending",
    "paper_warning",
}

derived_facts, explanation_trace = forward_chain(
    observed_facts,
    RULES,
)

print("Derived actions:")
for item in explanation_trace:
    print(item["rule_id"], item["conclusion"], item["explanation"])
```

### 5.1. Cách đọc kết quả

Với bộ fact ví dụ, R1 và R3 được kích hoạt. R2 chưa chạy vì chưa có bằng chứng `printer_web_ui_reachable`; R4 chưa chạy vì chưa có `printer_ping_ok`. Hệ thống đề xuất kiểm tra nguồn/liên kết mạng và đường dẫn giấy, đồng thời giữ các giả thuyết khác ở trạng thái chưa xác định.

### 5.2. Vì sao lưu trace?

Trace cho biết luật nào được kích hoạt và dựa trên fact nào. Khi chuyên gia không đồng ý với kết quả, có thể truy ngược về luật và dữ kiện để tìm lỗi.

Trong hệ thống thực, trace nên lưu:

- ID và phiên bản rule;
- Fact đầu vào, nguồn và thời điểm;
- Fact suy ra;
- Người hoặc thành phần xác nhận dữ kiện;
- Lý do luật được kích hoạt;
- Kết quả cuối và phiên bản bộ luật.

Không nên chỉ lưu câu trả lời cuối vì sẽ khó kiểm toán và tái lập.

### 5.3. Giới hạn của bộ luật tối giản

Hàm trên chỉ xử lý điều kiện dương dạng tập hợp. Nó chưa hỗ trợ phủ định, so sánh số, thời gian, độ ưu tiên, xung đột hoặc certainty factor. Không diễn giải việc một luật không kích hoạt là bằng chứng chống lại kết luận; có thể điều kiện đơn giản là chưa được thu thập.

Nếu mở rộng, cần xác định semantics của unknown, phủ định và xung đột trước khi thêm cú pháp. Một bộ luật nhỏ, có kiểm tra thường tốt hơn một engine phức tạp nhưng không rõ quy tắc.

## 6. Biểu diễn bài toán bằng Bayesian network

Bayesian network (BN) là đồ thị có hướng không chu trình (DAG), trong đó mỗi nút là biến ngẫu nhiên và mỗi cạnh biểu diễn quan hệ phụ thuộc được mô hình hóa. Mỗi nút có một phân phối xác suất có điều kiện theo các nút cha.

BN giúp kết hợp nhiều bằng chứng không chắc chắn và tính xác suất hậu nghiệm của các giả thuyết. Cạnh trong DAG không tự chứng minh quan hệ nhân quả; diễn giải nhân quả cần giả định và thiết kế phù hợp.

### 6.1. Chọn các nút

Dùng lại năm nguyên nhân và ba quan sát:

- Nguyên nhân: `NetworkFault (N)`, `DeviceFault (D)`, `QueueStuck (Q)`, `PaperJam (P)`, `PaperEmpty (E)`;
- Quan sát: `PrinterOffline (O)`, `PaperWarning (W)`, `JobPending (J)`.

Tất cả là biến nhị phân. Giá trị 1 nghĩa là có nguyên nhân hoặc quan sát tương ứng.

### 6.2. Xác định cấu trúc DAG

Đồ thị dự án:

- N → O;
- D → O;
- Q → J;
- O → J;
- P → W;
- E → W.

Có thể biểu diễn:

```mermaid
graph TD
    N[NetworkFault N] --> O[PrinterOffline O]
    D[DeviceFault D] --> O
    O --> J[JobPending J]
    Q[QueueStuck Q] --> J
    P[PaperJam P] --> W[PaperWarning W]
    E[PaperEmpty E] --> W
```

Cấu trúc giả định rằng:

- Lỗi mạng và lỗi thiết bị có thể làm máy in offline;
- Queue stuck và trạng thái offline có thể làm job pending;
- Kẹt giấy hoặc hết giấy có thể gây paper warning.

Trong mô hình nhỏ này, năm nguyên nhân được giả định độc lập tiên nghiệm để đơn giản hóa. Đây là giả định mạnh: thực tế lỗi nguồn và lỗi mạng, hoặc kẹt giấy và hết giấy, có thể phụ thuộc nhau. Khi có dữ liệu hoặc tri thức chuyên gia, cần thay bằng cấu trúc phù hợp.

### 6.3. Phân rã phân phối chung

Theo cấu trúc DAG, phân phối chung được phân rã:

\[
\begin{aligned}
P(N,D,Q,P,E,O,W,J)
=&P(N)P(D)P(Q)P(P)P(E)\\
&\cdot P(O\mid N,D)\\
&\cdot P(W\mid P,E)\\
&\cdot P(J\mid Q,O).
\end{aligned}
\]

Phân rã này cho biết mỗi xác suất có điều kiện chỉ phụ thuộc vào các nút cha được khai báo. Không cần lập bảng xác suất chung cho mọi tổ hợp tám biến nếu dùng factorization.

### 6.4. Prior và CPT

Prior là xác suất ban đầu của nguyên nhân trước khi quan sát các triệu chứng. CPT mô tả xác suất của nút con theo từng tổ hợp trạng thái của nút cha.

Các con số dưới đây là **giả định minh họa để học cách tính**, không phải thống kê thực nghiệm về máy in và không được dùng để quyết định sửa chữa thiết bị thật.

Prior:

| Biến | Xác suất bằng 1 |
|---|---:|
| NetworkFault (N) | 0.08 |
| DeviceFault (D) | 0.03 |
| QueueStuck (Q) | 0.10 |
| PaperJam (P) | 0.06 |
| PaperEmpty (E) | 0.07 |

CPT của PrinterOffline:

| N | D | P(O=1 \| N,D) |
|---:|---:|---:|
| 0 | 0 | 0.02 |
| 1 | 0 | 0.90 |
| 0 | 1 | 0.95 |
| 1 | 1 | 0.99 |

CPT của PaperWarning:

| P | E | P(W=1 \| P,E) |
|---:|---:|---:|
| 0 | 0 | 0.01 |
| 1 | 0 | 0.85 |
| 0 | 1 | 0.90 |
| 1 | 1 | 0.98 |

CPT của JobPending:

| Q | O | P(J=1 \| Q,O) |
|---:|---:|---:|
| 0 | 0 | 0.05 |
| 1 | 0 | 0.85 |
| 0 | 1 | 0.70 |
| 1 | 1 | 0.95 |

Các xác suất trong mỗi CPT là xác suất của trạng thái bằng 1; xác suất trạng thái bằng 0 bằng 1 trừ đi giá trị đó.

### 6.5. Vì sao JobPending phụ thuộc PrinterOffline?

Một job có thể chờ vì queue bị treo. Tuy nhiên, ngay cả khi queue không treo, máy in offline cũng có thể làm job không được xử lý. Vì vậy, chỉ quan sát job pending chưa đủ kết luận queue stuck.

Cạnh O → J giúp biểu diễn việc trạng thái offline cũng góp phần giải thích job pending. Đây là ví dụ về việc một quan sát có thể có nhiều nguyên nhân giải thích.

## 7. Suy luận xác suất trong Bayesian network

Suy luận xác suất cập nhật phân phối của các biến chưa biết khi có evidence. Với bằng chứng \(e\), ta quan tâm:

\[
P(H\mid e)=\frac{P(H,e)}{P(e)}.
\]

Trong đó \(H\) là giả thuyết, \(e\) là tập quan sát. Mẫu số \(P(e)\) chuẩn hóa các giả thuyết để tổng xác suất bằng 1.

### 7.1. Ví dụ evidence

Giả sử đã xác nhận:

- Máy in hiển thị offline: \(O=1\);
- Có cảnh báo giấy: \(W=1\);
- Có job pending: \(J=1\).

Cần tính:

- \(P(N=1\mid O=1,W=1,J=1)\);
- \(P(D=1\mid O=1,W=1,J=1)\);
- \(P(Q=1\mid O=1,W=1,J=1)\);
- \(P(P=1\mid O=1,W=1,J=1)\);
- \(P(E=1\mid O=1,W=1,J=1)\).

Các xác suất này biểu diễn mức độ phù hợp của giả thuyết trong mô hình đã giả định, không phải kết luận nguyên nhân chắc chắn.

### 7.2. Liệt kê trạng thái (enumeration)

Vì chỉ có năm biến nguyên nhân nhị phân, có \(2^5=32\) cấu hình nguyên nhân. Có thể liệt kê từng cấu hình, tính xác suất chung với evidence, cộng trọng số cho các cấu hình mà giả thuyết bằng 1 rồi chuẩn hóa.

Đây là cách đơn giản để kiểm chứng bằng tay hoặc code cho mạng nhỏ. Với mạng lớn, enumeration tốn kém; có thể dùng variable elimination, belief propagation hoặc sampling tùy cấu trúc.


## 8. Cài đặt suy luận chính xác bằng Python

Với mạng nhỏ, có thể dùng enumeration để tính posterior mà không cần thư viện ngoài. Đoạn code dưới đây dùng đúng prior và CPT ở mục 6, với evidence \(O=1,W=1,J=1\).

```python
from itertools import product


PRIORS = {
    "N": 0.08,
    "D": 0.03,
    "Q": 0.10,
    "P": 0.06,
    "E": 0.07,
}

P_OFFLINE = {
    (0, 0): 0.02,
    (1, 0): 0.90,
    (0, 1): 0.95,
    (1, 1): 0.99,
}

P_PAPER_WARNING = {
    (0, 0): 0.01,
    (1, 0): 0.85,
    (0, 1): 0.90,
    (1, 1): 0.98,
}

P_JOB_PENDING = {
    (0, 0): 0.05,
    (1, 0): 0.85,
    (0, 1): 0.70,
    (1, 1): 0.95,
}


def bernoulli_probability(probability_of_one, state):
    return (
        probability_of_one
        if state == 1
        else 1.0 - probability_of_one
    )


def joint_with_evidence(n, d, q, p, e):
    probability = 1.0

    probability *= bernoulli_probability(PRIORS["N"], n)
    probability *= bernoulli_probability(PRIORS["D"], d)
    probability *= bernoulli_probability(PRIORS["Q"], q)
    probability *= bernoulli_probability(PRIORS["P"], p)
    probability *= bernoulli_probability(PRIORS["E"], e)

    # Evidence được cố định ở O=1, W=1, J=1.
    probability *= P_OFFLINE[(n, d)]
    probability *= P_PAPER_WARNING[(p, e)]
    probability *= P_JOB_PENDING[(q, 1)]

    return probability


weighted_states = []
for n, d, q, p, e in product((0, 1), repeat=5):
    weight = joint_with_evidence(n, d, q, p, e)
    weighted_states.append((n, d, q, p, e, weight))

evidence_probability = sum(row[-1] for row in weighted_states)

if evidence_probability <= 0:
    raise ValueError("Evidence có xác suất bằng 0 theo mô hình.")

posterior = {
    "NetworkFault": 0.0,
    "DeviceFault": 0.0,
    "QueueStuck": 0.0,
    "PaperJam": 0.0,
    "PaperEmpty": 0.0,
}

for n, d, q, p, e, weight in weighted_states:
    posterior["NetworkFault"] += n * weight
    posterior["DeviceFault"] += d * weight
    posterior["QueueStuck"] += q * weight
    posterior["PaperJam"] += p * weight
    posterior["PaperEmpty"] += e * weight

for cause in posterior:
    posterior[cause] /= evidence_probability

print("P(evidence) =", evidence_probability)
for cause, probability in posterior.items():
    print(f"P({cause}=1 | evidence) = {probability:.3f}")
```

### 8.1. Kết quả tham chiếu

Với prior, CPT và evidence minh họa, kết quả xấp xỉ:

| Giả thuyết | Posterior |
|---|---:|
| NetworkFault | 0.621 |
| DeviceFault | 0.246 |
| QueueStuck | 0.131 |
| PaperJam | 0.431 |
| PaperEmpty | 0.530 |

Các posterior của nguyên nhân không cần cộng thành 1. Nhiều nguyên nhân có thể đồng thời tồn tại; mỗi giá trị là xác suất biên của một biến nhị phân.

### 8.2. Diễn giải có trách nhiệm

Với các giả định đã cho, evidence offline làm tăng xác suất lỗi mạng và lỗi thiết bị. Cảnh báo giấy làm tăng xác suất kẹt giấy và hết giấy. Job pending chỉ làm xác suất queue stuck tăng vừa phải vì trạng thái offline cũng có thể giải thích job pending.

Không kết luận “nguyên nhân chắc chắn là network fault” chỉ vì posterior của N lớn nhất. Posterior phụ thuộc prior, CPT, cấu trúc DAG và độ tin cậy của evidence. Nếu các xác suất ban đầu chỉ là giả định, kết quả chỉ là minh họa cách tính.

### 8.3. Xác suất nguyên nhân không phải xác suất hành động thành công

\(P(NetworkFault\mid evidence)\) không bằng xác suất “khởi động lại router sẽ sửa được máy in”. Muốn dự đoán hiệu quả hành động cần mô hình hóa hành động, trạng thái trước/sau hoặc dữ liệu can thiệp. BN chẩn đoán hiện tại chỉ xếp mức phù hợp của các giả thuyết nguyên nhân.

## 9. Kiểm tra độ nhạy và cập nhật bằng chứng

Một mô hình xác suất nhỏ vẫn có thể tạo ra kết luận rất khác khi prior hoặc CPT thay đổi. Vì vậy, cần kiểm tra xem kết quả có phụ thuộc quá mạnh vào các giả định hay không.

### 9.1. Thay đổi prior

Nếu tần suất lỗi mạng thực tế ở văn phòng cao hơn nhiều so với 8%, posterior NetworkFault có thể tăng. Nếu máy in thường gặp lỗi giấy, prior PaperJam/PaperEmpty cũng cần được cập nhật.

Prior nên lấy từ dữ liệu lịch sử phù hợp hoặc được chuyên gia ước lượng có ghi nguồn. Không lấy tần suất từ một nhóm thiết bị rồi áp dụng cho dòng thiết bị khác mà không kiểm tra.

### 9.2. Thay đổi CPT

CPT phản ánh mức độ một nguyên nhân tạo ra quan sát. Ví dụ, nếu lỗi thiết bị hiếm khi làm máy in hiển thị offline do hệ thống có cơ chế cache trạng thái, xác suất \(P(O=1\mid D=1)\) cần thấp hơn.

Nên ghi phiên bản CPT, người phê duyệt, nguồn dữ liệu và thời điểm cập nhật. Nếu CPT được học từ dữ liệu, cần xử lý missingness và selection bias của các ca đã được sửa.

### 9.3. Thêm evidence mới

Sau khi kiểm tra, người vận hành có thể xác nhận:

- Máy in vẫn bật nguồn;
- Giao diện web truy cập được;
- Đường giấy đã thông;
- Trang thử in thành công.

Mỗi evidence mới cập nhật posterior. Tuy nhiên, cần mô hình hóa đúng quan hệ của biến mới và không thêm cùng một thông tin hai lần dưới các tên khác nhau. Ví dụ, “printer offline” và “ping thất bại” có thể phụ thuộc chặt chẽ, không được coi độc lập nếu chưa mô hình hóa.

### 9.4. Phân tích trường hợp evidence mâu thuẫn

Nếu giao diện báo offline nhưng ping thành công, có thể có độ trễ cập nhật trạng thái hoặc khác biệt giữa giao thức quản lý và ICMP. Không nên tự ép một biến về 0/1 để mô hình cho kết quả đẹp.

Có thể:

- Kiểm tra timestamp và nguồn của từng quan sát;
- Xác nhận lại dữ liệu;
- Thêm biến thể hiện nguồn hoặc độ tin cậy của sensor;
- Chuyển chuyên gia khi mâu thuẫn chưa giải quyết.

### 9.5. Sensitivity analysis

Có thể thay đổi một prior/CPT trong phạm vi hợp lý rồi quan sát posterior. Nếu kết luận thay đổi mạnh, cần báo rằng mô hình nhạy với giả định đó.

Không chọn bộ prior/CPT chỉ vì tạo ra kết luận mong muốn. Mục tiêu là hiểu vùng bất định của tri thức, không điều chỉnh số để ép mô hình đồng ý với người dùng.

## 10. Kiểm thử và xác nhận hệ thống suy luận

Kiểm thử cần bao gồm cả kết quả đúng kỳ vọng lẫn hành vi khi dữ liệu thiếu hoặc mâu thuẫn.

### 10.1. Ca kiểm thử cho hệ luật

| Test ID | Fact đầu vào | Kết quả mong đợi |
|---|---|---|
| R-T01 | gateway_reachable, printer_ping_failed | Kích hoạt R1 |
| R-T02 | paper_warning | Kích hoạt R3 |
| R-T03 | printer_web_ui_reachable, job_pending | Kích hoạt R2 |
| R-T04 | printer_ping_ok, job_pending | Kích hoạt R4 |
| R-T05 | paper_path_clear, paper_warning | Kích hoạt R3 và R5 |
| R-T06 | Không có fact | Không sinh action |
| R-T07 | test_page_printed | Kích hoạt R6 |

Cần kiểm tra thêm fact lặp, luật trùng kết luận, luật có điều kiện không bao giờ đạt và chu trình suy luận nếu hệ thống được mở rộng. Hàm mẫu có tập `fired` để tránh kích hoạt lại cùng luật vô hạn.

### 10.2. Ca kiểm thử cho Bayesian network

Có thể kiểm tra các bất biến:

- Mọi prior nằm trong [0,1];
- Mỗi hàng CPT có đủ tổ hợp trạng thái của cha;
- Tổng xác suất của các trạng thái con bằng 1;
- Posterior nằm trong [0,1];
- Tổng trọng số sau chuẩn hóa bằng 1;
- Nếu evidence có xác suất 0, hệ thống báo lỗi thay vì chia cho 0;
- Khi bỏ evidence, posterior trở về prior hoặc phân phối đã marginalize theo cấu trúc.

Với mạng nhỏ, so sánh kết quả enumeration với phép tính bằng tay cho một truy vấn đơn giản là cách kiểm chứng tốt.

### 10.3. Kiểm tra monotonicity có điều kiện

Nếu chỉ tăng một likelihood trong CPT, posterior của nguyên nhân liên quan thường có thể tăng, nhưng không phải mọi thay đổi đều đơn điệu khi có nhiều biến phụ thuộc và evidence khác. Không đặt kỳ vọng đơn giản nếu cấu trúc có explaining away hoặc tương tác.

### 10.4. Kiểm thử unknown

Tạo ca mà một hoặc nhiều quan sát chưa có. Hệ luật không được xem fact thiếu là false; BN phải bỏ qua biến chưa quan sát và marginalize theo nó.

### 10.5. Kiểm thử ngoài phạm vi

Nếu người dùng hỏi về lỗi driver của hệ điều hành chưa được mô hình hóa, hệ thống phải nói rõ ngoài phạm vi hoặc đề xuất thu thập thêm tri thức. Không ép mọi tình huống vào một trong năm nguyên nhân hiện có.

### 10.6. Kiểm tra với chuyên gia

Đưa các ca thử cho người có kinh nghiệm hỗ trợ máy in đánh giá:

- Luật có phản ánh quy trình thực tế không?
- CPT có nguồn đáng tin hay chỉ là giả định?
- Các kết luận có dễ hiểu và có thể kiểm chứng không?
- Bước kiểm tra có an toàn và không gây mất dữ liệu không?
- Hệ thống có biết từ chối khi không đủ thông tin không?

Một bộ test tự tạo không chứng minh hệ thống đúng trong môi trường thực. Cần kiểm tra trên ca thực đã được ẩn thông tin nhạy cảm và có nhãn/đánh giá chuyên gia phù hợp.


## 11. Chọn hệ luật hay Bayesian network?

Hai phương pháp không loại trừ nhau, nhưng cần chọn công cụ theo bản chất bài toán và dữ liệu sẵn có.

### 11.1. Khi hệ luật phù hợp

Chọn hệ luật khi:

- Quy trình chuyên gia đã được mô tả bằng điều kiện rõ;
- Đầu vào chủ yếu là fact có/không hoặc trạng thái xác nhận;
- Người dùng cần biết chính xác quy tắc nào kích hoạt hành động;
- Số luật nhỏ và có thể rà soát thủ công;
- Cần kiểm soát chặt các hành động được phép.

Hệ luật không tự học từ dữ liệu. Khi tri thức thay đổi, người quản lý cần cập nhật, kiểm thử và versioning bộ luật.

### 11.2. Khi Bayesian network phù hợp

Chọn BN khi:

- Nhiều nguyên nhân có thể cùng tồn tại;
- Quan sát có nhiễu hoặc không đầy đủ;
- Cần cập nhật mức tin cậy khi có evidence mới;
- Có thể xây dựng prior/CPT từ dữ liệu hoặc chuyên gia;
- Cần trả lời truy vấn xác suất và phân tích bất định.

BN không tự bảo đảm xác suất chính xác. Nếu prior/CPT chỉ là phỏng đoán, posterior chỉ phản ánh các giả định đó. Cần kiểm định và hiệu chỉnh khi có dữ liệu thực.

### 11.3. So sánh trực tiếp

| Tiêu chí | Hệ luật | Bayesian network |
|---|---|---|
| Tri thức | Điều kiện–kết luận | DAG và phân phối xác suất |
| Đầu vào | Fact đã xác nhận | Evidence có thể thiếu hoặc không chắc chắn |
| Đầu ra | Kết luận/hành động theo luật | Posterior của giả thuyết |
| Giải thích | Trace luật được kích hoạt | Đồ thị, prior, CPT và posterior |
| Mâu thuẫn | Cần chính sách xử lý xung đột | Cập nhật bằng chứng theo mô hình xác suất |
| Học từ dữ liệu | Không tự động | Có thể học cấu trúc/tham số nếu có dữ liệu và phương pháp phù hợp |
| Kiểm thử | Coverage luật, xung đột, fact thiếu | CPT hợp lệ, posterior, sensitivity |
| Phù hợp | Quy trình rõ, hành động xác định | Quan hệ bất định và evidence nhiều nguồn |

### 11.4. Có thể kết hợp hai cách không?

Có thể dùng luật để kiểm tra điều kiện an toàn và tính hợp lệ của dữ liệu, sau đó dùng BN để xếp hạng giả thuyết. Ví dụ, nếu thiết bị chưa được cấp điện hoặc dữ liệu trạng thái không đáng tin, hệ luật có thể yêu cầu xác minh trước khi BN cập nhật.

Nếu kết hợp, cần phân định rõ:
- Luật nào là ràng buộc cứng;
- BN nào cung cấp posterior;
- Hành động nào cần người phê duyệt;
- Điều gì xảy ra khi hai thành phần không thống nhất.

Không biến posterior thành luật cứng mà không xác định threshold và căn cứ.

## 12. Tổ chức dự án và quản lý tri thức

Ngay cả dự án nhỏ cũng cần tổ chức để người khác có thể hiểu và cập nhật.

### 12.1. Cấu trúc thư mục gợi ý

```text
printer-inference/
  README.md
  data/
    cases_train.csv
    cases_test.csv
  rules/
    printer_rules_v1.json
  model/
    priors.json
    cpt.json
    network_structure.json
  src/
    rule_engine.py
    bayes_inference.py
    cli.py
  tests/
    test_rules.py
    test_bayes.py
  reports/
    evaluation.md
```

Đây là cấu trúc minh họa. Có thể dùng một file Python cho prototype nhỏ, nhưng nên tách tri thức, logic suy luận, dữ liệu kiểm thử và báo cáo khi dự án phát triển.

### 12.2. Versioning tri thức

Mỗi phiên bản cần lưu:

- Phiên bản bộ luật hoặc DAG;
- Nguồn của từng rule, prior và CPT;
- Người đề xuất/người duyệt;
- Ngày hiệu lực;
- Lý do thay đổi;
- Ca kiểm thử chạy lại;
- Tác động lên kết quả trước/sau.

Không sửa trực tiếp tri thức đang vận hành mà không lưu lịch sử và khả năng rollback.

### 12.3. Phân biệt dữ liệu và tri thức

Dữ liệu là các case quan sát được. Tri thức là luật hoặc cấu trúc/xác suất được dùng để suy luận. Một ca sửa máy in thành công không tự động chứng minh nguyên nhân được ghi nhận là đúng; có thể người vận hành thay nhiều thành phần cùng lúc.

Cần có nhãn nguyên nhân được xác minh, hoặc ghi mức độ chắc chắn và nguồn xác nhận. Tránh học CPT từ các log chỉ ghi “đã xử lý xong” mà không biết lỗi thực sự là gì.

### 12.4. Giao diện đầu ra

Một báo cáo suy luận có thể gồm:

1. Các fact đã xác nhận;
2. Các trường còn unknown;
3. Các rule được kích hoạt hoặc evidence đã dùng;
4. Giả thuyết và posterior (nếu dùng BN);
5. Bước kiểm tra tiếp theo;
6. Cảnh báo về giả định và phạm vi;
7. Thời điểm và phiên bản tri thức.

Đầu ra phải phân biệt quan sát, suy luận và khuyến nghị. Không trình bày một giả thuyết như thể đó là dữ kiện đã xác nhận.

## 13. Kế hoạch thực hiện dự án

Có thể hoàn thành prototype theo các giai đoạn:

1. **Định nghĩa use case:** mô tả người dùng, đầu vào, đầu ra và giới hạn hành động.
2. **Lập danh sách biến:** tách nguyên nhân, quan sát, kiểm tra bổ sung và trạng thái unknown.
3. **Thu thập tri thức:** phỏng vấn chuyên gia hoặc xem tài liệu quy trình; ghi nguồn và ngày.
4. **Chọn phương pháp:** hệ luật nếu quan hệ rõ; BN nếu cần suy luận xác suất.
5. **Thiết kế mô hình:** viết rule table hoặc DAG/CPT.
6. **Cài đặt prototype:** tạo engine suy luận và trace.
7. **Kiểm thử logic:** chạy ca đơn, ca nhiều nguyên nhân, thiếu dữ liệu và mâu thuẫn.
8. **Đánh giá chuyên gia:** rà soát tính hợp lý và an toàn của khuyến nghị.
9. **Kiểm tra độ nhạy:** thay prior/CPT hoặc rule version để xem kết quả thay đổi.
10. **Tài liệu hóa:** ghi giả định, phạm vi, giới hạn, version và hướng dẫn vận hành.
11. **Thử nghiệm có giám sát:** chỉ dùng hỗ trợ, chưa tự động thực hiện hành động ảnh hưởng thiết bị.
12. **Cập nhật có kiểm soát:** bổ sung case mới, xác minh nhãn và chạy lại test.

### 13.1. Tiêu chí hoàn thành prototype

Prototype được xem là hoàn thành khi:

- Có định nghĩa bài toán và phạm vi;
- Có rule base hoặc DAG/CPT có nguồn và giả định;
- Có code suy luận chạy được trong môi trường đã mô tả;
- Có trace hoặc giải thích kết quả;
- Có test cho trường hợp bình thường, thiếu dữ liệu và mâu thuẫn;
- Có kiểm tra số học cho BN hoặc kiểm tra kích hoạt cho hệ luật;
- Có tài liệu nêu rõ điều gì chưa được mô hình hóa;
- Có người chuyên môn xem xét các khuyến nghị trước khi thử nghiệm thực tế.

Không lấy việc code chạy không lỗi làm bằng chứng rằng tri thức đúng.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhầm observation với cause | Kết luận nguyên nhân từ một triệu chứng | Tách biến nguyên nhân và biến quan sát |
| Xem unknown như false | Loại bỏ giả thuyết sai | Giữ trạng thái chưa biết riêng |
| Luật khẳng định quá mức | Khuyến nghị sai khi bằng chứng chưa đủ | Viết luật thành bước kiểm tra, nêu giới hạn |
| Không lưu rule trace | Khó giải thích và kiểm toán | Ghi rule ID, fact và phiên bản |
| Chỉ chạy luật đầu tiên | Bỏ sót khuyến nghị khác | Cho phép nhiều luật kích hoạt và xử lý ưu tiên |
| Không xử lý xung đột | Đầu ra mâu thuẫn | Định nghĩa semantics và escalation |
| DAG có chu trình | Không còn là Bayesian network chuẩn | Kiểm tra đồ thị là DAG |
| CPT thiếu tổ hợp cha | Mạng không xác định đầy đủ | Liệt kê mọi tổ hợp và kiểm tra tổng xác suất |
| Prior/CPT bịa nhưng trình bày như dữ liệu | Posterior tạo cảm giác chính xác giả | Ghi rõ giả định và nguồn |
| Giả định các nguyên nhân độc lập không kiểm tra | Posterior sai lệch | Kiểm tra phụ thuộc và sensitivity |
| Coi cạnh BN là quan hệ nhân quả đã chứng minh | Suy diễn nhân quả không hợp lệ | Phân biệt cấu trúc phụ thuộc và nhân quả |
| Đếm evidence phụ thuộc như độc lập | Tính lặp bằng chứng, quá tự tin | Mô hình hóa phụ thuộc trong DAG |
| Chỉ kiểm tra một ca ví dụ | Không phát hiện lỗi biên | Xây dựng test matrix đa dạng |
| Không cập nhật tri thức có version | Không tái lập kết quả | Versioning và regression tests |
| Cho hệ thống tự thực hiện hành động rủi ro | Tác động ngoài dự kiến | Giữ human approval và fallback |


## 15. Bài tập tự luyện

### Bài 1 – Phân biệt fact, nguyên nhân và hành động

Một nhân viên báo máy in offline, gateway ping được, ping máy in thất bại và đèn giấy sáng.

1. Phân loại các thông tin thành observation, test result, cause hypothesis và action.
2. Vì sao không thể kết luận ngay NetworkFault?
3. Hai hành động kiểm tra nào có thể được đề xuất bởi bộ luật ở mục 4?
4. Nếu chưa kiểm tra đường giấy, trạng thái PaperJam nên là true, false hay unknown?

### Bài 2 – Truy vết forward chaining

Cho tập fact:

- gateway_reachable;
- printer_ping_failed;
- job_pending;
- paper_warning.

1. Những rule nào trong bộ luật được kích hoạt?
2. Những action nào được sinh ra?
3. Vì sao R2 chưa kích hoạt?
4. Nếu bổ sung printer_web_ui_reachable, kết quả thay đổi thế nào?

### Bài 3 – Đọc cấu trúc Bayesian network

Cho các cạnh N → O, D → O, Q → J, O → J, P → W, E → W.

1. Nêu các nút cha của J.
2. Vì sao O là cha của J?
3. Viết phân rã phân phối chung.
4. Nếu chưa quan sát W, cần gán W=0 không? Giải thích.
5. Cạnh N → O có tự chứng minh N gây ra O không?

### Bài 4 – Tính posterior cho QueueStuck

Giả sử chỉ xét Q và evidence O=1, J=1. Prior \(P(Q=1)=0.10\). CPT có:

\[
P(J=1\mid Q=1,O=1)=0.95,
\]
\[
P(J=1\mid Q=0,O=1)=0.70.
\]

1. Tính \(P(Q=1,J=1\mid O=1)\) khi đã biết O=1.
2. Tính \(P(J=1\mid O=1)\).
3. Tính \(P(Q=1\mid O=1,J=1)\).
4. Vì sao posterior không bằng 0.95?

### Bài 5 – Kiểm tra CPT

Một nút nhị phân X có hai nút cha A và B. Người xây dựng chỉ cung cấp ba hàng CPT: (A=0,B=0), (A=1,B=0), (A=0,B=1).

1. CPT còn thiếu tổ hợp nào?
2. Vì sao thiếu hàng đó làm mô hình chưa đầy đủ?
3. Nếu xác suất X=1 ở một hàng là 1.2, cần xử lý thế nào?
4. Nêu hai kiểm tra tự động nên có trong code.

### Bài 6 – Chọn phương pháp

Một nhóm hỗ trợ có quy trình rõ: nếu gateway hoạt động nhưng máy in không ping được thì kiểm tra nguồn và dây mạng; nếu máy in truy cập được nhưng job pending thì kiểm tra queue. Nhóm cũng có dữ liệu lịch sử không đầy đủ và muốn ước lượng nhiều nguyên nhân cùng lúc.

1. Phần nào phù hợp với hệ luật?
2. Phần nào có thể phù hợp với BN?
3. Vì sao không nên ép mọi kiến thức vào một phương pháp?
4. Cần làm gì trước khi đưa posterior vào quy trình vận hành?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Máy in offline là observation; gateway ping được và ping máy in thất bại là test result; NetworkFault, DeviceFault là cause hypotheses; kiểm tra nguồn/liên kết mạng và kiểm tra đường giấy là actions. Ping thất bại cũng có thể do máy in mất nguồn hoặc sai IP. Bộ luật có thể kích hoạt R1 và R3. Nếu chưa kiểm tra đường giấy, PaperJam là unknown.

**Bài 2.** R1 và R3 kích hoạt. Actions là inspect_printer_power_and_network_link và inspect_paper_path. R2 cần cả printer_web_ui_reachable và job_pending, nhưng fact đầu tiên chưa có. Khi bổ sung printer_web_ui_reachable, R2 cũng kích hoạt và thêm inspect_print_queue_and_driver.

**Bài 3.** Cha của J là Q và O. O là cha vì trạng thái offline cũng có thể khiến job pending dù queue không bị treo. Phân rã chung là \(P(N)P(D)P(Q)P(P)P(E)P(O\mid N,D)P(W\mid P,E)P(J\mid Q,O)\). Nếu W chưa quan sát, để W unknown và marginalize; không gán 0. Cạnh DAG biểu diễn phụ thuộc được mô hình hóa, không tự chứng minh quan hệ nhân quả.

**Bài 4.** Tạm điều kiện trên O=1: \(P(Q=1,J=1\mid O=1)=0.10\times0.95=0.095\). \(P(J=1\mid O=1)=0.10\times0.95+0.90\times0.70=0.725\). Posterior là \(0.095/0.725\approx0.131\). Giá trị 0.95 là likelihood của J khi Q=1 và O=1, không phải posterior của Q sau khi quan sát J; phải xét cả trường hợp Q=0.

**Bài 5.** Thiếu tổ hợp (A=1,B=1). Mỗi tổ hợp trạng thái cha cần có phân phối con để xác định đầy đủ joint distribution. Xác suất 1.2 không hợp lệ vì xác suất phải nằm trong [0,1]; cần sửa nguồn dữ liệu/CPT, không tự cắt về 1. Có thể kiểm tra đủ số hàng/tổ hợp và kiểm tra từng xác suất nằm trong [0,1], đồng thời tổng xác suất trạng thái con bằng 1.

**Bài 6.** Các bước quy trình rõ và có điều kiện quan sát xác nhận phù hợp với hệ luật. BN có thể phù hợp để kết hợp evidence không đầy đủ và ước lượng posterior nhiều nguyên nhân, nếu có prior/CPT đáng tin hoặc chuyên gia hiệu chỉnh. Có thể kết hợp luật kiểm tra điều kiện và BN xếp hạng giả thuyết. Trước vận hành cần xác minh nguồn prior/CPT, kiểm tra trên ca độc lập, phân tích độ nhạy, review bởi chuyên gia và quy định rõ người phê duyệt hành động.

</details>

## 16. Mẫu báo cáo dự án suy luận

| Thành phần | Nội dung cần ghi |
|---|---|
| Use case | Người dùng, tình huống và mục tiêu suy luận |
| Phạm vi | Thiết bị/điều kiện được hỗ trợ và ngoài phạm vi |
| Variables | Nguyên nhân, observation, test result và unknown |
| Knowledge source | Chuyên gia, quy trình hoặc dữ liệu nguồn |
| Method | Rule engine, Bayesian network hoặc cách kết hợp |
| Rule base | Rule ID, premises, conclusion, explanation, version |
| DAG | Danh sách nút, cạnh và giả định độc lập |
| Prior/CPT | Giá trị, nguồn, người duyệt và thời điểm |
| Inference | Forward/backward chaining hoặc posterior query |
| Explanation | Trace luật hoặc evidence và posterior |
| Test cases | Ca bình thường, thiếu dữ liệu, mâu thuẫn và ngoài phạm vi |
| Validation | Chuyên gia rà soát, kết quả và lỗi còn lại |
| Sensitivity | Ảnh hưởng khi đổi prior, CPT hoặc rule |
| Safety | Hành động bị cấm, human approval và fallback |
| Reproducibility | Code version, data version, knowledge version |
| Limitations | Giả định, support nhỏ và phần chưa mô hình hóa |
| Next steps | Dữ liệu/tri thức cần bổ sung và kế hoạch cập nhật |

## 17. Nguyên tắc kết luận

Một dự án suy luận nhỏ có giá trị khi người dùng hiểu được:

- Hệ thống đang dựa vào fact nào;
- Fact nào đã xác nhận và fact nào còn unknown;
- Luật nào được kích hoạt hoặc posterior được tính từ giả định nào;
- Những giả thuyết nào vẫn còn khả dĩ;
- Bước kiểm tra tiếp theo là gì;
- Khi nào cần dừng tự động và chuyển chuyên gia.

**Nguyên tắc cốt lõi:** Hệ luật phù hợp để biến tri thức quy trình rõ ràng thành các điều kiện và hành động có thể truy vết. Bayesian network phù hợp để kết hợp nguyên nhân và bằng chứng bất định, cập nhật posterior khi có quan sát mới. Cả hai đều phụ thuộc chất lượng tri thức đầu vào: luật sai có thể tạo khuyến nghị sai, prior/CPT không có căn cứ có thể tạo xác suất chính xác giả. Hãy tách nguyên nhân khỏi quan sát, giữ unknown riêng, kiểm thử ca bình thường và ca biên, ghi nguồn/version của tri thức và để con người xác minh trước hành động có tác động thực tế.
