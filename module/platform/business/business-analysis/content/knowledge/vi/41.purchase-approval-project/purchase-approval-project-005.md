# Lập sơ đồ và bảng quyết định DMN để chọn cấp duyệt phiếu mua hàng

## Mục tiêu bài học

Trong dự án phê duyệt mua hàng, BA không chỉ ghi câu “hệ thống tự chọn người duyệt”. BA cần làm rõ dữ liệu nào quyết định kết quả, quy tắc nào được áp dụng và làm sao chứng minh không bỏ sót hoặc chồng lấn trường hợp.

Sau bài này, bạn có thể:

- Tách quyết định nghiệp vụ khỏi trình tự xử lý của quy trình.
- Vẽ sơ đồ phụ thuộc quyết định để chỉ ra đầu vào và nguồn chính sách.
- Lập bảng DMN với chính sách khớp **Unique**, phân biệt trả bổ sung với chọn cấp duyệt.
- Kiểm tra tính loại trừ, độ bao phủ và truy vết quy tắc đến ca nghiệm thu.

**Sản phẩm cần nộp:** một sơ đồ phụ thuộc, một hợp đồng đầu vào/đầu ra, một bảng quyết định và bảng bằng chứng kiểm tra. Đây là bài lập mô hình quyết định, không phải bài xây toàn bộ quy trình, công cụ phê duyệt hay kế hoạch triển khai.

## 1. Đề bài và dữ kiện thực hành

### Bối cảnh

*Tình huống giả lập.* Nhân viên gửi phiếu mua hàng, bộ phận mua hàng chọn cấp duyệt thủ công, sau đó người duyệt mới kiểm tra chứng từ. Nếu thiếu, phiếu bị trả về và phải đi lại từ đầu. Quy trình mục tiêu kiểm tra chứng từ trước khi chọn cấp duyệt.

Mục tiêu của dự án là giảm ít nhất 30% thời gian chờ trung bình và không chuyển sai cấp trong mẫu nghiệm thu. Bài này tập trung vào phần quyết định có thể dẫn đến chuyển sai cấp; việc giảm thời gian chờ phải được đo riêng, không thể suy ra chỉ từ một bảng DMN đúng.

### Chính sách bắt buộc

1. Kiểm tra số tiền trước khi gọi bảng quyết định. Số tiền phải là **số nguyên dương**, tính bằng đồng. Thiếu số tiền, số không nguyên, số bằng 0 hoặc số âm đều phải dừng để sửa tiền, kể cả khi phiếu đồng thời thiếu chứng từ.
2. Với tiền hợp lệ, kiểm tra tình trạng chứng từ trước khi chọn cấp. Thiếu chứng từ thì trả bổ sung, chưa chuyển cho người duyệt.
3. Với tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ đúng 20.000.000 đồng trở lên: giám đốc duyệt.
4. Người đề nghị không được tự duyệt. Nếu trùng vai trò, bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục giao quyền thao tác.

“Chọn cấp duyệt” không có nghĩa là “đã phê duyệt” hoặc “đã được phép thao tác”. Kết quả định tuyến còn phải đi qua kiểm soát xung đột người đề nghị và người duyệt.

### Các ca dùng trong bài

| Ca | Số tiền (đồng) | Đủ chứng từ | Thông tin bổ sung |
|---|---:|---|---|
| P05 | 19.999.999 | Có | Không có xung đột vai trò được nêu |
| P06 | 20.000.000 | Có | Không có xung đột vai trò được nêu |
| P07 | 20.000.001 | Có | Không có xung đột vai trò được nêu |
| P08 | 12.000.000 | Không ở lần đầu | Chứng từ được bổ sung trước quyết định cuối |
| P09 | 20.000.000 | Không | Ca biên riêng |
| P10 | 0 | Có | Ca kiểm tra đầu vào riêng |
| P11 | 12.000.000 | Có | Người đề nghị cũng là trưởng bộ phận |
| P12, lần đầu | 0 | Không | Đồng thời sai tiền và thiếu chứng từ |
| P12, gửi lại lần 2 | 20.000.000 | Không | Chỉ sửa tiền |
| P12, gửi lại lần 3 | 20.000.000 | Có | Đã bổ sung đủ chứng từ |

