# Đơn thuốc cấp thiếu, số lượng chưa giao và chênh lệch tồn

> **Trọng tâm bài học:** Đọc một báo cáo giấy bằng cách kiểm tra phạm vi, phiên bản, danh tính nhãn và số đếm, thay vì chỉ nhìn một tổng ròng. **Nguyên tắc cốt lõi:** Chỉ kết luận khi bằng chứng đủ rõ; ghi riêng mã không khớp và giữ căn cứ của từng bản báo cáo để người khác có thể kiểm tra lại.

## Mục tiêu học tập

- Phân biệt nhãn chưa thấy, nhãn ngoài đối chiếu, sai khung và phần chưa thể xác nhận trên cặp bản giấy giả lập.
- Kiểm tra phạm vi, định danh phiên bản và tính đọc được trước khi kết luận về số nhãn hư cấu.
- Tính số nhãn theo danh tính và chênh lệch ròng, đồng thời chỉ ra trường hợp tổng khớp nhưng mã không khớp.
- Lập một bản báo cáo giấy có căn cứ, phiếu khác biệt, trạng thái rà soát và giới hạn kết luận rõ ràng.
- Mô tả quan hệ kế thừa giữa hai bản báo cáo mà không viết đè hoặc cộng gộp những lần đọc của cùng bộ giấy.

---

> **RANH GIỚI BẮT BUỘC CỦA BÀI HỌC**
>
> Nhan đề trên chỉ là nhãn ngữ cảnh của chương Báo cáo vận hành. Phân hệ được nhắc trong nhan đề được giữ hoàn toàn như một hộp kín, không được mô tả hay suy diễn trong bài.
>
> **Tất cả số đếm trong ví dụ, bảng và bài tập dưới đây chỉ đếm các nhãn văn phòng phẩm hư cấu, bất động, được vẽ trên những bản chụp tĩnh của tờ giấy giả lập. Chúng không phải sản phẩm, không biểu diễn thuốc hoặc lượng thuốc, và không được ánh xạ sang bất kỳ đối tượng hay hoạt động thực tế nào.** Một nhãn là một hình có mã để đọc trên giấy, không đại diện cho vật có thể sử dụng hoặc dịch chuyển.
>
> Bài học chỉ phân tích sự đầy đủ của bằng chứng trên giấy, sự nhất quán của báo cáo và quan hệ giữa các phiên bản giấy. Không dùng dữ liệu cá nhân, không mở các thao tác bên trong hộp kín, không đưa ra quyết định chuyên môn hay hướng dẫn triển khai hệ thống. Mọi “điểm giấy” chỉ là dấu chú giải hư cấu, hoàn toàn không thể quy đổi thành tiền, quyền lợi, vật phẩm hoặc hành động ngoài bài học.

---

## Bối cảnh và phạm vi

Trong phạm vi BUSINESS_DOMAIN_HEALTHCARE, một báo cáo vận hành cần nói rõ điều đã quan sát, điều chưa đủ bằng chứng và phiên bản nào đang được đọc. Bài này rèn cách đọc báo cáo thông qua mô hình giấy an toàn, tách biệt hoàn toàn với hoạt động thực tế trong nhan đề.

Người học cần phân biệt được:

- Một nhãn có trong tờ đối chiếu nhưng không thấy trong bản chụp tĩnh đang xét.
- Một nhãn xuất hiện trong bản chụp nhưng không có trong tờ đối chiếu cùng phạm vi.
- Chênh lệch tổng số nhãn với sai khác về danh tính nhãn.
- Một số đếm hợp lệ với một kết luận chưa thể xác nhận vì giấy tham chiếu không tương thích.
- Một bản giấy mới có quan hệ kế thừa rõ ràng với việc âm thầm viết đè lên bản cũ.

Kiến thức BA nền tảng đã có trong BUSINESS_ANALYSIS nên bài không nhắc lại cách thu thập yêu cầu hay mô hình hóa tổng quát. Các khái niệm hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả chuyên môn vẫn là những khái niệm riêng biệt của module; không khái niệm nào được lấy làm đối tượng đếm hoặc nguồn dữ liệu của bài này.

## Tờ giấy được phép sử dụng

Mô hình chỉ có những thành phần sau:

| Thành phần | Ý nghĩa trong bài | Giới hạn |
|---|---|---|
| Tờ đối chiếu `D-A` | Bản giấy ghi tập nhãn văn phòng phẩm hư cấu dùng làm chuẩn cho bài tập | Không phải yêu cầu thực hiện công việc ngoài giấy |
| Bản chụp `S-A` | Bản chụp tĩnh của một tờ giấy chứa các hình nhãn hư cấu | Chỉ cho biết hình nào đọc được trên tờ đó |
| Khung X, Y, Z | Các vùng vẽ hình trên giấy | Không phải địa điểm hay bộ phận thực tế |
| Mã `VP-A`, `VP-B`… | Danh tính riêng của từng hình nhãn hư cấu | Không phải tên hàng, tên thuốc, mã người hay mã nghiệp vụ thực |
| Phiếu khác biệt `K-A` | Tờ giấy ghi nhận sự không khớp giữa hai bản đã chọn | Không tự cho phép thay đổi bất cứ đối tượng thực nào |
| Bản báo cáo `BC-A` | Tờ giấy tổng hợp kết quả đọc và trạng thái kiểm tra | Chỉ có giá trị trong tình huống giả lập |

