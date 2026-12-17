# Theo dõi lượt in, tải và cung cấp hồ sơ cho người được ủy quyền

> **Trọng tâm bài học:** Thiết kế đối chứng cấp quản trị bằng cách tách lượt mô phỏng, số quan sát và kết luận, để số tổng hợp không che mất phần thiếu hoặc mâu thuẫn. **Nguyên tắc cốt lõi:** Giữ nguyên các cờ niêm kín do giảng viên cấp, áp dụng thứ tự phân loại nhất quán và chỉ kết luận trong phạm vi dữ kiện của từng vòng học tập.

## Mục tiêu học tập

- Phân biệt được lượt mô phỏng, quan sát chứng cứ và kết luận đối chứng.
- Phân loại được cả tám thẻ mẫu mà không suy ra quyền thực tế.
- Giải thích được tại sao nhiều quan sát không đồng nghĩa có nhiều lượt.
- Tách được thiếu cờ, thiếu chứng cứ và mâu thuẫn chứng cứ.
- Đề xuất được tiêu chí nghiệm thu cấp quản trị chỉ dùng dữ liệu giả lập tối thiểu.

## 1. Phạm vi bài học: giám sát kiểm soát, không thực hiện cung cấp hồ sơ

Trong vận hành cơ sở y tế, ban quản trị cần biết các nhóm hoạt động liên quan đến hồ sơ có được giám sát đầy đủ hay không. Một con số tổng cộng chưa trả lời được ba câu hỏi: căn cứ kiểm soát có còn phù hợp, chứng cứ có đủ để kết luận, và đơn vị đếm có nhất quán không?

Bài này dùng **bảng mô phỏng cấp quản trị**, chỉ có nhãn sự kiện niêm kín, số đếm và cờ giả lập do giảng viên cung cấp. Người học phân tích mức độ đầy đủ của đối chứng, không thực hiện bất kỳ hoạt động in, tải, chuyển giao hoặc tiết lộ nào. Các nhãn `K-A`, `K-B`, `K-C` không có ánh xạ được công bố sang hành vi, chức năng hay giao diện thực tế. Không suy đoán hoặc tự bổ sung ánh xạ đó.

> **Điểm cần giữ:** Cờ giả lập đạt điều kiện chỉ là đầu vào của bài tập đối chứng. Nó không cấp quyền thật, không phải hướng dẫn xác định người có quyền nhận hồ sơ, và không cho phép thực hiện một hoạt động trên hệ thống.

Không dùng dữ liệu người bệnh, nội dung hồ sơ hoặc kết quả, tài liệu ủy quyền, danh tính người nhận, địa chỉ liên hệ hay nhật ký thực. Không tìm kiếm, truy xuất hoặc trích xuất dữ liệu để làm bài. Toàn bộ thẻ mô phỏng được cung cấp sẵn dưới đây; ngoài việc phân loại và tính số tổng hợp, không có hoạt động bên ngoài nào.

## 2. Đặt chủ đề trong chuỗi vận hành y tế

Module tập trung vào nghiệp vụ từ đặt lịch, tiếp nhận, quản lý lượt khám đến chỉ định dịch vụ, kết quả, cấp phát, viện phí và đối chiếu quyền lợi. Khi giám sát hoạt động liên quan đến hồ sơ, cần giữ ranh giới giữa các đối tượng nghiệp vụ, dù bài này không chứa đối tượng thật.

| Khái niệm nghiệp vụ | Vai trò khái quát | Suy diễn cần tránh khi đối chứng |
|---|---|---|
| Hồ sơ người bệnh | Tập hợp thông tin gắn với một chủ thể trong mô hình nghiệp vụ | Coi một trạng thái của hồ sơ là căn cứ chung cho mọi hoạt động khác |
| Lịch hẹn | Cam kết sắp xếp một hoạt động tương lai | Coi có lịch hẹn là đã có lượt khám hoặc đã hoàn tất dịch vụ |
| Lượt khám | Đơn vị tương tác vận hành trong một bối cảnh cụ thể | Coi trạng thái của một lượt là trạng thái của toàn bộ hồ sơ |
| Chỉ định dịch vụ | Yêu cầu nghiệp vụ đối với một dịch vụ | Coi yêu cầu đã tạo là kết quả đã có |
| Kết quả | Đối tượng đầu ra có thể có các phiên bản | Coi có phiên bản mới là phiên bản cũ chưa từng tồn tại |

Bảng chỉ làm rõ ngữ nghĩa. Không gắn các khái niệm này với mã người bệnh hay tài liệu cụ thể. Bài tập cũng không đặt người học vào vai xác minh giấy tờ, xác định quyền pháp lý hoặc quyết định đối tượng được nhận dữ liệu.

Viện phí là một tuyến nghiệp vụ riêng. Trạng thái thu tiền, phần người bệnh chịu, phần bên chi trả chịu và trạng thái đối chứng nhật ký không được dùng thay cho nhau. Bài này không cung cấp số tiền, công thức quyền lợi hay hướng dẫn thanh toán. Một cờ giám sát đạt không chứng minh nghĩa vụ tài chính đã hoàn tất; một trạng thái thu tiền cũng không tạo ra quyền tiếp cận hồ sơ.

## 3. Ba đơn vị phải tách riêng

### 3.1. Lượt mô phỏng

Một **lượt mô phỏng** là một thẻ học tập mà giảng viên đã xác định ranh giới. Trong tình huống mẫu có tám thẻ `G01` đến `G08`. Đây là mã thẻ, không phải mã hồ sơ, mã người nhận hay mã yêu cầu trên hệ thống.

Người học không tự suy ra các thẻ nào cùng một người hoặc cùng một hồ sơ. Quy tắc một thẻ tương ứng một lượt chỉ có giá trị trong bộ dữ kiện của bài này.