P09–P12 là ca kiểm thử riêng, không cộng vào mẫu đo thời gian. Ba lần gửi P12 là ba trạng thái kiểm thử của cùng phiếu, không phải ba phiếu độc lập. Trong mẫu theo dõi, “cấp nhận đầu tiên” là nơi nhận sau khi đã đủ chứng từ, không phải đích trả bổ sung.

### Nhiệm vụ trước khi xem phần tự đối chiếu

1. Đặt tên quyết định theo câu hỏi nghiệp vụ mà nó trả lời. Chỉ ra bước nào nằm ngoài quyết định.
2. Vẽ sơ đồ phụ thuộc gồm đầu vào, quyết định và nguồn chính sách. Không dùng mũi tên phụ thuộc để diễn đạt vòng bổ sung chứng từ.
3. Lập bảng quyết định có các dòng loại trừ nhau và bao phủ toàn bộ đầu vào đã qua kiểm tra. Giải thích lựa chọn chính sách khớp.
4. Với mỗi ca trên, ghi rõ: có được gọi bảng không, bảng trả gì, quy trình làm gì tiếp theo và bằng chứng nào cần giữ.
5. Nối quy tắc tại đúng 20 triệu đến yêu cầu và ca nghiệm thu. Chỉ ra một lỗi mà kiểm thử biên phải phát hiện.

---

## 2. Phân định quy trình, quyết định và quyền thao tác

DMN, viết tắt của *Decision Model and Notation*, dùng để biểu diễn quyết định nghiệp vụ và các phụ thuộc của quyết định. Trong bài này, DMN làm rõ cách chọn kết quả xử lý từ dữ liệu của một phiếu. BPMN phù hợp để diễn đạt ai làm gì, luồng đi tiếp hoặc quay lại và điểm kết thúc.

| Câu hỏi | Nơi thể hiện chính | Ví dụ trong dự án |
|---|---|---|
| Khi nào gọi quyết định? | Quy trình và hợp đồng đầu vào | Chỉ gọi sau khi tiền hợp lệ và đã kiểm tra tình trạng chứng từ |
| Dữ liệu nào ảnh hưởng kết quả? | Sơ đồ phụ thuộc quyết định | Số tiền, tình trạng đủ chứng từ |
| Với đầu vào đó phải trả kết quả nào? | Bảng quyết định | Đủ chứng từ, đúng 20 triệu → giám đốc |
| Sau kết quả phải làm gì? | Quy trình | Trả người đề nghị bổ sung hoặc chuẩn bị giao cấp duyệt |
| Ai được quyền duyệt phiếu cụ thể? | Kiểm soát giao việc và quyền | Không giao quyền tự duyệt; chờ xử lý ủy quyền nếu xung đột |

Không nhét mọi việc vào một bảng. Tính hợp lệ của số tiền là điều kiện gọi bảng, còn kiểm soát tự duyệt nằm trước khi giao quyền. Phạm vi của bảng trong bài là:

> **D01: Xác định hướng xử lý và cấp duyệt của phiếu đã có số tiền hợp lệ.**

Tên này bao gồm kết quả “trả bổ sung”. Nếu đặt tên chỉ là “chọn người duyệt”, người đọc dễ tưởng mọi kết quả đều phải là một người hoặc một cấp.

### Điểm gọi và điểm sử dụng kết quả

```text
Nhận phiếu
  → Kiểm tra số tiền
      → Không hợp lệ: dừng, yêu cầu sửa tiền; không gọi D01
      → Hợp lệ: kiểm tra và ghi nhận tình trạng chứng từ
          → Gọi D01
              → Trả bổ sung: gửi về người đề nghị, chưa giao cấp duyệt
              → Có cấp duyệt: kiểm tra xung đột tự duyệt
                  → Có xung đột: chờ mua hàng xử lý ủy quyền
                  → Không xung đột: giao đúng cấp và đúng quyền
```

Sau bổ sung hoặc sửa thông tin, phiếu phải được kiểm tra lại theo dữ liệu hiện hành. Không dùng lại kết quả cũ nếu đầu vào quyết định đã đổi. Việc gửi lại không được tạo quyền duyệt trước khi các điều kiện cần thiết được đáp ứng.

## 3. Thiết kế hợp đồng đầu vào và đầu ra