Một hình nhãn có mã riêng không phải một loại văn phòng phẩm. Vì thế đếm nhãn trong bài là đếm các mã hình khác nhau được trình bày trên giấy, không phải đếm đồ dùng. Không có phép chuyển đổi từ kết quả đếm sang bất cứ đại lượng thực nào.

### Phạm vi so sánh phải được viết ngay trên giấy

Trước khi đối chiếu, ghi rõ tên tờ đối chiếu, tên bản chụp tĩnh, phiên bản của từng bản, các khung được bao gồm và quy ước đọc mã. Chỉ so hai bản đã được xác nhận là cùng phạm vi bài tập.

Nếu một tờ chỉ có khung X trong khi tờ kia có cả X, Y và Z, chưa được kết luận “không thấy nhãn” cho các khung còn lại. Sự khác nhau về phạm vi giấy phải được giải quyết trên phiếu giải thích trước. Đó là thiếu bằng chứng đối chiếu, chưa phải sai khác đã xác nhận.

## Từ vựng báo cáo giấy

Để tránh đọc nhan đề theo nghĩa hành động, dùng các tên trung tính sau trong toàn bộ phần thực hành:

| Thuật ngữ | Định nghĩa chính xác |
|---|---|
| Nhãn đối chiếu | Mã nhãn có trên tờ `D-A` thuộc phạm vi đã chọn |
| Nhãn quan sát | Mã nhãn đọc rõ trên bản chụp `S-A` thuộc cùng phạm vi |
| Nhãn trùng khớp | Mã có ở cả hai bản và cùng khung |
| Nhãn chưa thấy trên giấy | Mã có ở tờ đối chiếu nhưng không đọc thấy trong bản chụp đang xét |
| Nhãn ngoài đối chiếu | Mã đọc thấy trong bản chụp nhưng không có trên tờ đối chiếu đang xét |
| Sai khung | Cùng mã được đọc rõ ở hai bản nhưng nằm trong hai khung khác nhau |
| Chưa thể xác nhận | Có trở ngại về phạm vi, tính đọc được, mã lặp hoặc phiên bản giấy |
| Chênh lệch ròng | Số nhãn quan sát trừ số nhãn đối chiếu, sau khi điều kiện đếm đã hợp lệ |

“Chưa thấy trên giấy” chỉ mô tả bằng chứng của bản chụp tĩnh. Cụm này không khẳng định điều gì đã xảy ra bên ngoài giấy. “Ngoài đối chiếu” cũng chưa đủ để nói bản nào sai; có thể người đọc đã chọn nhầm bản đối chiếu.

Không lấy những từ trong nhan đề để đặt tên hành động ở các cột kết quả. Tờ báo cáo phải dùng đúng từ vựng giấy đã định nghĩa và kèm ranh giới của bài học.

## Điều kiện trước khi đếm

### Cùng phạm vi và đọc được

Người đọc xác nhận các khung có mặt trên cả hai bản, mã nhãn rõ ràng và phần rìa giấy không làm mất thông tin. Một chỗ mờ được đánh dấu “chưa đọc được”; không được ghi thành không có nhãn.

### Không có mã lặp chưa giải thích

Nếu mã `VP-C` xuất hiện lặp trên cùng một bản, chưa biết đó là hình bị chép lặp hay sai cách đánh mã. Không tự đếm mỗi hình thành một nhãn mới và cũng không tự bỏ một hình đi. Ghi trở ngại vào phiếu khác biệt, để trạng thái “chưa thể xác nhận” cho phần bị ảnh hưởng.

Chỉ khi danh tính từng nhãn đã rõ, mới dùng các công thức đếm nhãn phân biệt trong bài. Một công thức đúng không sửa được giấy đầu vào chưa đủ điều kiện.

### Không trộn phiên bản

Tên bản giấy đi cùng phiên bản là một cặp không tách rời. Không lấy khung X từ bản cũ và khung Y từ bản mới để tạo ra một tổng có vẻ đầy đủ. Nếu cần một bản tổng hợp mới, bản đó phải tự ghi rõ các nguồn và giới hạn của nó, được rà soát như một phiên bản riêng.

## Cách đọc số đếm mà không che mất sai khác

Các phép tính dưới đây chỉ áp dụng khi mã rõ, không lặp và mỗi nhãn chỉ thuộc một khung trên mỗi bản.

- **Số nhãn đối chiếu**: đếm các mã nhãn khác nhau trên tờ đối chiếu đã chọn.
- **Số nhãn quan sát**: đếm các mã nhãn khác nhau trên bản chụp tĩnh đã chọn.
- **Số nhãn chưa thấy**: đếm các mã thuộc tập đối chiếu nhưng không thuộc tập quan sát.
- **Số nhãn ngoài đối chiếu**: đếm các mã thuộc tập quan sát nhưng không thuộc tập đối chiếu.

Khi chỉ xét danh tính nhãn trên toàn phạm vi:

**Chênh lệch ròng = số nhãn quan sát − số nhãn đối chiếu.**