### 3.2. Quan sát chứng cứ

Một lượt mô phỏng có thể có nhiều **quan sát chứng cứ giả lập**. Giảng viên chỉ cho số lượng quan sát và cờ chất lượng đã định sẵn, không cung cấp bản ghi gốc hoặc nội dung của quan sát.

Hai quan sát cho một thẻ không tự động chứng minh có hai lượt. Ngược lại, một quan sát duy nhất không tự động chứng minh chứng cứ đầy đủ. Số lượng quan sát và cờ đầy đủ là hai đầu vào độc lập.

### 3.3. Kết luận đối chứng

**Kết luận đối chứng** trả lời liệu dữ kiện giả lập có đủ để phân loại thẻ theo bộ quy tắc học tập hay chưa. Kết luận này khác với cờ kết quả giả lập đã quan sát.

Ví dụ, một thẻ có thể có cờ kết quả `KHÔNG_XÁC_NHẬN`, nhưng vẫn được phân loại `ĐÃ_ĐỐI_CHIẾU` nếu cờ điều kiện đạt, chứng cứ đủ và kết quả đã xác định. Điều đó không nói gì về một hoạt động thực tế: chỉ có bộ dữ kiện học tập là đủ để kết luận rằng kết quả của thẻ không được xác nhận.

## 4. Bộ cờ do giảng viên cung cấp

### 4.1. Cờ điều kiện ủy quyền giả lập

Tên gọi “ủy quyền” trong bảng dưới đây chỉ mô phỏng một điều kiện kiểm soát đã được quyết định từ trước. Người học không xác định điều kiện đó bằng cách xem tài liệu hoặc liên hệ bất kỳ ai.

| Cờ | Ý nghĩa duy nhất trong bài học | Cách xử lý trên bảng đối chứng |
|---|---|---|
| `ĐẠT` | Giảng viên đánh dấu điều kiện mô phỏng đạt tại mốc của thẻ | Tiếp tục xem xét chất lượng chứng cứ; chưa đủ để kết luận |
| `KHÔNG_ĐẠT` | Giảng viên đánh dấu điều kiện mô phỏng không đạt | Phân loại giữ theo cờ; không đổi cờ |
| `CHƯA_CÓ` | Chưa được giảng viên cung cấp kết luận điều kiện | Phân loại giữ theo cờ; không mặc định là đạt |
| `ĐÃ_THAY_ĐỔI` | Giảng viên đánh dấu điều kiện đã đổi so với bộ dữ kiện trước | Phân loại giữ theo cờ; không dùng kết luận cũ thay thế |

Cờ không phải quyền truy cập thật. Quan hệ gia đình, vai trò nhân sự, trạng thái thanh toán hoặc tính khẩn của yêu cầu không phải dữ kiện đầu vào của bài và không được dùng để tự sửa cờ.

### 4.2. Cờ chất lượng chứng cứ giả lập

| Cờ | Nghĩa trong bài | Giới hạn kết luận |
|---|---|---|
| `ĐỦ` | Giảng viên xác nhận các dấu hiệu cần thiết của bài tập đã có và nhất quán | Có thể xét tiếp cờ kết quả nếu điều kiện đạt |
| `THIẾU` | Bộ thẻ còn thiếu một dấu hiệu cần thiết | Không tự bù bằng phỏng đoán hoặc bằng số lượng quan sát |
| `MÂU_THUẪN` | Các dấu hiệu trên thẻ không nhất quán theo đánh giá của giảng viên | Không chọn một dấu hiệu thuận tiện để kết luận |

Bài học không hướng dẫn kiểm tra hệ thống thật để tìm phần thiếu hoặc truy nguyên bản ghi. “Thiếu” và “mâu thuẫn” là cờ giảng viên đã cấp, không phải lời mời người học tìm thêm dữ liệu.

### 4.3. Cờ kết quả giả lập

- `XÁC_NHẬN`: kết quả mô phỏng đã được giảng viên đánh dấu xác nhận.
- `KHÔNG_XÁC_NHẬN`: kết quả mô phỏng đã được đánh dấu không xác nhận.
- `CHƯA_BIẾT`: chưa có kết quả xác định trong bộ thẻ.

Không diễn giải `XÁC_NHẬN` thành “một người thực tế đã nhận dữ liệu”. Không diễn giải `KHÔNG_XÁC_NHẬN` thành chứng cứ về hành vi sai phạm. Các từ này chỉ là giá trị của bộ dữ kiện học tập, không mô tả việc đã xảy ra bên ngoài lớp học.

## 5. Quy tắc phân loại cấp quản trị

Có ba nhóm kết luận trong mô hình:

1. `GIỮ_THEO_CỜ`: điều kiện giả lập là `KHÔNG_ĐẠT`, `CHƯA_CÓ` hoặc `ĐÃ_THAY_ĐỔI`.
2. `GIỮ_CHỨNG_CỨ`: điều kiện giả lập `ĐẠT`, nhưng chứng cứ chưa đủ, mâu thuẫn hoặc kết quả còn `CHƯA_BIẾT`.
3. `ĐÃ_ĐỐI_CHIẾU`: điều kiện giả lập `ĐẠT`, chứng cứ `ĐỦ`, kết quả là `XÁC_NHẬN` hoặc `KHÔNG_XÁC_NHẬN`.

Nếu một thẻ đồng thời có nhiều vấn đề, dùng thứ tự ưu tiên trên để mỗi thẻ chỉ thuộc một nhóm chính. Vẫn bảo lưu cờ vấn đề còn lại trong bộ thẻ; nhóm chính không xóa các vấn đề thứ cấp.