Một bảng đúng vẫn có thể bị dùng sai nếu người gọi truyền đơn vị hoặc giá trị không đúng. Vì vậy cần mô tả dữ liệu trước khi viết các dòng quy tắc.

### Đầu vào của D01

| Tên kỹ thuật minh họa | Ý nghĩa nghiệp vụ | Miền giá trị trong bài | Ai cung cấp hoặc xác nhận? |
|---|---|---|---|
| `soTien` | Tổng số tiền trên phiếu, tính bằng đồng | Số nguyên dương đã xác thực | Người đề nghị nhập; cơ chế kiểm tra đầu vào xác thực |
| `duChungTu` | Phiếu đã được kiểm tra là đủ bộ chứng từ bắt buộc | `true` = đủ; `false` = thiếu | Bước kiểm tra chứng từ theo danh mục được nghiệp vụ xác nhận |

Dùng số `20000000` trong biểu thức, không dùng chuỗi `"20 triệu"` hoặc một giá trị chưa rõ đơn vị. Kiểu số nói chung không tự bảo đảm giá trị là số nguyên dương: điều kiện đó vẫn phải được kiểm tra trước khi gọi D01. Không tự làm tròn 19.999.999,5 đồng thành một giá trị hợp lệ.

`false` nghĩa là đã kiểm tra và thấy thiếu, không phải “chưa kiểm tra”. Nếu chưa có kết quả kiểm tra chứng từ hoặc dữ liệu truyền sai kiểu, hợp đồng đầu vào chưa được đáp ứng; không tự coi là đủ chứng từ rồi chọn cấp. Đây là kiểm soát chất lượng dữ liệu gọi quyết định, không phải một cấp duyệt mới.

### Đầu ra của D01

Bài này dùng một đầu ra phân loại để tránh tạo tổ hợp mâu thuẫn giữa hai cột “hành động” và “cấp duyệt”.

| Tên | Giá trị được phép | Ý nghĩa để quy trình sử dụng |
|---|---|---|
| `ketQuaXuLy` | `TRA_BO_SUNG` | Chưa có cấp duyệt; yêu cầu bổ sung chứng từ |
| `ketQuaXuLy` | `TRUONG_BO_PHAN` | Cấp phù hợp là trưởng bộ phận; còn phải qua kiểm soát giao quyền |
| `ketQuaXuLy` | `GIAM_DOC` | Cấp phù hợp là giám đốc; còn phải qua kiểm soát giao quyền |

Không trả một người dùng cụ thể từ bảng này vì đề bài chỉ quy định cấp. Việc tìm người thay thế hợp lệ khi có xung đột cần quy tắc ủy quyền được xác nhận, không được tự suy ra rằng cứ trùng người thì đẩy lên giám đốc.

Ngoài giá trị nghiệp vụ, nên giữ mã phiếu, mã lần đánh giá, phiên bản quyết định và mã quy tắc khớp để phục vụ kiểm tra. Các trường đó là ngữ cảnh và bằng chứng; không phải tất cả đều là biến quyết định cấp trong D01.

## 4. Vẽ sơ đồ phụ thuộc quyết định

Sơ đồ phụ thuộc quyết định thường được gọi là **DRD**, viết tắt của *Decision Requirements Diagram*. Trước hết hãy hỏi: “Để trả lời D01, cần biết gì và dựa vào nguồn thẩm quyền nào?”

```mermaid
flowchart BT
    AMOUNT([Input Data: soTien hợp lệ, đơn vị đồng]) --> D01[Decision D01: Xác định hướng xử lý và cấp duyệt]
    DOCS([Input Data: duChungTu đã kiểm tra]) --> D01
    POLICY[/Knowledge Source: Chính sách chứng từ và phân cấp duyệt/] -.-> D01
```

Đây là cách trình bày DRD bằng Mermaid để đọc phụ thuộc, không phải tệp DMN XML có thể đưa thẳng vào bộ máy thực thi.

- Hai nút **Input Data** là dữ liệu đầu vào. Mũi tên liền biểu diễn yêu cầu thông tin: D01 cần các dữ liệu này.
- Nút **Decision** là quyết định phải trả lời. Bảng ở phần tự đối chiếu là logic của chính nút D01 này, không phải một quyết định rời rạc khác.
- Nút **Knowledge Source** là nguồn thẩm quyền cho quy tắc. Mũi tên nét đứt biểu diễn căn cứ thẩm quyền, không phải luồng thực thi hay dữ liệu số tiền.