**Chênh lệch ròng = số nhãn ngoài đối chiếu − số nhãn chưa thấy.**

Quan hệ này giúp kiểm tra phép đếm, nhưng không cho biết các nhãn có đúng khung hay không. Nếu một nhãn đổi vị trí trên hình vẽ giữa hai bản, tổng số nhãn toàn giấy vẫn có thể khớp. Báo cáo cần kiểm tra thêm cặp **mã nhãn + khung**, rồi ghi “sai khung” riêng, không biến nó thành hai nhãn độc lập.

### Vì sao tổng khớp chưa đủ?

Một nhãn ngoài đối chiếu có thể bù về mặt số học cho một nhãn chưa thấy. Khi đó chênh lệch ròng bằng không nhưng danh tính vẫn không khớp. Vì vậy một báo cáo hữu ích phải đặt cạnh nhau kết quả ròng và danh sách mã có sai khác.

Không cộng tổng theo khung vào tổng toàn giấy một lần nữa. Dòng tổng là cách nhìn tổng hợp của cùng những nhãn đó, không phải một tập nhãn bổ sung.

### Sơ đồ đọc và rà soát bằng chứng giấy

```mermaid
flowchart TD
    A["Chọn tờ đối chiếu và bản chụp cố định"] --> B["Đối chiếu phạm vi và định danh phiên bản"]
    B --> C{"Cùng phạm vi, rõ phiên bản và mã không vướng mắc?"}
    C -->|Chưa đủ| D["Ghi phần chưa thể xác nhận và căn cứ còn thiếu"]
    C -->|Đủ| E["So danh tính nhãn trên toàn giấy"]
    E --> F["Kiểm tra cặp mã nhãn và khung"]
    F --> G["Ghi mã không khớp cùng phép kiểm số ròng"]
    G --> H["Lập bản báo cáo gắn đúng cặp bản nguồn"]
    D --> H
    H --> I["Người rà giấy kiểm tra kết luận và giới hạn"]
    I --> J["Người xác nhận chấp nhận đúng phiên bản báo cáo"]
```

Sơ đồ chỉ mô tả cách đọc các tờ giấy hư cấu. Nhánh chưa đủ bằng chứng vẫn cho phép viết một báo cáo có giới hạn, nhưng không cho phép điền số khẳng định vào phần chưa thể xác nhận. Nếu chưa xác nhận được cặp bản cùng phạm vi ở bước đầu, cũng đi theo nhánh thiếu bằng chứng, không bắt đầu phép so danh tính.

## Sản phẩm mẫu: ca giấy giả lập tự chứa

> **Nhắc lại:** mọi mã và số đếm của ca này chỉ là các nhãn văn phòng phẩm hư cấu bất động trên giấy. Không có dữ liệu hay đại lượng nào của hộp kín được dùng trong ca.

Hai bản giấy có tên `D-A` và `S-A`, cùng phạm vi các khung X, Y, Z. Các mã đọc rõ, không có mã lặp. Người rà giấy xác nhận cặp bản này được phép so sánh cho đúng bài tập này.

### Tờ đối chiếu `D-A`

| Khung trên giấy | Các mã nhãn hình vẽ | Số nhãn hư cấu |
|---|---|---:|
| X | `VP-A`, `VP-B`, `VP-C`, `VP-D` | 4 |
| Y | `VP-E`, `VP-F`, `VP-G` | 3 |
| Z | `VP-H`, `VP-I` | 2 |
| Toàn giấy | Hợp các mã trong các khung trên | 9 |

### Bản chụp tĩnh `S-A`

| Khung trên giấy | Các mã nhãn hình vẽ đọc được | Số nhãn hư cấu |
|---|---|---:|
| X | `VP-A`, `VP-B`, `VP-D` | 3 |
| Y | `VP-E`, `VP-F`, `VP-G` | 3 |
| Z | `VP-H`, `VP-J` | 2 |
| Toàn giấy | Hợp các mã trong các khung trên | 8 |

### Đọc theo từng khung

| Khung | Nhãn đối chiếu | Nhãn quan sát | Nhãn chưa thấy | Nhãn ngoài đối chiếu | Chênh lệch ròng nhãn |
|---|---:|---:|---|---|---:|
| X | 4 | 3 | `VP-C` | Không có | −1 |
| Y | 3 | 3 | Không có | Không có | 0 |
| Z | 2 | 2 | `VP-I` | `VP-J` | 0 |
| Toàn giấy | 9 | 8 | `VP-C`, `VP-I` | `VP-J` | −1 |

Khung Z minh họa trường hợp tổng khớp nhưng mã không khớp. Nếu người đọc chỉ nhìn cột chênh lệch ròng, sai khác ở khung này sẽ bị che khuất. Khung Y mới là khung khớp cả danh tính lẫn số nhãn theo bằng chứng đã cho.

Trên toàn giấy, các nhãn cùng có mặt là `VP-A`, `VP-B`, `VP-D`, `VP-E`, `VP-F`, `VP-G`, `VP-H`. Có **7 nhãn cùng có mặt**, **2 nhãn chưa thấy** và **1 nhãn ngoài đối chiếu**. Không có nhãn sai khung trong ca này.

Tự kiểm phép đếm nhãn:

- Nhãn đối chiếu: 7 nhãn cùng có mặt + 2 nhãn chưa thấy = 9 nhãn.
- Nhãn quan sát: 7 nhãn cùng có mặt + 1 nhãn ngoài đối chiếu = 8 nhãn.
- Chênh lệch ròng: 8 − 9 = −1 nhãn, cũng bằng 1 − 2 = −1 nhãn.

Không viết “chỉ còn một sai khác” từ giá trị ròng âm một. Báo cáo phải giữ rõ những mã chưa thấy và mã ngoài đối chiếu. Cũng không cộng trị tuyệt đối của từng dòng rồi gọi đó là số nhãn mới.

### Kết luận giấy phù hợp

> Đối chiếu `S-A` với `D-A` trong các khung X, Y, Z cho thấy bản chụp tĩnh có 8 nhãn văn phòng phẩm hư cấu so với 9 nhãn trên tờ đối chiếu. Chưa thấy `VP-C`, `VP-I`; thấy `VP-J` ngoài đối chiếu. Chênh lệch ròng là −1 nhãn. Khung Z khớp số nhãn nhưng không khớp danh tính. Kết luận chỉ áp dụng cho cặp bản giấy này và không xác nhận điều gì ngoài mô hình giấy.

Một kết luận không phù hợp sẽ suy ra nguyên nhân bên ngoài giấy, đánh giá một con người hay đề nghị tác động vào hộp kín. Dữ kiện của ca không cho phép những điều đó.

### Bộ giấy đầu ra hoàn chỉnh

Trong ca này, `D-A` và `S-A` là định danh của hai bản giấy cố định đã chọn; không có bản khác cùng tên. `BC-A` là bản báo cáo riêng cho cặp đó. Các thông tin bên dưới chỉ hoàn thiện cách trình bày kết quả đã tính, không thêm một tập nhãn mới.

| Trường trên `BC-A` | Nội dung đã điền |
|---|---|
| Phạm vi và căn cứ | `D-A` đối chiếu `S-A`, bao gồm X, Y, Z; mọi mã rõ, không lặp, cặp bản tương thích |
| Số đếm theo danh tính | Đối chiếu 9 nhãn; quan sát 8 nhãn; cùng có mặt 7 nhãn văn phòng phẩm hư cấu |
| Danh sách chưa thấy | `VP-C` ở X; `VP-I` ở Z |
| Danh sách ngoài đối chiếu | `VP-J` ở Z |
| Kiểm tra khung | Không có mã cùng có mặt nào sai khung; Z chỉ khớp số đếm, không khớp danh tính |
| Kiểm tra ròng | 8 − 9 = −1 nhãn; đồng thời 1 − 2 = −1 nhãn |
| Phiếu khác biệt đi kèm | `K-A`, ghi rõ ba mã `VP-C`, `VP-I`, `VP-J` và khung tương ứng |
| Rà soát giả lập | Người đọc ghi nhận; người rà kiểm lại tập mã và phép tính; người xác nhận chấp nhận `BC-A` cho đúng cặp giấy này |
| Giới hạn | Chỉ mô tả bản giấy; không xác định nguyên nhân hay hệ quả bên ngoài giấy |

Phiếu `K-A` ghi: “Căn cứ `D-A` và `S-A` trong X, Y, Z; chưa thấy `VP-C` tại X và `VP-I` tại Z; `VP-J` tại Z ngoài đối chiếu; đã được rà giấy, còn nguyên các sai khác quan sát; dùng trong `BC-A`”. Trạng thái rà soát không xóa danh sách khác biệt và không khẳng định hai bản nguồn đã trở nên giống nhau.

**Bốn điểm phân tích thiết kế:**

1. **Khóa cặp bản trước khi tính:** gắn định danh bản cố định và phạm vi vào đầu báo cáo để kết quả không bị hiểu là đúng cho mọi tờ cùng nhan đề.
2. **Giữ danh tính bên cạnh số ròng:** danh sách mã giải thích vì sao khung Z có chênh lệch bằng không mà vẫn không khớp; số ròng không thay thế bằng chứng này.
3. **Tách sai khung khỏi khác danh tính:** một nhãn cùng có mặt nhưng sai khung vẫn chỉ là cùng một danh tính. Hai phép kiểm trả lời hai câu hỏi khác nhau.
4. **Tách rà soát khỏi tình trạng khớp:** báo cáo có thể đã được rà đúng dù vẫn ghi nhận sai khác. Nếu dùng chung một ô “đã xử lý”, người đọc có thể nhầm việc kiểm tra giấy với việc làm thay đổi nguồn.

**Tiêu chí chấp nhận của bộ giấy:**