```mermaid
flowchart TD
    A["Thẻ giả lập do giảng viên cấp"] --> V{"Đủ trường và đúng miền giá trị?"}
    V -- Không --> U["CHƯA_PHÂN_LOẠI: ghi nhận dữ kiện chưa hợp lệ"]
    V -- Có --> B{"Cờ điều kiện là ĐẠT?"}
    B -- Không --> C["GIỮ_THEO_CỜ"]
    B -- Có --> D{"Chứng cứ ĐỦ và kết quả đã xác định?"}
    D -- Không --> E["GIỮ_CHỨNG_CỨ"]
    D -- Có --> F["ĐÃ_ĐỐI_CHIẾU"]
    U --> G["Chỉ tổng hợp số đếm học tập, nêu riêng thẻ chưa phân loại"]
    C --> G
    E --> G
    F --> G
```

Sơ đồ kết thúc ở số đếm. Không có nhánh “thực hiện”, “cho phép tiếp tục” hay “cung cấp dữ liệu”. Việc phân loại chỉ thay đổi kết luận của bài tập.

### Bảng quyết định rút gọn

Bảng chỉ áp dụng cho thẻ có đủ trường bắt buộc và mọi cờ thuộc miền giá trị đã định nghĩa. Thẻ chưa hợp lệ được ghi riêng trước bước phân nhóm, như nhánh đầu tiên của sơ đồ.

| Điều kiện giả lập | Chứng cứ | Kết quả giả lập | Nhóm chính |
|---|---|---|---|
| Khác `ĐẠT` | Bất kỳ | Bất kỳ | `GIỮ_THEO_CỜ` |
| `ĐẠT` | `THIẾU` hoặc `MÂU_THUẪN` | Bất kỳ | `GIỮ_CHỨNG_CỨ` |
| `ĐẠT` | `ĐỦ` | `CHƯA_BIẾT` | `GIỮ_CHỨNG_CỨ` |
| `ĐẠT` | `ĐỦ` | `XÁC_NHẬN` | `ĐÃ_ĐỐI_CHIẾU` |
| `ĐẠT` | `ĐỦ` | `KHÔNG_XÁC_NHẬN` | `ĐÃ_ĐỐI_CHIẾU` |

Một cặp cờ bất thường không được “sửa cho hợp lý” bằng cách đổi dữ kiện. Nếu ngoài các giá trị đã định nghĩa hoặc thiếu trường bắt buộc, giữ thẻ chưa phân loại và ghi rõ bộ dữ kiện chưa hợp lệ. Không gán một giá trị mặc định để làm đẹp tổng số.

## 6. Sản phẩm mẫu: đối chứng đầu-cuối tám thẻ đã niêm kín

### 6.1. Đầu vào đầy đủ

Bộ dữ kiện dưới đây là toàn bộ đầu vào. Không có danh sách người bệnh, nội dung báo cáo, tài liệu hồ sơ, địa chỉ liên hệ hoặc tệp đính kèm phía sau các mã.

| Thẻ | Nhãn niêm kín | Số quan sát | Cờ điều kiện giả lập | Cờ chứng cứ | Cờ kết quả giả lập |
|---|---|---:|---|---|---|
| G01 | K-A | 2 | ĐẠT | ĐỦ | XÁC_NHẬN |
| G02 | K-B | 1 | ĐẠT | ĐỦ | KHÔNG_XÁC_NHẬN |
| G03 | K-C | 1 | CHƯA_CÓ | ĐỦ | CHƯA_BIẾT |
| G04 | K-A | 1 | KHÔNG_ĐẠT | ĐỦ | KHÔNG_XÁC_NHẬN |
| G05 | K-C | 1 | ĐẠT | THIẾU | CHƯA_BIẾT |
| G06 | K-B | 2 | ĐẠT | MÂU_THUẪN | CHƯA_BIẾT |
| G07 | K-A | 1 | ĐẠT | ĐỦ | XÁC_NHẬN |
| G08 | K-C | 1 | ĐÃ_THAY_ĐỔI | ĐỦ | CHƯA_BIẾT |

Giả định phạm vi: tám thẻ thuộc cùng một vòng học tập; không thẻ nào bị lặp; số quan sát đã được giảng viên xác định. Nhãn không được giải niêm. Không suy luận quan hệ giữa các thẻ từ việc cùng nhãn.

### 6.2. Yêu cầu phân tích

Trước khi xem phần đối chiếu, hãy:

1. Phân loại tám thẻ theo bảng quyết định.
2. Tính tổng số thẻ, tổng số quan sát và số thẻ của từng nhãn.
3. Tính số thẻ trong từng nhóm kết luận, bảo đảm mỗi thẻ chỉ đếm một lần.
4. Tính riêng phân bố cờ kết quả, không nhập cờ kết quả vào nhóm kết luận.
5. Nêu hai kết luận mà ban quản trị chưa được phép suy ra từ các số này.

### 6.3. Đối chiếu lập luận

<details>
<summary>Mở sau khi tự phân loại tám thẻ</summary>

| Thẻ | Nhóm chính | Lập luận |
|---|---|---|
| G01 | ĐÃ_ĐỐI_CHIẾU | Điều kiện đạt, chứng cứ đủ, kết quả xác định; hai quan sát vẫn chỉ là một thẻ |
| G02 | ĐÃ_ĐỐI_CHIẾU | Kết quả không xác nhận nhưng đã xác định; không bắt buộc phải có kết quả xác nhận mới đối chiếu được |
| G03 | GIỮ_THEO_CỜ | Cờ điều kiện chưa có; chứng cứ đủ không thay thế cờ này |
| G04 | GIỮ_THEO_CỜ | Cờ điều kiện không đạt; không đổi nhóm vì cờ kết quả đã xác định |
| G05 | GIỮ_CHỨNG_CỨ | Điều kiện đạt nhưng chứng cứ thiếu và kết quả chưa biết |
| G06 | GIỮ_CHỨNG_CỨ | Điều kiện đạt nhưng chứng cứ mâu thuẫn; hai quan sát không làm hết mâu thuẫn |
| G07 | ĐÃ_ĐỐI_CHIẾU | Cả ba điều kiện của nhóm đã đối chiếu đều đạt |
| G08 | GIỮ_THEO_CỜ | Cờ đã thay đổi; không tái sử dụng kết luận điều kiện cũ |