Nguồn chính sách cần có tên hoặc mã tài liệu, phiên bản, thời điểm áp dụng và người xác nhận trong hồ sơ BA. Đề bài không cung cấp một văn bản thật, nên trong bài tập ghi rõ “chính sách giả lập theo đề bài”, không bịa số quyết định hoặc chữ ký của doanh nghiệp.

Sơ đồ không có mũi tên “thiếu chứng từ → gửi lại” vì đó là luồng quy trình. Nó cũng không dùng vị trí trái/phải hay trên/dưới của các nút để ngụ ý thứ tự xử lý. Thứ tự kiểm tra tiền, kiểm tra chứng từ và giao quyền phải được ghi tại quy trình và hợp đồng gọi quyết định.

Một quyết định đơn giản như D01 có thể dùng bảng trực tiếp. Chưa cần tách thêm nhiều quyết định con hoặc một mô hình tri thức dùng lại nếu chưa có nhu cầu độc lập rõ ràng; tách quá mức làm người kiểm tra khó đối chiếu với ba quy tắc thực tế.

---

## 5. Tự đối chiếu: bảng DMN đề xuất

Chỉ xem phần này sau khi đã lập bảng của bạn.

### 5.1. Cấu trúc bảng

**Quyết định:** D01.  
**Chính sách khớp:** **Unique**, ký hiệu **U**.  
**Điều kiện gọi:** `soTien` đã là số nguyên dương; tình trạng chứng từ đã được kiểm tra và biểu diễn thành giá trị Boolean hợp lệ.

| Mã quy tắc | Input: `duChungTu` | Input: `soTien` | Output: `ketQuaXuLy` |
|---|---|---|---|
| BR-01 | `false` | `-` | `"TRA_BO_SUNG"` |
| BR-02 | `true` | `< 20000000` | `"TRUONG_BO_PHAN"` |
| BR-03 | `true` | `>= 20000000` | `"GIAM_DOC"` |

Trong cách đọc nghiệp vụ, `false` tương ứng “Không”, `true` tương ứng “Có”. Các biểu thức ở cột số tiền là phép thử đầu vào theo FEEL; chuỗi đầu ra được đặt trong dấu nháy. Đây là bảng quy tắc minh họa, không phải cú pháp để dán nguyên bảng Markdown vào mọi công cụ.

### 5.2. Đọc một dòng như thế nào?

Các ô đầu vào **trong cùng một dòng kết hợp bằng AND**:

- BR-01: thiếu chứng từ **và** số tiền thuộc bất kỳ giá trị hợp lệ nào → trả bổ sung.
- BR-02: đủ chứng từ **và** dưới 20 triệu → trưởng bộ phận.
- BR-03: đủ chứng từ **và** từ 20 triệu trở lên → giám đốc.

Dấu `-` là không ràng buộc thêm ở ô đó. Nó không có nghĩa “thiếu số tiền”, “số tiền bằng 0” hay “bỏ qua bước xác thực tiền”. Miền đầu vào đã được giới hạn trước khi gọi bảng. Vì thế, P12 có tiền bằng 0 không được đi vào BR-01 dù đồng thời thiếu chứng từ.

Việc đặt `duChungTu` ở cột đầu giúp người đọc thấy điều kiện chứng từ, nhưng vị trí cột không tự thực thi thứ tự nghiệp vụ. Tương tự, BR-01 đứng đầu không tạo ra quyền ưu tiên của dòng đầu. Kiểm soát tiền trước và xác nhận chứng từ trước khi chọn cấp nằm ở cách gọi quyết định; các điều kiện `true` trên BR-02, BR-03 bảo đảm phiếu thiếu chứng từ không thể nhận kết quả chọn cấp.

### 5.3. Tại sao chọn Unique?

Với Unique, một lần đánh giá không được khớp nhiều hơn một dòng. Mô hình trong bài còn đặt mục tiêu mạnh hơn: **mỗi đầu vào thuộc miền đã công bố phải khớp đúng một dòng**. Tính bao phủ đó phải được chứng minh và kiểm thử, không phải cứ ghi chữ U là tự có.