| Giả sử | Khi | Thì |
|---|---|---|
| Cặp `D-A`, `S-A` rõ mã, cùng phạm vi | Người đọc lập `BC-A` | Báo cáo ghi đủ 9, 8, 7 nhãn ở các vai trò tương ứng và giữ danh sách mã khác biệt |
| Khung Z có hai nhãn trên mỗi bản nhưng một mã khác nhau | Người rà kiểm tra kết luận | Không chấp nhận câu “Z hoàn toàn khớp”; phải nêu `VP-I` chưa thấy và `VP-J` ngoài đối chiếu |
| `K-A` đã được rà giấy | Người xác nhận đọc `BC-A` | Giữ nguyên các mã sai khác; không diễn giải trạng thái rà soát thành sự trùng khớp của bản nguồn |
| Trong một nhánh độc lập, phần Z của `S-A` bị mờ | Người đọc lập báo cáo cho nhánh đó | Ghi Z và kết luận toàn giấy là chưa thể xác nhận; chỉ trình bày kết quả của X, Y với giới hạn rõ ràng, không dùng 8 hoặc −1 làm kết luận toàn giấy |

Nhánh Z bị mờ là **tình huống thay thế độc lập**, không cộng vào ca chính và không làm thay đổi `BC-A` đã lập cho dữ kiện rõ. Nếu về sau có bản chụp rõ hơn, bản báo cáo kế tiếp phải nêu nguồn mới và quan hệ với báo cáo của nhánh mờ; không âm thầm sửa bản cũ.

## Phiếu khác biệt và quyền trên giấy

Tờ báo cáo không nên gộp mọi việc vào một ô “đã xử lý”. Cần tách việc quan sát được sai khác, việc hiểu được nguồn gốc của bản giấy và việc chấp nhận bản báo cáo mới.

| Vai trò giả lập | Được làm trong mô hình giấy | Không được tự làm |
|---|---|---|
| Người đọc giấy | Đọc cặp bản đã chọn, ghi mã nhãn và vị trí quan sát | Tự sửa bản nguồn để kết quả khớp |
| Người rà giấy | Đối chiếu lại phạm vi, mã và phép đếm | Dùng kết quả ròng để bỏ qua danh sách mã |
| Người xác nhận bản báo cáo | Xác nhận phiên bản có đủ giải thích và giới hạn | Xác nhận thay cho phần chưa đọc được |

Các tên vai trò trên chỉ là chức danh trong bài tập, không chứa danh tính hay thông tin liên lạc. Mọi quyền được nhắc đều giới hạn trên bộ giấy hư cấu, không phải quyền truy cập bất kỳ phân hệ thật nào.

Một phiếu khác biệt nên có:

- Mã phiếu và nhãn phiên bản giấy.
- Cặp bản giấy được đối chiếu cùng các khung áp dụng.
- Mã nhãn có sai khác và mô tả quan sát đúng theo từ vựng đã định nghĩa.
- Căn cứ trên tờ giấy nào, vị trí nào có thể đọc lại.
- Trạng thái “đã ghi nhận”, “chưa thể xác nhận” hoặc “đã được rà giấy”.
- Vai trò kiểm tra và lời giải thích kết luận.
- Liên hệ với bản báo cáo sử dụng phiếu này.

Phiếu không có ô chỉ dẫn hành động ngoài giấy. Đánh dấu “đã được rà giấy” có nghĩa là kết quả đọc đã được kiểm tra, không có nghĩa một hoạt động thực tế đã xảy ra.

## Quan hệ phiên bản giấy có lưu vết

Giả sử `BC-A` đã được xác nhận cho cặp `D-A` và `S-A`. Sau đó xuất hiện bản chụp giấy `S-B` với một phần hình vẽ đọc rõ hơn. Không được dùng `S-B` để sửa thẳng các con số trong `BC-A` rồi tiếp tục gọi đó là bản cũ.

Luồng phòng ngừa nhầm lẫn trên giấy:

**Giữ nguyên `BC-A` → ghi lý do xuất hiện `S-B` → kiểm tra phạm vi `S-B` → lập `BC-B` → rà giấy → ghi rõ `BC-B` thay thế `BC-A` trong phạm vi nào.**

| Nội dung cần giữ | Cách thể hiện trên giấy |
|---|---|
| Căn cứ của bản cũ | `BC-A` vẫn chỉ rõ `D-A` và `S-A` |
| Căn cứ của bản mới | `BC-B` chỉ rõ bản đối chiếu và bản chụp thực sự được dùng |
| Lý do khác nhau | Nêu phần bằng chứng trên giấy được làm rõ, không đoán nguyên nhân ngoài giấy |
| Phần bị ảnh hưởng | Nêu khung và mã nhãn liên quan |
| Kết luận mới | Ghi rõ đã xác nhận hay còn giới hạn |
| Quan hệ kế thừa | Bản mới nhắc bản trước; bản trước được chú giải là đã có bản kế tiếp |

Không cộng số nhãn của `BC-A` với số nhãn của `BC-B`. Chúng là những lần đọc của các bản giấy khác nhau, không phải các tập nhãn độc lập cần gộp. Bản cũ có thể vẫn đúng với bằng chứng cũ, dù không còn là bản đang được dùng để trình bày kết luận hiện tại.

“Điểm giấy” nếu người học ghi ở lề chỉ giúp chú ý đến một lời giải thích. Điểm giấy không phải chỉ tiêu thành tích, không có thang quy đổi, không cộng vào số nhãn, không tạo quyền ưu tiên và không làm thay đổi trạng thái xác nhận.

## Những ngoại lệ không được ép thành con số