Tổng số thẻ là 8; tổng số quan sát là 10. Phân bố nhãn: K-A có 3 thẻ và 4 quan sát; K-B có 2 thẻ và 3 quan sát; K-C có 3 thẻ và 3 quan sát.

Phân bố nhóm chính: 3 thẻ `ĐÃ_ĐỐI_CHIẾU`, 3 thẻ `GIỮ_THEO_CỜ`, 2 thẻ `GIỮ_CHỨNG_CỨ`. Tổng là 8, không phải 10.

Phân bố cờ kết quả: 2 thẻ `XÁC_NHẬN`, 2 thẻ `KHÔNG_XÁC_NHẬN`, 4 thẻ `CHƯA_BIẾT`. Tổng cũng là 8, nhưng đây là một chiều phân loại khác.

Không được suy ra rằng có mười hoạt động thực tế, rằng ai đó đã nhận hồ sơ, rằng điều kiện pháp lý đã đáp ứng, hoặc rằng thẻ đang giữ chứng minh có sai phạm.

</details>

### 6.4. Những điểm thiết kế được kiểm chứng

- **Tách lượt khỏi quan sát:** G01 và G06 ngăn lỗi cộng mỗi quan sát thành một lượt.
- **Tách căn cứ khỏi kết quả:** G02 và G04 cùng có kết quả không xác nhận nhưng thuộc hai nhóm chính khác nhau.
- **Không mặc định cho phép:** G03 không có cờ điều kiện đạt nên vẫn phải giữ theo cờ.
- **Không lấy số lượng thay chất lượng:** G06 có hai quan sát nhưng cờ mâu thuẫn vẫn giữ nguyên.
- **Không tái dùng điều kiện cũ:** G08 được phân loại theo cờ thay đổi mà giảng viên đã cấp, không theo giả định trước đó.

Nhánh ngoại lệ bổ sung: nếu giảng viên cấp một phiên bản thẻ mới cho G05, người học đối chiếu phiên bản mới trong một vòng học tập riêng. Không ghi đè dữ kiện cũ, không cộng cả hai phiên bản như hai lượt của cùng vòng, và không mô tả quá khứ như thể trước đây chứng cứ đã đủ.

### 6.5. Đầu ra và tiêu chí chấp nhận

Luồng đầu-cuối của sản phẩm mẫu là: nhận nguyên bộ G01–G08, kiểm tra tính hợp lệ của các trường đã cấp, phân loại từng thẻ, cộng riêng hai đơn vị đếm, rồi trình bày số tổng hợp cùng giới hạn kết luận. Bảng ở mục 6.3 là đầu ra đối chiếu từng thẻ; bản tóm tắt cấp quản trị là: **vòng G có 8 thẻ, 10 quan sát; đã đối chiếu 3, giữ theo cờ 3, giữ chứng cứ 2; chưa phân loại 0**. Không có sản phẩm chứa nội dung hồ sơ hoặc quyết định thực hiện hoạt động thật.

| Mã | Given: dữ kiện đã cấp | When: thao tác học tập | Then: đầu ra phải đạt |
|---|---|---|---|
| AC-01 | Tám thẻ G01–G08, không thẻ lặp | Cộng số thẻ và số quan sát | Có 8 thẻ và 10 quan sát; không dùng 10 làm mẫu số tỷ lệ thẻ |
| AC-02 | G02 có điều kiện đạt, chứng cứ đủ, kết quả không xác nhận | Áp dụng bảng quyết định | G02 thuộc nhóm đã đối chiếu; không đổi kết quả thành xác nhận |
| AC-03 | G04 có điều kiện không đạt và kết quả không xác nhận | Phân loại theo thứ tự ưu tiên | G04 giữ theo cờ; kết quả xác định không thay thế điều kiện |
| AC-04 | G06 có hai quan sát nhưng chứng cứ mâu thuẫn | Kiểm tra chất lượng đối chứng | G06 giữ chứng cứ; không chọn một quan sát để xóa mâu thuẫn |
| AC-05 | Có một phiên bản G05 mới ở vòng khác | So sánh hai vòng học tập | Giữ kết luận của từng vòng, không cộng hai phiên bản thành hai lượt trong vòng G |

Bộ tiêu chí kiểm tra được cả tính đầy đủ của phép đếm, sự độc lập của các cờ và nhánh thay đổi phiên bản. Nếu một thẻ mới thiếu trường hoặc có giá trị ngoài miền, đầu ra ghi riêng số chưa phân loại thay vì tự gán vào ba nhóm chính; đây là ngoại lệ dữ kiện, không phải kết luận về quyền thật.

## 7. Số tổng hợp phục vụ quản trị

### 7.1. Mẫu số phải được nêu rõ

Trong bộ mẫu:

- Tỷ lệ thẻ đã đối chiếu: `3 / 8 = 37,5%`.
- Tỷ lệ thẻ giữ theo cờ: `3 / 8 = 37,5%`.
- Tỷ lệ thẻ giữ vì chứng cứ: `2 / 8 = 25%`.
- Số quan sát trung bình mỗi thẻ: `10 / 8 = 1,25`.

Chỉ số cuối là mật độ quan sát của bộ bài, không phải điểm chất lượng. Không có mục tiêu tăng số quan sát vô hạn. Ba tỷ lệ đầu cộng thành 100% vì các nhóm chính loại trừ nhau và bao phủ đủ tám thẻ hợp lệ.