Không chọn chính sách First chỉ để BR-01 “thắng” các dòng còn lại. Nếu một dòng bị viết sai, First có thể trả kết quả theo vị trí dòng và che giấu chồng lấn. Chính sách Unique phù hợp với ý nghĩa ở đây: cùng một phiếu không được vừa trả bổ sung vừa chuyển giám đốc.

Không dùng một dòng cuối “mọi trường hợp còn lại → giám đốc”. Dòng đó sẽ che dữ liệu không hợp lệ hoặc phần quy tắc bị bỏ sót nếu người gọi vi phạm hợp đồng đầu vào.

### 5.4. Chứng minh loại trừ và bao phủ

Gọi miền số tiền hợp lệ là các số nguyên lớn hơn 0. Miền chứng từ trong bảng chỉ có hai giá trị `true` và `false`.

**Loại trừ:**

1. BR-01 đòi `false`, BR-02 và BR-03 đòi `true`, nên BR-01 không thể khớp cùng hai dòng kia.
2. BR-02 đòi số tiền nhỏ hơn 20.000.000, BR-03 đòi lớn hơn hoặc bằng 20.000.000. Không số tiền nào đồng thời thỏa cả hai.

**Bao phủ:**

1. Nếu thiếu chứng từ, mọi số tiền hợp lệ đều vào BR-01.
2. Nếu đủ chứng từ, mọi số tiền hợp lệ hoặc dưới 20.000.000, hoặc từ 20.000.000 trở lên.
3. Tại đúng 20.000.000, BR-03 khớp vì có dấu bằng. Không có khoảng trống tại ngưỡng.

Tính bao phủ này **không bao gồm** số tiền rỗng, âm, bằng 0 hoặc không nguyên. Các giá trị ấy đã được giao cho kiểm tra đầu vào. Nếu thêm loại tiền tệ khác hoặc trạng thái chứng từ khác, phải xác nhận lại miền dữ liệu và độ bao phủ; không mặc nhiên coi bảng hiện tại vẫn đủ.

## 6. Tự đối chiếu ca kiểm tra và bằng chứng

### 6.1. Phân biệt kết quả quyết định với trạng thái xử lý

| Ca | Có gọi D01? | Quy tắc/kết quả D01 | Hành động tiếp theo mong đợi |
|---|---|---|---|
| P05 | Có | BR-02 / `TRUONG_BO_PHAN` | Kiểm soát tự duyệt rồi giao trưởng bộ phận nếu không xung đột |
| P06 | Có | BR-03 / `GIAM_DOC` | Kiểm soát tự duyệt rồi giao giám đốc nếu không xung đột |
| P07 | Có | BR-03 / `GIAM_DOC` | Kiểm soát tự duyệt rồi giao giám đốc nếu không xung đột |
| P08, lần đầu | Có | BR-01 / `TRA_BO_SUNG` | Trả bổ sung; chưa giao người duyệt |
| P08, sau bổ sung | Có, đánh giá lại | BR-02 / `TRUONG_BO_PHAN` | Kiểm soát tự duyệt rồi giao đúng cấp |
| P09 | Có | BR-01 / `TRA_BO_SUNG` | Trả bổ sung, không chuyển giám đốc dù tiền đúng ngưỡng |
| P10 | Không | Không áp dụng | Dừng tại kiểm tra tiền, yêu cầu sửa số tiền |
| P11 | Có | BR-02 / `TRUONG_BO_PHAN` | Chưa giao quyền tự duyệt; chờ mua hàng xử lý ủy quyền |
| P12, lần đầu | Không | Không áp dụng | Sửa tiền trước; chưa chạy bảng, chưa xử lý theo BR-01 |
| P12, lần 2 | Có | BR-01 / `TRA_BO_SUNG` | Tiền đã hợp lệ nhưng còn thiếu chứng từ, trả bổ sung |
| P12, lần 3 | Có | BR-03 / `GIAM_DOC` | Kiểm soát tự duyệt rồi giao giám đốc theo ngưỡng gốc |

P08 không mâu thuẫn với dữ liệu mẫu ghi cấp nhận đầu tiên là trưởng bộ phận: lần đầu phiếu bị trả bổ sung, sau đó đủ chứng từ mới được chuyển cấp. Đừng ghi hành động trả bổ sung thành một “cấp duyệt sai”.