| Điều thấy trên giấy | Cách ghi báo cáo phù hợp | Điều cần tránh |
|---|---|---|
| Một khung bị che hoặc mờ | Phần khung đó chưa thể xác nhận; giới hạn tổng nếu cần | Ghi số nhãn bằng không |
| Không biết bản đối chiếu nào được chấp nhận | Tạm dừng kết luận so sánh, nêu thiếu căn cứ chọn bản | Chọn bản làm kết quả đẹp hơn |
| Cùng mã xuất hiện lặp | Ghi vướng mắc danh tính nhãn | Tự coi là nhãn mới hoặc tự bỏ hình |
| Cùng mã ở khung khác | Ghi sai khung, giữ nguyên danh tính nhãn | Đếm thành các nhãn khác nhau |
| Một bản có thêm khung | Nêu khác biệt phạm vi trước khi so | So tổng của các phạm vi khác nhau |
| Tổng số nhãn khớp, mã không khớp | Giữ cả danh sách chưa thấy và ngoài đối chiếu | Kết luận hoàn toàn khớp |
| Có bản giấy mới | Lập quan hệ kế thừa và rà lại phần bị ảnh hưởng | Viết đè để mất căn cứ cũ |

Một báo cáo đáng tin có thể ghi “chưa thể xác nhận”. Việc giữ nguyên sự chưa rõ giúp người đọc sau không nhầm một giả định thành bằng chứng đã kiểm tra.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả trên giấy | Cách sửa cụ thể |
|---|---|---|
| Kết luận “khớp” chỉ vì số ròng bằng không | Chỉ so tổng, làm mất nhãn chưa thấy và ngoài đối chiếu bù nhau về số học | Ghi đồng thời tổng và từng tập mã. Sai: “Z khớp”. Đúng: “Z cùng số nhãn nhưng `VP-I` và `VP-J` không khớp danh tính” |
| Điền không có nhãn vào khung mờ | Nhầm thiếu bằng chứng với bằng chứng không có, khiến tổng trở thành khẳng định sai | Đánh dấu phần mờ là chưa thể xác nhận; giới hạn kết luận vào những khung đọc rõ và không khẳng định tổng toàn giấy |
| So tờ chỉ có X với tờ có X, Y, Z | Bỏ qua phạm vi, khiến hình không được chụp bị coi là nhãn chưa thấy | Ghi đủ phạm vi hai bản; chỉ đối chiếu phần cùng được xác nhận hoặc dừng kết luận khi chưa có căn cứ chọn phạm vi |
| Tự bỏ một hình mang mã lặp rồi tiếp tục tính | Tự giải quyết vướng mắc danh tính mà chưa có bằng chứng, làm kết quả có vẻ hợp lệ | Ghi mã lặp và vị trí vào phiếu; để phần bị ảnh hưởng chưa thể xác nhận, không tự thêm danh tính hay tự xóa hình |
| Đếm một mã sai khung thành hai danh tính khác nhau | Trộn phép so mã toàn giấy với phép so vị trí, thổi phồng số nhãn | So tập mã toàn giấy trước, rồi ghi cặp mã–khung riêng. Mã cùng có mặt chỉ tính một lần theo danh tính |
| Lấy khung từ nhiều phiên bản, sửa thẳng báo cáo cũ hoặc cộng hai báo cáo kế thừa | Không giữ quan hệ bản nguồn–kết luận, khiến người đọc không tái kiểm được kết quả | Mỗi báo cáo nêu đúng cặp bản; bản mới liên kết bản cũ, nêu phần thay thế và lý do; không cộng những lần đọc cùng bộ giấy |

## Bài thực hành

Mỗi bài dưới đây là một bộ giấy độc lập. Mọi mã và phép đếm vẫn chỉ thuộc các hình nhãn văn phòng phẩm hư cấu bất động trên giấy, không có phép quy đổi hoặc áp dụng ra ngoài bài.

### Bài 1. Khung P: phân biệt tổng với danh tính

Tờ đối chiếu có các nhãn hư cấu `VP-K`, `VP-L`, `VP-M` trong khung P. Bản chụp tĩnh cùng phạm vi có `VP-K`, `VP-L`, `VP-N`. Mọi mã đọc rõ và không lặp.

Hãy xác định các nhãn chưa thấy, nhãn ngoài đối chiếu và chênh lệch ròng nhãn. Viết lời kết luận trên giấy đủ để người đọc không nhầm “tổng khớp” với “mã khớp”. Không suy ra nguyên nhân ngoài giấy.

### Bài 2. Phiên bản Q: thiếu căn cứ so sánh

Tờ đối chiếu và bản chụp của khung Q cùng được ghi là một cặp cần so sánh. Tuy nhiên, góc chứa mã phiên bản của bản chụp bị mờ. Người đọc chỉ thấy rõ các hình nhãn trong khung.

Hãy chọn trạng thái kết luận, nêu phần bằng chứng còn thiếu và mô tả cách một bản báo cáo kế tiếp phải liên hệ với bản báo cáo hiện tại nếu có bản chụp rõ hơn. Không đưa ra số đếm khẳng định cho một cặp bản chưa xác nhận tương thích.

### Bài 3. Khung R: danh tính bị lặp