Nếu một vòng học tập có thẻ chưa hợp lệ, phải nêu riêng số thẻ chưa phân loại. Không bỏ chúng khỏi mẫu số mà không giải thích. Nếu không có thẻ nào, ghi “không có mẫu”, không gọi là 0% hay 100% đạt.

### 7.2. Không đánh tráo hai chiều phân bố

`2 / 8 = 25%` là tỷ lệ thẻ có cờ kết quả `XÁC_NHẬN`. Nó không phải tỷ lệ đã đối chiếu. G02 làm rõ sự khác biệt: thẻ đã đối chiếu nhưng cờ kết quả không xác nhận.

Cũng không dùng `2 / 3` như một chỉ số “thành công” mà bỏ bối cảnh: mẫu số 3 chỉ gồm các thẻ đã đối chiếu, còn 5 thẻ khác chưa thuộc nhóm đó. Nếu có nêu tỷ lệ điều kiện như vậy, phải ghi rõ đây là phân bố trong nhóm nhỏ, không phải kết quả cho cả tám thẻ.

### 7.3. Giới hạn của mức chi tiết

Trong lớp học, bảng thẻ chỉ phục vụ tính toán. Sản phẩm học tập cấp quản trị ưu tiên số lượng theo nhóm, nhãn niêm kín và vòng học tập. Không bổ sung tên người, nội dung tài liệu, bản xem trước, đường dẫn, vị trí lưu, thông tin máy trạm hoặc dấu vết định danh.

Trong tình huống thực tế, ngay cả các bảng tổng hợp có nhóm rất nhỏ cũng có thể cần kiểm soát riêng về quyền riêng tư. Bài này không đặt ngưỡng pháp lý hoặc hướng dẫn công bố. Người học chỉ ghi nhận rằng mức tổng hợp được phép dùng phải do chính sách quản trị phù hợp xác định, không do nhu cầu làm bảng đẹp hơn.

## 8. Phân tách trách nhiệm ở mức mô hình

Đây là phân vai trong bài tập, không phải danh sách người cần liên hệ.

| Vai trò giả lập | Đầu vào được cấp | Trách nhiệm trong bài | Không thuộc trách nhiệm |
|---|---|---|---|
| Giảng viên | Bộ thẻ tổng hợp hoàn toàn hư cấu | Cấp cờ, xác định ranh giới lượt và phiên bản bộ thẻ | Chỉ dẫn người học truy cập hồ sơ thật |
| Người học phân tích | Bảng thẻ niêm kín | Áp dụng quy tắc, tính số, giải thích phần chưa kết luận được | Tự xác minh quyền thật hoặc thay đổi cờ |
| Người học đối chiếu chéo | Cùng bộ thẻ và quy tắc | Kiểm tra đơn vị đếm, tính đầy đủ của phân loại | Tìm thêm nhật ký hoặc tài liệu ngoài bộ bài |
| Vai quản trị trong thảo luận | Các số tổng hợp học tập | Nhận diện nhóm vấn đề, đánh giá tính rõ ràng của tiêu chí | Kết luận một cá nhân hay một cơ sở đã vi phạm |

Tách người cấp cờ khỏi người phân tích giúp tránh việc người học tự tạo căn cứ rồi tự xác nhận kết luận của chính mình. Tách bảng thẻ khỏi nội dung hồ sơ giúp bài tập đánh giá thiết kế kiểm soát mà không cần dữ liệu nhạy cảm.

## 9. Các tình huống nghiệp vụ lân cận và ranh giới đối chứng

Bốn tình huống sau chỉ minh họa quan hệ khái niệm; không bổ sung ca thực hành thực tế hoặc yêu cầu truy vết dữ liệu:

- **Đặt trùng lịch:** Trạng thái giải quyết xung đột lịch và trạng thái giám sát hồ sơ là hai chiều khác nhau. Không suy ra một hoạt động liên quan đến hồ sơ là hợp lệ chỉ vì lịch hẹn đã được điều chỉnh.
- **Gộp hồ sơ trùng:** Trong mô hình nghiệp vụ, quyết định gộp cần phê duyệt của con người và bảo toàn dấu vết. Việc gộp không biến các quan sát lịch sử thành một sự kiện duy nhất, cũng không cho phép tự mở rộng phạm vi giám sát sang dữ liệu thật.
- **Hủy dịch vụ đã thu tiền:** Nhánh điều chỉnh dịch vụ và hoàn tiền thuộc tuyến vận hành tài chính riêng. Không dùng kết quả đối chiếu nhật ký để tự xác định phần từng bên phải chịu hoặc chứng minh hoàn tiền đã hoàn tất.
- **Điều chỉnh kết quả:** Cần phân biệt phiên bản kết quả trong nghiệp vụ và phiên bản kết luận đối chứng. Thay đổi một phiên bản không làm dữ kiện đã ghi nhận của phiên bản trước trở nên chưa từng tồn tại. Bài không cung cấp nội dung kết quả hoặc hướng dẫn đánh giá chuyên môn.

Các phân biệt này giữ cho BA mô tả đúng ranh giới hệ thống và trách nhiệm mà không đi vào chẩn đoán, điều trị, quyết định quyền lợi hoặc tư vấn pháp lý.

## 10. Chất lượng chứng cứ và tính liền mạch của kết luận

Ở cấp quản trị, câu hỏi trọng tâm là “kết luận này dựa trên bộ dữ kiện nào?”, không phải “lấy thêm được bao nhiêu nội dung?”. Trong mô hình học tập, mỗi kết luận gắn với phiên bản bộ thẻ mà giảng viên đã cấp và bộ quy tắc phân loại đang dùng.

Ba nguyên tắc thiết kế:

1. **Không sửa ngược dữ kiện để khớp kết luận.** Khi cờ đổi, kết luận mới phải thể hiện sự thay đổi thay vì ghi đè lịch sử học tập.
2. **Không xóa phần chưa biết.** Các thẻ thiếu hoặc mâu thuẫn vẫn nằm trong số tổng hợp dưới nhóm phù hợp.
3. **Không biến đối chứng thành một nguồn lộ dữ liệu mới.** Chỉ dùng số đếm và cờ cần thiết; không có nội dung hồ sơ hay bản ghi thật trong bài.

HL7 FHIR R4 mô tả AuditEvent là tài nguyên phục vụ nhật ký an ninh; nhiều bên quan sát cùng một sự kiện có thể tạo nhiều bản ghi. Tài liệu cũng nhấn mạnh việc bảo vệ tính toàn vẹn và giới hạn tiếp cận nhật ký. Đây là nền tham khảo cho tư duy quản trị, không phải yêu cầu triển khai trong bài. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Các nhãn K-A/K-B/K-C, các cờ tiếng Việt và ba nhóm kết luận là quy ước học tập riêng. Chúng không phải mã FHIR, không khẳng định tuân thủ một tiêu chuẩn hay pháp luật, và không cung cấp ánh xạ kỹ thuật.

## Lỗi thường gặp và cách sửa

| Lỗi lập luận | Hệ quả đối với số tổng hợp | Cách sửa an toàn |
|---|---|---|
| Cộng số quan sát thành số lượt | Báo 10 lượt thay vì 8 thẻ | Tách hai đơn vị và dùng ranh giới thẻ đã được cấp |
| Coi cờ điều kiện đạt là kết luận cuối | Đưa G05, G06 vào nhóm đã đối chiếu | Xét tiếp chất lượng chứng cứ và cờ kết quả |
| Coi cờ kết quả không xác nhận là lỗi dữ liệu | Gạt G02 khỏi nhóm đã đối chiếu | Phân biệt kết quả xác định với kết quả mong muốn |
| Mặc định cờ chưa có là đạt | Làm biến mất nhóm thiếu căn cứ | Giữ theo cờ; không tự bổ sung dữ kiện |
| Hai quan sát thì chọn một quan sát thuận lợi | Che mất mâu thuẫn ở G06 | Tôn trọng cờ mâu thuẫn do giảng viên cấp |
| Đổi kết luận cũ để trông nhất quán | Mất ý nghĩa của phiên bản | Phân biệt vòng học tập và kết luận của từng phiên bản |
| Tự đoán ý nghĩa K-A/K-B/K-C | Phá ranh giới niêm kín của bài | Chỉ phân nhóm theo nhãn, không gán hành vi |
| Lấy tiền đã thu làm căn cứ tiếp cận | Trộn tuyến tài chính với kiểm soát hồ sơ | Giữ hai trạng thái độc lập; không quyết định quyền thật |
| Bổ sung chi tiết định danh cho dễ giải thích | Biến bảng quản trị thành nơi chứa dữ liệu không cần thiết | Dùng lập luận theo cờ và số tổng hợp có sẵn |

## Bài thực hành

### Bài 1. Phân loại bốn thẻ mới

Các thẻ hoàn toàn hư cấu sau thuộc **một vòng học tập khác**, không cộng vào tám thẻ mẫu. Nhãn vẫn niêm kín; cờ vẫn do giảng viên cấp.

| Thẻ | Nhãn | Số quan sát | Điều kiện giả lập | Chứng cứ | Kết quả giả lập |
|---|---|---:|---|---|---|
| H01 | K-B | 1 | ĐẠT | ĐỦ | CHƯA_BIẾT |
| H02 | K-C | 2 | CHƯA_CÓ | THIẾU | CHƯA_BIẾT |
| H03 | K-A | 1 | ĐẠT | ĐỦ | KHÔNG_XÁC_NHẬN |
| H04 | K-C | 1 | ĐÃ_THAY_ĐỔI | ĐỦ | XÁC_NHẬN |

Yêu cầu: xác định nhóm chính của từng thẻ; tính số thẻ và số quan sát; giải thích tại sao H04 không vào nhóm đã đối chiếu. Không sửa bất kỳ cờ nào.

<details>
<summary>Đáp án gợi ý bài 1</summary>

- H01: `GIỮ_CHỨNG_CỨ`, vì kết quả chưa biết dù chứng cứ đủ.
- H02: `GIỮ_THEO_CỜ` theo ưu tiên cờ điều kiện; cờ thiếu vẫn là vấn đề thứ cấp được giữ nguyên.
- H03: `ĐÃ_ĐỐI_CHIẾU`, vì kết quả không xác nhận đã xác định.
- H04: `GIỮ_THEO_CỜ`, vì cờ điều kiện đã thay đổi. Cờ kết quả xác nhận không thay thế được cờ điều kiện.

Có 4 thẻ và 5 quan sát. Phân bố nhóm chính: giữ theo cờ 2, giữ vì chứng cứ 1, đã đối chiếu 1. Không cộng các số này với vòng G01–G08.

</details>

### Bài 2. Nhận xét một kết luận quản trị

Dữ kiện độc lập để đánh giá nhận xét: một vòng giả lập có 8 thẻ và 10 quan sát; phân bố nhóm chính là 3 đã đối chiếu, 3 giữ theo cờ, 2 giữ chứng cứ. Phân bố cờ kết quả là 2 xác nhận, 2 không xác nhận, 4 chưa biết. Trong đó G02 là thẻ đã đối chiếu có kết quả không xác nhận. Các con số này được cấp sẵn, không yêu cầu xem lại bảng thẻ của sản phẩm mẫu.

Một người học viết: “Bộ mẫu có 10 lượt, 2 lượt thành công nên có thể kết luận phần còn lại đều không hợp lệ.” Hãy chỉ ra ít nhất ba lỗi mà không bổ sung thông tin ngoài bộ mẫu. Yêu cầu đầu ra: liệt kê ít nhất ba lỗi kèm lý do và viết lại kết luận trong hai câu, ghi rõ hai đơn vị đếm.