P11 cho thấy bảng định tuyến đúng chưa đủ để kết luận hệ thống đúng thẩm quyền. Phải kiểm tra cả hành động phân quyền tiếp theo. Nếu bảng trả trưởng bộ phận nhưng người đề nghị được tự bấm duyệt, hệ thống vẫn không đạt yêu cầu.

### 6.2. Mỗi ca cần bằng chứng gì?

Một ảnh chụp kết quả “giám đốc” chưa đủ để giải thích tại sao kết quả đó đúng. Hồ sơ kiểm tra nên giữ:

- Mã phiếu và mã lần gửi hoặc lần đánh giá, tránh nhầm dữ liệu trước và sau bổ sung.
- Đầu vào thực sự đã dùng: số tiền theo đồng, kết quả kiểm tra chứng từ và kết quả xác thực tiền.
- Phiên bản D01, quy tắc khớp và giá trị đầu ra. Với ca bị chặn đầu vào, bằng chứng phải thể hiện không gọi D01.
- Trạng thái sau xử lý: trả bổ sung, chờ ủy quyền hay vào đúng hàng chờ.
- Kết quả kiểm tra quyền, gồm bằng chứng người không có quyền không thể duyệt thay.

Các trường log là đề xuất thiết kế bằng chứng của BA, không phải khẳng định hệ thống giả lập đã có sẵn log này.

### 6.3. Truy vết quy tắc đến nghiệm thu

Giữ chuỗi truy vết trọng yếu của dự án:

> **BR-03 → REQ-04 → UAT-03**

| Thành phần | Nội dung cần kiểm tra |
|---|---|
| BR-03 | Đủ chứng từ, số tiền nguyên dương từ 20 triệu đồng trở lên thì chọn giám đốc |
| REQ-04 | Phiếu đủ chứng từ đúng 20 triệu phải vào hàng chờ giám đốc; trưởng bộ phận không thể phê duyệt thay |
| UAT-03 | Dùng ca đủ chứng từ 20.000.000 đồng; xác nhận kết quả BR-03, hàng chờ giám đốc và việc từ chối quyền duyệt của trưởng bộ phận |
| Bằng chứng | Dữ liệu đầu vào, phiên bản bảng, quy tắc khớp, bản ghi hàng chờ và kết quả kiểm tra quyền |

Bổ sung các dòng truy vết tương tự cho BR-01, BR-02 và kiểm soát đầu vào/ủy quyền bằng mã yêu cầu được nhóm dự án thống nhất. Không gán các kiểm soát ngoài bảng vào BR-03 chỉ vì chúng cùng tham gia một ca nghiệm thu.

**Thử phát hiện lỗi:** trong một bản sao dùng để kiểm tra, bỏ dấu bằng khỏi `>= 20000000`. Ca P06 phải phát hiện phiếu đúng 20 triệu không còn có dòng khớp. Nếu ca kiểm tra vẫn được ghi đạt mà không phát hiện vấn đề, bằng chứng hoặc điều kiện kiểm tra chưa đủ mạnh. Không sửa bảng gốc chỉ để tạo lỗi minh họa.

## 7. Những lỗi mô hình cần tránh

| Lỗi | Hậu quả cụ thể | Cách sửa |
|---|---|---|
| Chỉ kiểm tra “là số”, không kiểm tra nguyên dương | Tiền bằng 0 hoặc không nguyên lọt vào quyết định | Đặt điều kiện gọi bảng rõ ràng và kiểm tra trước D01 |
| BR-02, BR-03 không có điều kiện đủ chứng từ | P09 vừa khớp trả bổ sung vừa khớp chọn giám đốc | Gắn `true` ở cả hai dòng chọn cấp |
| Dùng `<= 20000000` cho trưởng bộ phận | P06 sai cấp; có thể chồng lấn nếu BR-03 vẫn dùng `>=` | Giữ `<` cho trưởng bộ phận và `>=` cho giám đốc |
| Cả hai dòng chọn cấp đều dùng dấu nghiêm ngặt `<` và `>` | Không dòng nào nhận đúng 20 triệu | Giao điểm bằng ngưỡng cho BR-03 |
| Cho dòng thiếu chứng từ so ngưỡng trước khi trả bổ sung | Người học tưởng phiếu thiếu vẫn có thể vào hàng chờ duyệt | Tách rõ trả bổ sung khỏi kết quả chọn cấp |
| Dùng thứ tự dòng thay cho điều kiện loại trừ | Đổi vị trí dòng có thể đổi kết quả | Viết điều kiện đầy đủ và dùng Unique |
| Coi `-` là giá trị rỗng | Dữ liệu thiếu tiền bị hiểu nhầm là hợp lệ | Giải thích miền đầu vào và ý nghĩa dấu gạch |
| Đầu ra là một tên người cụ thể | Lẫn chính sách phân cấp với phân công, dễ cho tự duyệt | Bảng trả cấp; cơ chế giao quyền xử lý người cụ thể |
| Chỉ kiểm thử giá trị “tròn” như 10 và 30 triệu | Không bắt được lỗi dấu bằng tại ngưỡng | Giữ bộ ba 19.999.999 / 20.000.000 / 20.000.001 |