Tờ đối chiếu cố định `D-R` ghi `VP-R1`, `VP-R2` ở khung R. Bản chụp cố định `S-R` cùng phạm vi có một hình đọc rõ `VP-R1` và hai hình cùng đọc là `VP-R2`. Không có thông tin giải thích hai hình cùng mã. Không có khung nào khác.

Hãy viết một phiếu khác biệt ngắn gồm cặp bản nguồn, vị trí vướng mắc, trạng thái và giới hạn của kết luận. Nêu vì sao chưa được đưa ra số nhãn theo danh tính cuối cùng hoặc kết luận chênh lệch ròng. Không tự sửa hoặc bỏ hình trên bản nguồn.

### Bài 4. Bộ giấy T: báo cáo tổng hợp và sai khung

Hai bản cố định `D-T` và `S-T` đã được xác nhận cùng phạm vi X, Y. Mọi mã rõ, không lặp. Tất cả vẫn chỉ là hình nhãn hư cấu trên giấy.

| Bản giấy | Khung X | Khung Y |
|---|---|---|
| `D-T` | `VP-T1`, `VP-T2` | `VP-T3`, `VP-T4` |
| `S-T` | `VP-T1`, `VP-T3` | `VP-T4`, `VP-T5` |

Lập một bản `BC-T` nêu căn cứ, tập mã cùng có mặt, chưa thấy, ngoài đối chiếu, số ròng toàn giấy, mã sai khung và một câu giới hạn. Chọn một tiêu chí Giả sử–Khi–Thì ngăn người đọc kết luận khớp chỉ vì tổng bằng nhau. Không biến sai khung thành một danh tính ngoài đối chiếu trên toàn giấy.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4</summary>

**Bài 1.** Cùng có mặt: `VP-K`, `VP-L`; chưa thấy `VP-M`; ngoài đối chiếu `VP-N`. Hai bản đều có 3 nhãn hư cấu, ròng 3 − 3 = 0, cũng bằng 1 − 1. Kết luận: “Khung P khớp số đếm nhưng chưa thấy `VP-M` và thấy `VP-N` ngoài đối chiếu; kết luận chỉ cho cặp giấy đã chọn”. Nêu cả hai mã vì số ròng đã triệt tiêu sai khác danh tính.

**Bài 2.** Trạng thái là “chưa thể xác nhận” vì không đọc được định danh phiên bản của bản chụp, nên chưa biết cặp nguồn có tương thích. Bản báo cáo hiện tại phải ghi rõ vùng mờ và không khẳng định số đối chiếu. Nếu có bản chụp rõ hơn, lập bản báo cáo kế tiếp, nêu định danh bản chụp mới, căn cứ chọn cặp, liên kết báo cáo cũ và phạm vi kết luận được thay thế. Giữ bản cũ để thấy vì sao trước đó chưa kết luận được, không cộng hai báo cáo.

**Bài 3.** Phiếu phù hợp: “Đối chiếu `D-R` với `S-R`, khung R; trên `S-R` có hai hình cùng mã `VP-R2` chưa được giải thích; chưa thể xác nhận danh tính cho phần bị ảnh hưởng và chưa kết luận tổng/ròng toàn khung; giữ nguyên hai bản”. Có thể mô tả đúng sự lặp nhìn thấy, nhưng không chọn một hình để bỏ hay gán mã mới. Chưa rõ hai hình có quan hệ gì, nên cả đếm từng hình lẫn tự gộp theo mã đều chưa đáp ứng điều kiện đếm nhãn đã đặt ra.

**Bài 4.** `BC-T` ghi nguồn `D-T` và `S-T`, phạm vi X, Y, mã rõ và không lặp. Đối chiếu 4 nhãn, quan sát 4 nhãn; cùng có mặt `VP-T1`, `VP-T3`, `VP-T4`, tức 3 nhãn; chưa thấy `VP-T2`; ngoài đối chiếu `VP-T5`. Ròng 4 − 4 = 0, cũng bằng 1 − 1. `VP-T3` sai khung vì ở Y trên `D-T` nhưng ở X trên `S-T`; mã đó vẫn thuộc tập cùng có mặt toàn giấy. Giới hạn: “Chỉ mô tả hai bản giấy này, chưa xác định điều gì bên ngoài giấy”. Tiêu chí: “Giả sử tổng hai bản bằng nhau nhưng danh tính khác, khi rà `BC-T`, thì phải giữ `VP-T2`, `VP-T5` trong danh sách khác biệt và `VP-T3` ở phần sai khung, không chấp nhận kết luận hoàn toàn khớp”. Cách tách này tránh đếm lặp một danh tính và tránh che sai khác bằng số ròng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chênh lệch ròng bằng không chưa đủ xác nhận hai bản giấy khớp nhau?
2. “Không đọc được nhãn” khác “đọc rõ toàn khung và không có nhãn” ở điểm nào?
3. Một mã có ở cả hai bản nhưng khác khung có phải là một mã ngoài đối chiếu trên toàn giấy không? Vì sao?
4. Vì sao không cộng dòng toàn giấy vào tổng các dòng khung của chính bản đó?
5. Một báo cáo đã được rà đúng nhưng vẫn có danh sách mã khác biệt có mâu thuẫn không?
6. Bản báo cáo kế tiếp cần giữ quan hệ gì với bản trước khi dùng bản chụp rõ hơn?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án câu 1–6</summary>