<details>
<summary>Đáp án gợi ý bài 2</summary>

Có 10 quan sát nhưng chỉ 8 lượt mô phỏng. Hai thẻ có cờ kết quả xác nhận không đại diện cho toàn bộ trạng thái đối chứng. Có 4 thẻ kết quả chưa biết nên không được đổi thành không hợp lệ. G02 có kết quả không xác nhận nhưng đã đối chiếu được. Cuối cùng, dữ kiện giả lập không cho phép kết luận quyền thật hoặc sai phạm thực tế.

Kết luận sửa: “Vòng học tập có 8 thẻ và 10 quan sát; có 3 thẻ đã đối chiếu, 3 thẻ giữ theo cờ và 2 thẻ giữ chứng cứ. Hai thẻ có cờ kết quả xác nhận thuộc một chiều phân bố khác, không đủ để đánh giá quyền thật hoặc gọi các thẻ còn lại là không hợp lệ.”

</details>

### Bài 3. Xử lý đầu vào chưa hợp lệ mà không che mẫu số

Một vòng học tập riêng gồm bốn thẻ sau. Dấu “không được cấp” là trường thiếu, còn giá trị `CHỜ` không thuộc miền cờ điều kiện của bài. Số quan sát đều đã được giảng viên xác định; không tìm dữ kiện ngoài bảng và không sửa cờ.

| Thẻ | Nhãn niêm kín | Số quan sát | Điều kiện giả lập | Chứng cứ | Kết quả giả lập |
|---|---|---:|---|---|---|
| J01 | K-A | 1 | ĐẠT | ĐỦ | XÁC_NHẬN |
| J02 | K-B | 1 | CHỜ | ĐỦ | KHÔNG_XÁC_NHẬN |
| J03 | K-C | 2 | ĐẠT | không được cấp | CHƯA_BIẾT |
| J04 | K-A | 1 | ĐẠT | THIẾU | CHƯA_BIẾT |

Yêu cầu đầu ra: phân loại từng thẻ hoặc ghi rõ lý do chưa phân loại; lập bảng số thẻ và tỷ lệ cho ba nhóm chính cùng nhóm chưa phân loại trên mẫu số toàn vòng; nêu tổng số quan sát. Giải thích vì sao không đổi “không được cấp” thành cờ `THIẾU`.

<details>
<summary>Đáp án gợi ý bài 3</summary>

- J01 đã đối chiếu vì đủ ba điều kiện; J04 giữ chứng cứ vì cờ chứng cứ thiếu và kết quả chưa biết.
- J02 chưa phân loại vì cờ điều kiện ngoài miền; J03 chưa phân loại vì thiếu trường chứng cứ. Chưa phân loại là trạng thái xử lý đầu vào, không phải nhóm kết luận thứ tư của thẻ hợp lệ.

| Nhóm báo cáo | Số thẻ | Tỷ lệ trên toàn vòng |
|---|---:|---:|
| Đã đối chiếu | 1 | 1/4 = 25% |
| Giữ theo cờ | 0 | 0/4 = 0% |
| Giữ chứng cứ | 1 | 1/4 = 25% |
| Chưa phân loại do dữ kiện chưa hợp lệ | 2 | 2/4 = 50% |
| Tổng | 4 | 100% |

Có 5 quan sát, độc lập với 4 thẻ. Không chuyển trường thiếu của J03 thành cờ `THIẾU`: cờ đó là một đánh giá đã được cấp, còn ô trống chưa có đánh giá. Tự thay thế sẽ biến dữ kiện chưa hợp lệ thành một kết luận mà giảng viên chưa cung cấp.

</details>

### Bài 4. Tổng hợp hai phiên bản mà không viết lại quá khứ

Đây là bộ thẻ hư cấu riêng. Vòng L-v1 có đầu vào đầy đủ:

| Thẻ | Nhãn niêm kín | Số quan sát | Điều kiện giả lập | Chứng cứ | Kết quả giả lập |
|---|---|---:|---|---|---|
| L01 | K-A | 2 | ĐẠT | ĐỦ | XÁC_NHẬN |
| L02 | K-B | 1 | ĐẠT | THIẾU | CHƯA_BIẾT |
| L03 | K-C | 1 | CHƯA_CÓ | ĐỦ | CHƯA_BIẾT |

Giảng viên cấp vòng L-v2 là một bản đối chiếu mới của **cùng ba thẻ**, không phải ba lượt mới: L02 đổi chứng cứ thành `ĐỦ` và kết quả thành `KHÔNG_XÁC_NHẬN`; L03 đổi điều kiện thành `ĐÃ_THAY_ĐỔI`. Mọi trường khác giữ nguyên. Không có dữ liệu thực hoặc ánh xạ hành vi phía sau các mã.

Yêu cầu đầu ra: lập bảng ba nhóm chính, số thẻ và số quan sát cho từng vòng; giải thích sự dịch chuyển của L02 và việc L03 vẫn giữ theo cờ; viết ba tiêu chí Given–When–Then cho mô hình báo cáo phiên bản. Không cộng hai vòng thành sáu lượt và không thay kết luận L-v1 bằng kết luận L-v2.

<details>
<summary>Đáp án gợi ý bài 4</summary>

| Vòng | Đã đối chiếu | Giữ theo cờ | Giữ chứng cứ | Số thẻ | Số quan sát |
|---|---:|---:|---:|---:|---:|
| L-v1 | 1 | 1 | 1 | 3 | 4 |
| L-v2 | 2 | 1 | 0 | 3 | 4 |