## 8. Hoàn thiện hồ sơ BA để bàn giao

Trước khi giao cho phát triển và nghiệm thu, cần xác nhận bốn lớp thống nhất:

1. **Nguồn và thẩm quyền:** ai xác nhận danh mục chứng từ, ngưỡng tiền và quy tắc không tự duyệt? Nguồn nào là căn cứ khi có ý kiến khác nhau?
2. **Mô hình và hợp đồng:** tên D01, đầu vào, đơn vị đồng, điều kiện gọi, đầu ra và ý nghĩa của Unique phải khớp giữa sơ đồ, bảng và đặc tả.
3. **Truy vết và kiểm thử:** mỗi quy tắc có ca kiểm tra; các điều kiện ngoài bảng cũng có bằng chứng chặn hoặc giao quyền tương ứng.
4. **Sử dụng và đo lường:** ghi được lần gửi đầu, lần bổ sung và quyết định cuối để đo thời gian chờ; ghi cấp nhận sau khi đủ chứng từ để kiểm tra tỷ lệ sai cấp.

Thời gian chờ của dự án tính từ lần gửi đầu đến quyết định cuối, gồm cả thời gian bổ sung chứng từ. Không khởi động lại đồng hồ tại lần gọi D01 sau bổ sung để làm số liệu trông tốt hơn. Bảng DMN đúng giúp kiểm soát định tuyến; nó không tự chứng minh mục tiêu giảm chờ đã đạt.

Bảng trong bài dùng ngưỡng gốc **20 triệu đồng**. Bản sao chính sách thử nghiệm có hiệu lực từ 01/07 với ngưỡng 25 triệu phải được quản lý như phiên bản khác; không thay ngưỡng ở bảng gốc rồi áp ngược cho phiếu đã nộp trước đó. Hồ sơ cần cho biết phiên bản đã được chọn để giải thích lại một quyết định trong quá khứ.

### Phiếu tự kiểm trước khi nộp

- [ ] Tôi có một sơ đồ phụ thuộc với đầu vào, D01 và nguồn chính sách; không nhầm với lưu đồ quy trình.
- [ ] Tôi chặn tiền thiếu, không nguyên hoặc không dương trước khi gọi bảng, kể cả khi thiếu chứng từ.
- [ ] Bảng có đúng các nhánh trả bổ sung, trưởng bộ phận và giám đốc; các dòng loại trừ và bao phủ miền đầu vào đã công bố.
- [ ] P09 trả bổ sung; P06 đúng 20 triệu vào giám đốc; P12 được xử lý đúng qua ba lần gửi.
- [ ] P11 không được tự duyệt dù kết quả chọn cấp là trưởng bộ phận.
- [ ] Tôi có chuỗi BR-03 → REQ-04 → UAT-03 và bằng chứng kiểm tra hàng chờ lẫn quyền thao tác.
- [ ] Tôi phân biệt rõ đề xuất thiết kế bằng chứng với bằng chứng đã thực sự thu thập.

**Điểm cốt lõi:** một quyết định dễ kiểm chứng không chỉ có kết quả đúng trong ví dụ thuận lợi. Nó có miền đầu vào rõ ràng, các dòng không chồng lấn, không để hở ca biên và được dùng đúng trong quy trình. Với dự án này, tiền hợp lệ là điều kiện vào bảng, thiếu chứng từ là kết quả trả bổ sung, còn cấp duyệt chỉ được chọn khi đủ chứng từ.