1. Số nhãn chưa thấy và ngoài đối chiếu có thể bằng nhau, làm ròng bằng không dù mã khác nhau. Cần so danh tính và khung bên cạnh tổng.
2. Không đọc được là thiếu bằng chứng nên chưa thể xác nhận. Chỉ khi đã đọc rõ toàn bộ khung và xác nhận khung không có nhãn, mới được ghi không có nhãn trong đúng khung và bản đó; không suy ra bên ngoài giấy.
3. Không. Mã vẫn ở tập cùng có mặt toàn giấy; khác biệt thuộc cặp mã–khung, cần ghi riêng để không tạo thêm danh tính.
4. Dòng toàn giấy đã tổng hợp các nhãn trong các khung, không phải tập nhãn bổ sung. Cộng thêm sẽ đếm lại chính những nhãn đó.
5. Không mâu thuẫn. “Đã rà” nói về chất lượng của việc đọc và ghi báo cáo; danh sách khác biệt nói về quan hệ giữa hai bản nguồn. Kiểm tra đúng không tự làm hai nguồn giống nhau.
6. Nêu đúng bản chụp mới, lý do có kết luận mới, phần phạm vi bị ảnh hưởng, định danh báo cáo trước và phần được thay thế. Giữ căn cứ cũ để kiểm tra lại từng kết luận; không viết đè hoặc cộng các lần đọc.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ nhan đề và ranh giới bài học; mọi phép đếm chỉ áp dụng cho nhãn văn phòng phẩm hư cấu bất động trên giấy.
- [ ] Mỗi báo cáo ghi đủ cặp bản cố định, định danh phiên bản và các khung thuộc phạm vi.
- [ ] Phần mờ, phạm vi không tương thích hoặc mã lặp được ghi là chưa thể xác nhận, không bị điền thành không có nhãn.
- [ ] Chỉ dùng công thức đếm sau khi danh tính rõ và mỗi nhãn thuộc một khung trên mỗi bản.
- [ ] Danh sách cùng có mặt, chưa thấy và ngoài đối chiếu tái tạo được từ cặp bản nguồn của ca.
- [ ] Phép kiểm số ròng khớp cả hai cách tính và không được dùng để che các mã khác biệt.
- [ ] Sai khung được ghi riêng, không biến một mã cùng có mặt thành hai danh tính toàn giấy.
- [ ] Phiếu khác biệt nêu căn cứ và trạng thái rà giấy; trạng thái đó không được diễn giải là hai bản nguồn đã khớp.
- [ ] Bản kế tiếp có quan hệ với bản trước, không trộn khung nhiều phiên bản, không viết đè và không cộng các lần đọc cùng bộ giấy.
- [ ] Kết luận và bài giải giữ giới hạn trên giấy; không suy ra nguyên nhân, quyết định hay hành động ngoài mô hình.

## Ghi nhớ khi đọc báo cáo của chương

Đọc đúng phạm vi và phiên bản trước, đếm nhãn sau. Giữ khác biệt giữa danh tính và tổng số nhãn. Không dùng số ròng để che khuất các mã không khớp. Không biến chỗ chưa đọc được thành giá trị không. Giữ căn cứ cũ khi lập bản báo cáo kế tiếp.

Toàn bộ tình huống, thuật ngữ giấy và dữ kiện số trong bài được tự xác lập cho mục đích học tập. Chúng không phải dữ liệu của cơ sở y tế, không phải bằng chứng hoạt động của hộp kín và không thay thế quy định chuyên môn. Bài học kết thúc ở khả năng đọc, giải thích và lưu quan hệ phiên bản của các tờ giấy giả lập.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây chỉ dùng để tra cứu **khái niệm** về căn cứ, chất lượng thông tin và phiên bản trong báo cáo. Chúng không quy định mô hình nhãn giấy của bài, không xác nhận sự phù hợp của một phân hệ cụ thể và không được dùng để mở nội dung hộp kín. Các quy tắc, số đếm và tiêu chí chấp nhận trong ca giấy là quy ước học tập tự chứa.

1. [W3C — PROV-Overview](https://www.w3.org/TR/prov-overview/) — Working Group Note giới thiệu họ tài liệu PROV; tra cứu khái niệm nguồn gốc thông tin và quan hệ tạo thành/kế thừa để hiểu vì sao báo cáo cần ghi căn cứ. Bài chỉ mượn góc nhìn khái niệm, không yêu cầu biểu diễn kỹ thuật.
2. [W3C — Data on the Web Best Practices: Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/) — Working Group Note về cách mô tả thông tin chất lượng; tra cứu sự phân biệt giữa giá trị đo, chú giải và đánh giá phù hợp mục đích. Dùng để đọc phần giới hạn và trạng thái của kết luận, không coi một số đếm là bằng chứng chất lượng toàn diện.
3. [W3C — Data on the Web Best Practices](https://www.w3.org/TR/dwbp/) — W3C Recommendation; tra cứu các mục Data Provenance, Data Quality và Data Versioning để củng cố cách ghi nguồn và lịch sử phiên bản. Chỉ tham khảo nguyên tắc mô tả báo cáo, không triển khai dữ liệu hoặc quy trình thực tế.