L01 đã đối chiếu trong cả hai vòng. L02 chuyển từ giữ chứng cứ sang đã đối chiếu ở L-v2 vì chứng cứ đủ và kết quả đã xác định; kết quả không xác nhận không ngăn việc đối chiếu. L03 vẫn giữ theo cờ: cả `CHƯA_CÓ` lẫn `ĐÃ_THAY_ĐỔI` đều không phải `ĐẠT`; không diễn giải sự đổi cờ thành tiến bộ về quyền thật.

1. **Given** hai vòng của cùng ba thẻ, **When** lập số tổng hợp, **Then** mỗi dòng ghi rõ phiên bản, 3 thẻ và 4 quan sát; không có tổng 6 lượt. Đây là hai ảnh chụp học tập của cùng phạm vi, không phải hai tập lượt độc lập.
2. **Given** L02 thiếu chứng cứ ở L-v1 và đủ ở L-v2, **When** so sánh kết luận, **Then** giữ cả hai kết luận theo vòng và nêu lý do thay đổi. Cách này không biến trạng thái mới thành dữ kiện của quá khứ.
3. **Given** L03 có cờ điều kiện thay đổi ở L-v2, **When** phân loại, **Then** vẫn giữ theo cờ và giữ nguyên các cờ khác. Chất lượng chứng cứ đủ không thay thế cờ điều kiện đã được cấp.

Sản phẩm chỉ là hai bảng số học tập và tiêu chí chấp nhận mô hình; không phải yêu cầu cung cấp hồ sơ, quyết định quyền hoặc hành động trên hệ thống.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tám thẻ có thể có mười quan sát mà không mâu thuẫn?
2. Vì sao G02 và G04 không thuộc cùng nhóm chính?
3. Có được dùng số quan sát để ghi đè cờ chất lượng chứng cứ không?
4. Nếu không có thẻ nào trong vòng học tập thì nên diễn giải tỷ lệ thế nào?
5. Một cờ `ĐẠT` có cho phép người học thực hiện một hoạt động trên hồ sơ thật không?

<details>
<summary>Gợi ý trả lời</summary>

1. Đơn vị thẻ và đơn vị quan sát khác nhau; một thẻ có thể được giảng viên gán nhiều quan sát.
2. G02 có điều kiện đạt, chứng cứ đủ và kết quả xác định; G04 có điều kiện không đạt nên giữ theo cờ.
3. Không. Số lượng và chất lượng là hai đầu vào riêng, đều đã được giảng viên cấp.
4. Ghi không có mẫu; không suy ra 0% hoặc 100% đạt từ mẫu số bằng không.
5. Không. Cờ chỉ phục vụ phân loại trên bộ thẻ hư cấu, không tạo quyền hoặc căn cứ thực hiện bên ngoài bài học.

</details>

## Checklist nghiệm thu mô hình học tập

- [ ] Tất cả đầu vào đều là thẻ hư cấu có sẵn, không có hồ sơ hay nhật ký thật.
- [ ] Nhãn K-A/K-B/K-C được giữ niêm kín, không có ánh xạ sang hành vi hoặc giao diện.
- [ ] Cờ điều kiện được dùng nguyên trạng từ giảng viên, không tự xác minh hoặc sửa cờ.
- [ ] Số thẻ, số quan sát và kết luận đối chứng được trình bày như ba khái niệm riêng.
- [ ] Quy tắc ưu tiên giúp mỗi thẻ hợp lệ chỉ có một nhóm chính.
- [ ] Thẻ thiếu trường hoặc có cờ ngoài miền được ghi riêng là chưa phân loại, không tự gán giá trị mặc định.
- [ ] Mỗi tỷ lệ ghi rõ mẫu số và cách xử lý trường hợp không có mẫu.
- [ ] Thiếu, mâu thuẫn và chưa biết không bị xóa hoặc đổi thành giá trị thuận tiện.
- [ ] Thay đổi phiên bản không làm mất dữ kiện và kết luận trước đó.
- [ ] Trạng thái lịch hẹn, lượt khám, chỉ định, kết quả và tài chính không thay thế nhau.
- [ ] Kết luận chỉ nói về chất lượng đối chứng giả lập, không xác định quyền, nghĩa vụ hoặc sai phạm thực tế.

## Tổng kết

**Tóm lại:** Giám sát cấp quản trị cần một mô hình đếm rõ ràng, điều kiện đầu vào do bên có trách nhiệm xác định và khả năng nói chính xác phần nào chưa kết luận được. Trong bài học, người học chứng minh điều đó bằng nhãn niêm kín, cờ được cấp sẵn và số tổng hợp, không bằng việc tiếp cận hoặc cung cấp nội dung hồ sơ.

## Tài liệu tham khảo

1. [HL7 FHIR R4 v4.0.1: AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu mục đích nhật ký an ninh, khả năng nhiều bên ghi nhận cùng sự kiện và yêu cầu bảo vệ tính toàn vẹn; các khái niệm này hỗ trợ phân biệt lượt với quan sát trong bài.
2. [HL7 FHIR R4 v4.0.1: Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html). Tra cứu ngữ cảnh tạo hoặc thay đổi phiên bản tài nguyên và ranh giới với AuditEvent; bài dùng để giải thích vì sao phiên bản mới không xóa ý nghĩa của phiên bản trước.
3. [NIST SP 800-92 (2006): Guide to Computer Security Log Management](https://www.nist.gov/publications/guide-computer-security-log-management). Tra cứu nhu cầu và quy trình quản trị nhật ký ở cấp tổ chức; bài chỉ vận dụng góc nhìn quản trị, không chuyển thành hướng dẫn thao tác nhật ký thực.

Các nguồn trên được dùng cho nền khái niệm. Nhãn niêm kín, cờ, bảng quyết định và bộ số trong bài là thiết kế học tập hư cấu, không phải dữ liệu hoặc mã chuẩn; tài liệu không xác lập quyền, nghĩa vụ pháp lý, kết luận tài chính hay hướng dẫn chuyên môn lâm sàng.
