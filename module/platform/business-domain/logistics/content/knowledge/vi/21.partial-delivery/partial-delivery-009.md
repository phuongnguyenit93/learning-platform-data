# Đối chiếu phí, tiền thu hộ và trách nhiệm với đơn giao thiếu một phần

> **Trọng tâm bài học:** Đối chiếu riêng phạm vi hàng nhận, COD, phí và trách nhiệm khi chỉ giao được một phần; mỗi kết luận phải gắn đúng vận đơn, lần giao và bằng chứng. **Nguyên tắc cốt lõi:** Không dùng một số tiền ròng hoặc một trạng thái chung để che phần hàng chưa rõ vị trí, tiền chưa nộp hay nghĩa vụ chưa hoàn tất.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định phạm vi đối chiếu giao thiếu.
- Tính COD phải thu, thu thừa/thiếu, tiền chưa nộp và nghĩa vụ còn phải trả người bán từ chứng từ cùng phạm vi.
- Lập bảng phí có bên trả, cơ sở tính và phiên bản phê duyệt, không khấu trừ trùng hoặc lẫn với bồi hoàn.
- Dựng chuỗi bàn giao để khoanh vùng đoạn cần xác minh, phân biệt bằng chứng với kết luận trách nhiệm.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện đến muộn, mất kết nối và điều chỉnh sau kỳ chốt.

## Bài toán: giao thiếu không chỉ là sửa số tiền COD

Một đơn có bốn kiện nhưng người nhận chỉ chấp nhận ba kiện đặt ra ít nhất bốn câu hỏi khác nhau:

- Hàng nào đã được giao và được chấp nhận thực tế?
- Người nhận phải trả bao nhiêu, đã trả bao nhiêu và tiền đang ở đâu?
- Dịch vụ nào đã thực hiện, phí nào được giữ, điều chỉnh hoặc hoàn?
- Phần hàng thiếu thuộc trách nhiệm của bên nào, dựa trên bằng chứng gì?

Không thể trả lời cả bốn bằng cách chuyển vận đơn sang trạng thái “giao thành công” và giảm COD. Làm như vậy có thể che khuất hàng chưa rõ vị trí, mất dấu khoản tiền chưa nộp hoặc khiến người bán nhận thiếu tiền mà không biết nguyên nhân.

Trong phạm vi bài này, **giao thiếu một phần** là trường hợp lượng hàng người nhận chấp nhận thấp hơn lượng dự kiến của phạm vi giao đang xét. Nguyên nhân có thể là thiếu kiện, thiếu hàng bên trong kiện, giao sai hàng, hàng hỏng bị từ chối hoặc một phần được phép giao tiếp sau. Các nguyên nhân này có kết quả nhận hàng giống nhau nhưng không nhất thiết có cùng quy tắc phí và trách nhiệm.

Bài học tập trung vào việc xây dựng quy tắc đối chiếu nghiệp vụ logistics. Các tỷ lệ phí, thời hạn và cơ chế bồi hoàn trong ví dụ là chính sách giả định để luyện phân tích, không phải quy định chung của mọi hãng vận chuyển hay kết luận pháp lý.

Sau bài học, người học cần có thể tách đúng đối tượng đối chiếu, lập phương trình tiền, nối bằng chứng giao nhận với dòng tiền và xác định điều kiện được đóng từng phần của hồ sơ giao thiếu.

## 1. Chọn đúng đơn vị đối chiếu trước khi tính tiền

### 1.1. Bốn đối tượng không được đồng nhất

| Đối tượng | Ý nghĩa trong đối chiếu | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa người bán và người mua, có dòng hàng, giá, chiết khấu và số lượng | Mặc định toàn bộ giá trị đơn đều là số tiền đơn vị vận chuyển phải thu |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã và bàn giao; một kiện có thể chứa nhiều dòng hàng | Thấy đủ mã kiện rồi kết luận chắc chắn đủ hàng bên trong |
| Vận đơn | Hồ sơ vận chuyển, có phạm vi hàng, dịch vụ, người trả phí và chỉ dẫn COD theo phiên bản | Dùng trạng thái của một vận đơn thay cho trạng thái mọi kiện hoặc cả đơn hàng |
| Lần giao | Một lần thực hiện giao trong một phạm vi và thời điểm cụ thể | Cộng lại COD của nhiều lần giao mà không loại phần đã thu hoặc đã hủy |

Một đơn có thể tách thành nhiều vận đơn. Một vận đơn có thể có nhiều kiện và nhiều lần giao. Một kiện có thể đã được quét lên xe nhưng chưa được người nhận chấp nhận. Vì vậy, đối chiếu phải nối được:

`đơn hàng → dòng hàng/số lượng → kiện → vận đơn → lần giao → bằng chứng → khoản tiền`.

Nếu hệ thống chưa có dữ liệu hàng bên trong kiện, BA phải nêu rõ giới hạn: có thể xác nhận thiếu một kiện đã định danh, nhưng chưa đủ cơ sở tự động định giá phần thiếu theo từng sản phẩm.

### 1.2. Chốt phạm vi và thời điểm

Mỗi bảng đối chiếu cần ghi rõ:

- Đang đối chiếu toàn bộ đơn, một vận đơn hay một lần giao.
- Thời điểm chốt dữ liệu và kỳ tiền tương ứng.
- Phiên bản chỉ dẫn giao một phần và chỉ dẫn COD được áp dụng.
- Phần hàng còn lại được giao tiếp, hoàn, cách ly hay đang điều tra.
- Khoản tiền nào đã ghi nhận, khoản nào mới là dự kiến.

Ví dụ: “Đơn O-209, vận đơn W-209, lần giao A1, chốt lúc 17:00 ngày D+1” là một phạm vi kiểm tra được. “Đơn này còn thiếu 50.000 đồng” là kết luận quá mơ hồ nếu chưa biết thiếu tiền hàng, tiền nộp của nhân viên giao hay tiền trả cho người bán.

### 1.3. Phân loại thiếu để không áp sai quy tắc

| Tình huống | Cần làm rõ trước khi đối chiếu |
|---|---|
| Thiếu nguyên kiện so với danh sách xuất giao | Kiện có thật sự được bàn giao cho tuyến giao hay chỉ có bản quét dự kiến? Ai xác nhận từng mã kiện? |
| Đủ kiện nhưng thiếu sản phẩm bên trong | Có danh sách đóng gói, niêm phong, kiểm đếm và bằng chứng mở kiện phù hợp không? |
| Người nhận từ chối một phần do hỏng | Hàng bị từ chối đang do ai giữ? Có biên bản tình trạng và chỉ dẫn xử lý không? |
| Chỉ giao một phần theo thỏa thuận từ đầu | Phần còn lại thuộc lần giao sau hay vận đơn khác? COD đã phân bổ thế nào? |
| Có hàng nhưng không được phép giao một phần | Chưa được tự đổi phạm vi nhận và tiền thu; cần hướng xử lý theo chính sách đã phê duyệt |

“Người nhận không nhận” không đồng nghĩa “đơn vị vận chuyển làm mất”. “Đã phát hiện thiếu” cũng không đồng nghĩa “đã xác định được người chịu trách nhiệm”.

## 2. Tách bốn sổ nghiệp vụ và các trạng thái độc lập

### 2.1. Sổ hàng, sổ COD, sổ phí và hồ sơ trách nhiệm

| Nhóm theo dõi | Dữ liệu cốt lõi | Câu hỏi được trả lời |
|---|---|---|
| Hàng hóa và giao nhận | Kiện/dòng hàng dự kiến, đã nhận, từ chối, chưa giao, mất, hoàn; chứng từ và người giữ | Hàng đang ở đâu và phần nào đã hoàn thành? |
| Tiền thu hộ | Chỉ dẫn phải thu, số thực thu, hoàn tiền, tiền đã nộp, khoản đã trả người bán | Tiền của ai, đã vào đâu, còn nghĩa vụ nào? |
| Phí dịch vụ | Loại phí, căn cứ tính, bên trả, phí tạm tính, phí duyệt, điều chỉnh, phiên bản chính sách | Đơn vị nào được hưởng hoặc phải trả khoản phí nào? |
| Trách nhiệm và khiếu nại | Phần thiếu, chuỗi bàn giao, bằng chứng, bên liên quan, giá trị yêu cầu, quyết định xử lý | Ai phải giải trình, ai chịu phần tổn thất đã được phê duyệt? |

Đây là bốn góc nhìn nghiệp vụ, không bắt buộc là bốn ứng dụng riêng. Quan trọng là dữ liệu và quyền chuyển trạng thái không bị trộn lẫn.

**Tiền COD gốc không phải doanh thu phí vận chuyển.** Phí thu hộ là khoản phí của dịch vụ thu hộ; nó khác với số tiền hàng được thu hộ. Nếu người nhận trả cả tiền hàng và phí giao tại cửa, phải tách hai thành phần trên biên nhận và bảng kê, thay vì ghi toàn bộ vào một cột “COD”.

### 2.2. Một hồ sơ có thể đồng thời mang nhiều trạng thái

Ví dụ cùng một vận đơn có thể là:

- Giao nhận: đã giao một phần; một kiện chưa rõ vị trí.
- COD: thu đủ theo phạm vi được chấp nhận, nhưng nhân viên chưa nộp đủ.
- Phí: đã chốt phí cơ bản, còn chờ duyệt phụ phí.
- Trách nhiệm: đang xác minh thiếu kiện, chưa có quyết định bồi hoàn.

Việc đã thu đủ COD không đóng được khiếu nại thiếu hàng. Việc đã giải quyết bồi hoàn cũng không chứng minh tiền COD đã được chuyển hết cho người bán.

BA nên đặc tả điều kiện đóng riêng:

| Phần hồ sơ | Điều kiện đóng minh họa |
|---|---|
| Kết quả một lần giao | Có kết quả cho đúng phạm vi giao, số lượng nhận/từ chối và bằng chứng hợp lệ |
| Phần hàng còn lại | Có kết quả giao tiếp, hoàn có biên nhận hoặc xử lý thiếu/mất đã duyệt; không còn phần không xác định |
| COD với người nhận | Số phải thu và số thực thu/hoàn được đối chiếu, không còn khoản thu thừa hoặc thiếu chưa xử lý |
| COD nội bộ | Tiền thực thu đã được nộp, điều chỉnh hoặc xử lý theo quyết định hợp lệ; không còn nghĩa vụ tiền chưa được giải quyết |
| Thanh toán người bán | Tiền phải trả, phí được phép khấu trừ và điều chỉnh đã đối chiếu; nghĩa vụ đã thanh toán hoặc tất toán theo quyết định hợp lệ. Khoản còn phải trả dù đã phân loại vẫn phải giữ mở |
| Trách nhiệm | Có kết luận được phê duyệt và nghĩa vụ khắc phục đã có kết quả theo quy trình; chỉ ghi lý do chưa thể kết luận thì hồ sơ vẫn mở |

Không nên có một nút “đóng đơn” làm biến mất toàn bộ các nghĩa vụ đang mở.

## 3. Từ hàng được chấp nhận đến COD phải thu

### 3.1. Lấy giá trị thương mại từ đúng nguồn

Dữ liệu quét mã cho biết sự kiện vận hành, không tự cho biết giá bán sau chiết khấu của hàng được nhận. Giá trị COD mới cần dựa vào dữ liệu thương mại và chỉ dẫn được người có thẩm quyền xác nhận.

Những câu hỏi phải có câu trả lời rõ ràng:

1. Hợp đồng dịch vụ có cho phép giao một phần không? Với nhóm hàng và tuyến đang xét có ngoại lệ gì?
2. Ai có quyền chấp thuận thay đổi phạm vi giao và COD: người bán, hệ thống theo quy tắc đã ký hay bộ phận được ủy quyền?
3. Giá trị phần nhận được tính theo đơn giá nào, chiết khấu nào và phân bổ thanh toán trước ra sao?
4. Nếu thiếu sản phẩm làm mất điều kiện khuyến mại, có cần người bán xác nhận lại không?
5. Nếu chưa có chỉ dẫn mới khi tài xế mất kết nối, được tiếp tục giao và thu theo cơ chế dự phòng nào, hay phải dừng phần giao chưa được phép?

Không chia COD theo số kiện hoặc khối lượng nếu chính sách không quy định cách phân bổ đó. Hai kiện nặng bằng nhau có thể có giá trị rất khác nhau. Không tự suy giá trị hàng thiếu từ giá khai báo bồi thường nếu giá khai báo không phải giá trị phải thu của đơn.

### 3.2. Mô hình tiền tối thiểu

Ký hiệu cho một phạm vi giao đã được phê duyệt:

- `G`: giá trị hàng người nhận chấp nhận sau phân bổ giảm giá theo nguồn thương mại hợp lệ.
- `A`: khoản trả trước được phân bổ cho chính phần hàng đó.
- `J`: khoản điều chỉnh hợp lệ làm tăng hoặc giảm tiền hàng phải thu, chưa nằm trong `G` hoặc `A`.
- `C`: COD tiền hàng phải thu theo chỉ dẫn hiện hành.
- `T`: COD tiền hàng thực thu có chứng từ, không cộng lại bản ghi trùng.
- `R`: COD tiền hàng thực hoàn cho người nhận có chứng từ.

Trong mô hình đơn giản, chưa gộp phí giao tại cửa:

```text
C = G - A + J
Tiền hàng thuần đã nhận = T - R
Chênh lệch với người nhận = (T - R) - C
```

- Chênh lệch bằng 0: đã cân tiền theo chỉ dẫn hiện hành, chưa có nghĩa là đã nộp và trả người bán.
- Chênh lệch dương: đang giữ thừa tiền so với nghĩa vụ hiện hành, cần xác minh và xử lý hoàn/điều chỉnh.
- Chênh lệch âm: đang thu thiếu, cần xác định nguyên nhân và nghĩa vụ xử lý.

Không dùng công thức nếu các giá trị chưa cùng đơn vị tiền, phạm vi và thời điểm. Không để kết quả âm tự động biến thành “COD âm”; trường hợp trả trước vượt nghĩa vụ cần tách thành khoản hoàn theo cơ chế thương mại đã xác nhận.

Nếu người nhận trả phí vận chuyển riêng, hãy có thêm `phí người nhận phải trả` và `phí thực thu` thay vì cộng kín vào `C`. Khi không nhận một phần hàng, khoản trả trước không được trừ lại toàn bộ ở từng lần giao. Phải giữ lịch sử phân bổ để tổng phân bổ không vượt khoản trả trước thực có.

### 3.3. Mỗi thay đổi cần giữ hai phiên bản

Khi giao thiếu, cần giữ được ít nhất:

- Chỉ dẫn gốc: hàng dự kiến, COD gốc, phí dự kiến.
- Chỉ dẫn áp dụng: phạm vi được giao một phần, COD mới, thời điểm có hiệu lực, người duyệt và lý do.

Bản gốc phục vụ giải thích điều chỉnh, không được xóa. Bản mới phải chỉ rõ áp dụng cho lần giao nào và phần hàng nào. Nếu đã thu tiền rồi mới giảm COD, hệ thống phải mở nghĩa vụ hoàn/điều chỉnh tương ứng, không chỉ sửa số phải thu cho khớp số thực thu.

## 4. Đối chiếu phí theo phần dịch vụ thực hiện và chính sách đã thỏa thuận

### 4.1. Không áp quy tắc “thiếu bao nhiêu hàng, giảm bấy nhiêu phí”

Phí vận chuyển có thể phụ thuộc tuyến, trọng lượng tính cước, mức dịch vụ, số lần thực hiện và mức tối thiểu; không nhất thiết tỷ lệ thuận với giá trị hàng đã nhận. Phí thu hộ có thể theo phần trăm, mức cố định, mức tối thiểu hoặc nhiều bậc. Phí hoàn có thể phát sinh với hàng có thật được hoàn, nhưng không nên tự sinh cho kiện đang mất dấu chỉ vì có trạng thái “chưa giao”.

BA cần xây dựng bảng quy tắc có căn cứ phê duyệt:

| Khoản phí | Dữ liệu đầu vào cần biết | Câu hỏi khi giao thiếu |
|---|---|---|
| Cước vận chuyển chính | Dịch vụ, tuyến, phạm vi hàng nhận vận chuyển, trọng lượng tính cước, chính sách | Cước giữ nguyên, giảm theo chính sách hay treo một phần chờ xử lý lỗi? |
| Phí thu hộ | Cơ sở tính, tỷ lệ/mức cố định, mức tối thiểu, khoản nào thuộc COD | Tính theo tiền được phép thu, thực thu hay đã đối soát? Xử lý hoàn tiền thế nào? |
| Phí lần giao bổ sung | Lý do giao lại, bằng chứng, bên gây phát sinh, quyền phê duyệt | Có thu khi giao lại do thiếu kiện trong mạng lưới không? Ai trả? |
| Phí hoàn | Hàng thực hoàn, chứng từ bàn giao, tuyến hoàn, điều kiện phát sinh | Đã có hàng nhận hoàn hay mới có yêu cầu hoàn? |
| Phụ phí dịch vụ | Dịch vụ thực hiện và điều kiện phát sinh | Dịch vụ chưa thực hiện có được giữ phí không? |
| Điều chỉnh phí | Phí gốc, số tiền tăng/giảm, mã lý do, quyết định duyệt | Điều chỉnh thay thế khoản cũ hay là khoản bổ sung? Đã áp dụng trước đó chưa? |

Cần xác định cả **bên trả phí**. Nếu người bán trả phí, không được tự thu thêm ở người nhận để bù chênh lệch. Nếu người nhận đã trả phí nhưng phần dịch vụ bị hủy, quyết định hoàn phí phải chỉ rõ ai hoàn cho ai và theo chứng từ nào.

### 4.2. Phí tạm tính, phí được duyệt và phí đã thanh toán là ba số khác nhau

```text
Phí cuối cùng được duyệt
= Phí gốc hợp lệ + Điều chỉnh tăng được duyệt - Điều chỉnh giảm được duyệt
```

Chỉ dùng một cơ chế tính: hoặc ghi phiên bản phí thay thế rõ ràng, hoặc giữ phí gốc kèm các khoản điều chỉnh liên kết. Không vừa thay phí gốc từ 80.000 xuống 65.000, vừa trừ thêm 15.000 lần nữa.

Cần phân biệt:

- **Chênh lệch dự kiến:** chưa được phê duyệt, chỉ phục vụ theo dõi.
- **Điều chỉnh đã duyệt:** được dùng trong kỳ đối soát theo thời điểm hiệu lực.
- **Điều chỉnh đã quyết toán:** đã nằm trong bảng kê/chứng từ thanh toán cụ thể.

Nếu phí đã chốt ở kỳ trước, thay đổi muộn cần dòng điều chỉnh gắn về khoản gốc và kỳ phát sinh. Không âm thầm sửa bảng kê đã gửi khiến hai bên giữ hai số lịch sử khác nhau.

### 4.3. Khấu trừ phí không phải là bằng chứng đã nộp COD

Khấu trừ phí vào tiền trả người bán chỉ hợp lệ khi có thỏa thuận và đúng bên có nghĩa vụ trả. Bảng kê phải hiển thị tổng COD, phí từng loại và tiền trả ròng. Không dùng một con số ròng để che khoản COD chưa nộp.

Khoản bồi hoàn hàng thiếu là một nghĩa vụ riêng. Có thể có quy trình bù trừ đã được chấp thuận, nhưng vẫn phải giữ các dòng gốc và quyết định bù trừ. Không tự dùng “đã giảm phí” để coi là đã bồi hoàn giá trị hàng.

## 5. Theo dấu COD từ người nhận đến người bán

### 5.1. Đối chiếu theo từng chặng tiền

Một chuỗi kiểm tra thường gặp:

```mermaid
flowchart TD
    A["Chốt phạm vi hàng nhận và chỉ dẫn COD hợp lệ"] --> B["Đối chiếu biên nhận thu và hoàn của người nhận"]
    B --> C{"Tiền thuần khớp nghĩa vụ?"}
    C -->|Không| X["Mở ngoại lệ thu thừa hoặc thu thiếu có chủ xử lý"]
    C -->|Có| D["Đối chiếu bàn giao tiền và phân bổ giao dịch nộp"]
    X --> D
    D --> E["Xác định tiền đã về và khoản nội bộ chưa nộp"]
    E --> F["Đối chiếu phí đã duyệt và quyền khấu trừ"]
    F --> G["Tính nghĩa vụ ròng và đối chiếu giao dịch trả người bán"]
    A --> H["Dựng chuỗi bàn giao cho phần hàng thiếu"]
    H --> I["Xác minh trách nhiệm và nghĩa vụ khắc phục"]
    G --> J["Rà điều kiện đóng riêng từng phần hồ sơ"]
    I --> J
    J --> K["Giữ mở mọi nghĩa vụ chưa có kết quả và bằng chứng hợp lệ"]
```

Nhánh thu thừa/thiếu không chặn việc tiếp tục tìm chênh lệch ở các chặng sau, nhưng cũng không được coi là đã giải quyết chỉ vì đã đối chiếu xong tiền nộp. Số được thanh toán còn phụ thuộc chính sách tiền đã về, quyền khấu trừ và nghĩa vụ đang mở.

Chặng nào lệch phải được mở ngoại lệ ở chính chặng đó. Nếu người nhận đã trả đủ có bằng chứng hợp lệ, không yêu cầu người nhận trả lần nữa vì nội bộ chưa nộp đủ.

Với thanh toán điện tử, trạng thái “đã tạo mã thanh toán” hoặc ảnh chụp màn hình chưa được xác minh không tương đương với giao dịch thành công. Với tiền mặt, mã quét “đã thu” cần được đối chiếu với biên nhận và bàn giao tiền theo quy trình; không được tự xem một thao tác trên ứng dụng là xác nhận cuối cùng của mọi bên.

### 5.2. Các phương trình ở chặng nội bộ

Để đọc chênh lệch đúng, hãy cố định người đang giữ tiền và bên nhận tiền. Ví dụ với nhân viên giao hàng:

```text
Tiền nhân viên phải nộp
= Tiền thực thu do nhân viên giữ
- Tiền đã hoàn có chứng từ do chính nhân viên chi
- Khoản được phép xử lý khác có phê duyệt, không tính trùng

Tiền chưa nộp
= Tiền nhân viên phải nộp - Tiền đã nộp được xác nhận
```

Nếu nhân viên nộp sang thủ quỹ, cần biên nhận bàn giao tiền giữa hai bên. Sự chậm ghi nhận tiền vào ngân hàng sau đó không tự động là khoản thiếu của nhân viên giao hàng.

Với người bán:

```text
Nghĩa vụ COD ròng với người bán
= COD tiền hàng thuần được ghi nhận cho người bán
- Phí được phép khấu trừ
+/- Điều chỉnh hợp lệ thuộc bảng kê này

Còn phải trả người bán
= Nghĩa vụ COD ròng - Tiền thực trả đã xác nhận
```

Cơ sở ghi nhận nghĩa vụ và lịch trả phải theo thỏa thuận. Một số chính sách cho phép ứng trước, một số chỉ trả sau khi tiền đã về. BA phải ghi rõ chính sách đang dùng. “Chưa đến hạn thanh toán”, “đã đến hạn nhưng chưa trả” và “đang tranh chấp” cần các nhãn riêng; không gộp thành một trạng thái “lệch COD”.

### 5.3. Đối chiếu bảng kê mà không mất nguồn gốc

Mỗi dòng bảng kê cần truy ngược được tới khoản thu hoặc điều chỉnh. Các trường tối thiểu thường gồm:

- Mã đối soát, kỳ, vận đơn, lần giao và mã khoản thu.
- Phạm vi hàng liên quan, phiên bản COD và số tiền phải thu.
- Số thực thu, hoàn tiền và chứng từ liên quan.
- Người/kênh thu, người đang giữ tiền, hạn nộp và thời điểm đã nộp.
- Khoản phí, bên trả phí, căn cứ tính, quyết định điều chỉnh.
- Tiền đã trả người bán, mã giao dịch xác nhận và số còn phải trả.
- Chênh lệch, nguyên nhân tạm thời, chủ xử lý, hạn giải quyết.

Một lần nộp tiền có thể gộp nhiều vận đơn và một vận đơn có thể nộp thành nhiều lần. Cần bảng phân bổ tiền nộp; tổng phân bổ không được vượt giao dịch nộp thực có, và cùng một khoản không được phân bổ hai lần. Nếu tiền chưa phân bổ được, ghi “tiền nhận chưa phân bổ”, không ép vào một vận đơn cho bảng kê hết lệch.

## 6. Xác định trách nhiệm bằng chuỗi bàn giao, không bằng trạng thái cuối

### 6.1. Dựng lại đoạn mất kiểm soát

Với phần hàng thiếu, lập chuỗi:

`người bán → điểm nhận → kho đi → trung chuyển → kho phát → tuyến giao → người nhận`.

Ở mỗi đoạn, cần biết người giao, người nhận, danh sách mã kiện, số lượng, tình trạng/niêm phong, thời điểm, chứng từ và ngoại lệ ghi ngay lúc bàn giao. Không phải tuyến nào cũng có đủ các chặng này, nên dùng đúng chuỗi thực tế.

Nguyên tắc phân tích:

- Xác định điểm cuối cùng có bằng chứng đáng tin cậy về việc nhận giữ đúng phần hàng đang thiếu.
- Xác định điểm đầu tiên ghi nhận sự không khớp.
- So sánh chứng từ hai đầu của đoạn giữa hai điểm đó.
- Tách sự kiện đã chứng minh khỏi giả thuyết còn phải kiểm tra.
- Chỉ kết luận trách nhiệm và mức xử lý theo thẩm quyền, thỏa thuận và bằng chứng đủ điều kiện.

“Lần quét cuối ở kho phát” là manh mối, không tự động là kết luận kho phát làm mất. Bản quét có thể là thao tác sai, quét nhầm danh sách hoặc sự kiện đồng bộ muộn. Ngược lại, một bảng kê chỉ có chữ ký tổng số nhưng không có danh sách kiện cũng có giới hạn chứng minh khi tranh chấp một mã cụ thể.

### 6.2. Bằng chứng nào trả lời câu hỏi nào?

| Bằng chứng | Giá trị khi đối chiếu | Giới hạn cần nêu |
|---|---|---|
| Nhật ký quét kiện | Liên kết mã kiện, vị trí thao tác, người thao tác và mốc vận hành | Quét không tự chứng minh số sản phẩm trong kiện hoặc người mua đã nhận |
| Bảng kê bàn giao có xác nhận hai bên | Chứng minh phạm vi nhận giữ đã được xác nhận | Cần kiểm tra nhận từng kiện hay chỉ ký tổng số, có ghi ngoại lệ không |
| Danh sách đóng gói, kiểm đếm | Làm căn cứ liên kết hàng với kiện | Phải xét nguồn lập, phiên bản, thời điểm và xác nhận thực tế |
| Ảnh, tình trạng niêm phong, số cân | Hỗ trợ đánh giá hỏng, mở kiện, thay đổi bất thường | Chỉ là bằng chứng hỗ trợ nếu không định danh được kiện và thời điểm phù hợp |
| Bằng chứng giao hàng, xác nhận nhận một phần | Xác nhận phạm vi người nhận chấp nhận và ngoại lệ | Chữ ký chung “đã nhận hàng” không đủ rõ nếu thiếu danh sách phần được nhận |
| Biên nhận, giao dịch thanh toán, bảng kê COD | Theo dấu nghĩa vụ tiền và chuyển giao tiền | Không tự giải thích nguyên nhân vật lý của hàng thiếu |

Chỉ thu thập thông tin cá nhân cần cho chứng minh giao nhận. Người đối soát cần thấy dữ kiện phục vụ xử lý, không mặc nhiên được xem toàn bộ dữ liệu riêng tư của người nhận.

### 6.3. Tách giá trị hàng thiếu, yêu cầu và khoản bồi hoàn

Ba số cần đứng riêng:

1. Giá trị tham chiếu của hàng chưa được nhận.
2. Giá trị yêu cầu xử lý/bồi hoàn do bên khiếu nại đề nghị.
3. Giá trị bồi hoàn đã được phê duyệt theo điều kiện áp dụng.

Chúng có thể khác nhau do cơ sở định giá, điều kiện dịch vụ, kết quả thu hồi hàng hoặc phạm vi trách nhiệm. Không tự biến số COD giảm thành khoản bồi hoàn cùng giá trị.

Nếu hàng được tìm thấy sau khi đã có quyết định xử lý, cần kiểm tra nghĩa vụ giao tiếp, hoàn và điều chỉnh bồi hoàn theo chính sách. Không tự đóng sự việc hoặc tự thu lại tiền từ người nhận. Khi người bán đã hoàn tiền cho người mua, hồ sơ phải ghi nhận để tránh cùng một thiệt hại được giải quyết trùng, nhưng việc hoàn tiền đó không tự chứng minh ai phải chịu trách nhiệm vận chuyển.

Trách nhiệm về hàng và trách nhiệm về tiền cũng tách riêng. Có thể một bộ phận phải giải trình thiếu kiện còn một người giữ tiền khác phải giải trình khoản nộp thiếu.

## 7. Sản phẩm mẫu: đối chiếu đầu-cuối bốn kiện, giao ba kiện

### 7.1. Dữ kiện và chính sách giả định

Đơn `O-209` có một vận đơn `W-209` với bốn kiện, không có trả trước, giảm giá, thuế tính thêm hoặc loại tiền khác. Mọi số tiền dưới đây là VND. Người bán trả phí, người nhận chỉ trả tiền hàng. Được phép khấu trừ phí đã duyệt vào COD trả người bán.

| Kiện | Nội dung theo danh sách đóng gói đã xác nhận | Giá trị tiền hàng |
|---|---|---:|
| K1 | 2 sản phẩm A, đơn giá 300.000 | 600.000 |
| K2 | 2 sản phẩm A, đơn giá 300.000 | 600.000 |
| K3 | 4 sản phẩm B, đơn giá 150.000 | 600.000 |
| K4 | 2 sản phẩm B, đơn giá 150.000 | 300.000 |
| Tổng | 10 sản phẩm, 4 kiện | 2.100.000 |

Các quy tắc được phê duyệt cho riêng tình huống:

- COD gốc: 2.100.000. Chỉ được giao một phần sau khi người bán xác nhận phạm vi và COD mới.
- Cước vận chuyển gốc: 80.000. Trong hồ sơ này, cước sau điều chỉnh giao thiếu được duyệt là 65.000.
- Phí thu hộ: 0,5% tiền hàng thực thu hợp lệ của phần được nhận; không có mức tối thiểu và ví dụ không có hoàn tiền.
- Không tự phát sinh phí giao lại hoặc phí hoàn cho K4 đang chưa rõ vị trí.
- Nhân viên phải nộp COD trước 16:00 ngày D+1.
- Người bán chỉ được thanh toán từ tiền COD đã về được xác nhận, sau khấu trừ phí đã duyệt; không có ứng trước. Phần tiền chưa về vẫn phải hiển thị là nghĩa vụ còn mở.

### 7.2. Diễn biến và bằng chứng

| Mốc | Sự kiện có bằng chứng | Ảnh hưởng nghiệp vụ |
|---|---|---|
| Ngày D, trước khi ra tuyến | Bảng kê bàn giao từ kho phát sang nhân viên có K1–K4, xác nhận nhận đủ bốn mã kiện | Có căn cứ kiểm tra trách nhiệm của đoạn sau bàn giao; vẫn phải xác thực chứng từ nếu có tranh chấp |
| Ngày D, 10:00 | Tại điểm giao chỉ kiểm được K1–K3; K4 chưa xác định được vị trí | Mở ngoại lệ K4, không tự đánh dấu K4 đã giao hoặc đã hoàn |
| Ngày D, 10:10 | Người bán duyệt giao K1–K3, COD 1.800.000, liên kết với lần giao A1 | Có chỉ dẫn thu mới thay cho COD gốc ở phạm vi này |
| Ngày D, 10:20 | Người nhận xác nhận nhận K1–K3, không nhận K4; biên nhận tiền mặt 1.800.000 | Ghi giao một phần và thực thu 1.800.000 |
| Ngày D+1, 15:00 | Có chứng từ xác nhận nhân viên nộp 1.750.000 và phân bổ toàn bộ cho W-209 | Còn 50.000 chưa nộp; chưa được coi là đủ tiền nội bộ |
| Ngày D+1, 16:30 | Duyệt cước cuối 65.000, phí thu hộ 9.000 | Tổng phí được khấu trừ 74.000 |
| Ngày D+1, 16:45 | Chuyển thành công cho người bán 1.676.000 | Đã trả theo tiền về, chưa trả hết nghĩa vụ của hồ sơ |
| Ngày D+1, 17:00 | Chốt đối chiếu; K4 chưa tìm thấy, 50.000 chưa có chứng từ nộp bổ sung | Mở riêng ngoại lệ hàng và tiền quá hạn |

### 7.3. Tính riêng từng phần

**Hàng:**

```text
Giá trị đã nhận = 600.000 + 600.000 + 600.000 = 1.800.000
Giá trị tham chiếu chưa nhận = 300.000
Số sản phẩm đã nhận = 2 + 2 + 4 = 8
Số sản phẩm chưa nhận = 2 sản phẩm B trong K4
```

Không ghi “đã giao đủ 10 sản phẩm”. K4 vẫn là một kiện đang xử lý, không biến thành hàng hoàn chỉ vì người nhận chưa nhận.

**COD với người nhận:**

```text
Phải thu hiện hành = 1.800.000
Thực thu = 1.800.000
Đã hoàn = 0
Chênh lệch với người nhận = 1.800.000 - 0 - 1.800.000 = 0
```

Người nhận đã trả đủ theo chỉ dẫn hợp lệ. Không được thu thêm 300.000 của K4 hoặc đòi lại 50.000 đang thiếu ở chặng nội bộ.

**COD nội bộ:**

```text
Phải nộp = 1.800.000
Đã nộp xác nhận = 1.750.000
Chưa nộp = 50.000
```

Ở thời điểm 17:00 ngày D+1, khoản 50.000 đã quá hạn theo chính sách tình huống. Cần người đang chịu nghĩa vụ nộp giải trình và bổ sung chứng từ/tiền. Chưa thể tự kết luận gian lận chỉ từ chênh lệch.

**Phí:**

```text
Phí dự kiến ban đầu = 80.000 + (2.100.000 × 0,5%) = 90.500
Phí thu hộ cuối cùng = 1.800.000 × 0,5% = 9.000
Tổng phí cuối cùng = 65.000 + 9.000 = 74.000
Giảm so với dự kiến = 90.500 - 74.000 = 16.500
```

Khoản giảm 16.500 gồm giảm cước 15.000 và giảm phí thu hộ dự kiến 1.500. Đây không phải khoản bồi hoàn K4.

**Thanh toán người bán:**

```text
Nghĩa vụ COD ròng = 1.800.000 - 74.000 = 1.726.000
Tiền có thể trả từ khoản đã về = 1.750.000 - 74.000 = 1.676.000
Đã trả xác nhận = 1.676.000
Còn phải trả = 1.726.000 - 1.676.000 = 50.000
```

Không lấy 1.676.000 làm toàn bộ quyền lợi COD cuối cùng của người bán. Đó là số đã trả tại thời điểm chốt theo chính sách không ứng trước.

Các phương trình kiểm tra chéo:

```text
1.800.000 thực thu = 1.750.000 đã nộp + 50.000 chưa nộp
1.750.000 đã nộp = 1.676.000 đã trả người bán + 74.000 phí
1.726.000 nghĩa vụ ròng = 1.676.000 đã trả + 50.000 còn phải trả
2.100.000 giá trị dự kiến = 1.800.000 đã nhận + 300.000 chưa nhận
```

Số 50.000 xuất hiện ở hai góc nhìn liên quan của cùng dòng tiền: thiếu nộp nội bộ và còn phải trả người bán theo chính sách đã nêu. Không cộng thành 100.000 tổn thất. Tương tự, 300.000 hàng chưa nhận không cộng vào “COD chưa nộp”, vì khoản này chưa được thu và không còn nằm trong COD hiện hành của lần giao A1.

### 7.4. Kết luận được phép đưa ra tại thời điểm chốt

- A1 đã giao một phần: K1–K3 được chấp nhận, K4 còn mở.
- Người nhận không còn thiếu tiền đối với A1.
- Nội bộ còn khoản nộp COD 50.000 quá hạn cần xử lý.
- Phí cuối đã duyệt là 74.000; đã trả người bán 1.676.000, còn nghĩa vụ COD 50.000.
- Hàng K4 có giá trị tham chiếu 300.000. Cần xác minh chuỗi bàn giao và xử lý khiếu nại; chưa có khoản bồi hoàn nào được tự động ghi nhận là đã duyệt hoặc đã trả.

Bảng kê bàn giao đủ bốn kiện khiến đoạn từ nhận ra tuyến tới điểm giao là đoạn cần điều tra trước. Kết luận cuối cùng vẫn phụ thuộc tính hợp lệ của chứng từ và các bằng chứng bổ sung, không chỉ dựa vào việc nhân viên là người cập nhật trạng thái cuối.

### 7.5. Phiếu kết quả đối chiếu và quyết định thiết kế

Phiếu dưới đây là đầu ra bàn giao cho vận hành tại 17:00 ngày D+1, thuộc `O-209 / W-209 / A1`. Các chứng từ được gọi theo loại đã nêu ở mục 7.2; khi triển khai phải liên kết mã chứng từ thực tế, không tạo chứng từ thay cho bằng chứng còn thiếu.

| Phần hồ sơ | Kết quả chốt và căn cứ | Chủ xử lý tiếp theo | Điều kiện hoàn tất còn thiếu |
|---|---|---|---|
| Giao nhận A1 | Nhận K1–K3, 8 sản phẩm; chỉ dẫn 10:10 và xác nhận nhận 10:20 khớp | Điều phối giao nhận lưu kết quả | Kết quả A1 được ghi nhận, nhưng không đóng toàn bộ W-209 vì K4 còn mở |
| Tiền người nhận | Phải thu và thực thu 1.800.000, hoàn 0; chênh lệch 0 theo biên nhận | Bộ phận đối soát lưu liên kết chứng từ | Không còn lệch ở chặng người nhận; chỉ mở lại khi có bằng chứng điều chỉnh hợp lệ |
| Tiền nộp nội bộ | 1.750.000 đã xác nhận, 50.000 chưa nộp và quá hạn | Đối soát yêu cầu người có nghĩa vụ nộp giải trình | Có tiền nộp bổ sung được xác nhận hoặc quyết định xử lý hợp lệ; không tự xóa chênh lệch |
| Phí và trả người bán | Phí duyệt 74.000; nghĩa vụ ròng 1.726.000; đã trả 1.676.000 theo giao dịch 16:45 | Bộ phận thanh toán theo dõi 50.000 còn phải trả | Chứng từ trả bổ sung hoặc xử lý nghĩa vụ theo thỏa thuận; hiện chưa hoàn tất thanh toán |
| K4 và trách nhiệm | Chưa rõ vị trí; giá trị tham chiếu 300.000; chưa có bồi hoàn được duyệt | Điều phối phối hợp kho phát và tuyến giao xác minh | Có kết quả K4, kết luận trách nhiệm đúng thẩm quyền và kết quả khắc phục tương ứng |

Ba quyết định thiết kế cần giữ khi chuyển phiếu này thành yêu cầu hệ thống:

1. **Chốt ở cấp lần giao nhưng không đóng thay vận đơn:** kết quả A1 và tình trạng K4 cùng tồn tại, tránh đánh dấu giao đủ chỉ vì đã có bằng chứng giao hàng.
2. **Đặt chênh lệch tại đúng chặng tiền:** 50.000 là tiền đã thu chưa nộp, đồng thời còn nằm trong nghĩa vụ với người bán theo chính sách; không tạo nợ người nhận và không cộng trùng hai góc nhìn thành tổn thất mới.
3. **Giữ phí, giá trị hàng và bồi hoàn thành các dòng riêng:** giảm phí 16.500 phải nối về phí dự kiến, không biến thành khoản bồi hoàn K4 hoặc giảm thêm nghĩa vụ COD.

**Nhánh ngoại lệ của sản phẩm:** nếu biên nhận thu 1.800.000 được gửi lại do mạng yếu, phiếu vẫn giữ thực thu 1.800.000 và ghi nhận bản tin lặp trong lịch sử; nếu một khoản nộp mới 50.000 được xác nhận, cập nhật chặng nội bộ trước. Chỉ giảm nghĩa vụ còn phải trả người bán khi có xác nhận trả/điều chỉnh hợp lệ, không vì khoản nộp mới tự xuất hiện.

## 8. Các ngoại lệ cần quy tắc rõ để tiền không chạy theo dữ liệu sai

### 8.1. Quét trùng hoặc gửi lại khi mạng yếu

Quét lại K3 không làm tăng số lượng nhận từ ba kiện lên bốn kiện. Một bản ghi gửi lại cùng giao dịch thu cũng không làm thực thu tăng từ 1.800.000 lên 3.600.000.

Quy tắc cần đặc tả:

- Sự kiện có mã định danh và phạm vi rõ; cùng sự kiện gửi lại chỉ được ghi tác động nghiệp vụ một lần.
- Hai khoản thu thật khác nhau không bị gộp chỉ vì cùng số tiền; kiểm tra mã biên nhận/giao dịch và chứng từ.
- Lưu được dấu vết nhận lại bản tin, nhưng không sinh thêm phí, nghĩa vụ tiền hoặc bằng chứng nhận hàng mới.
- Nếu đã quyết toán rồi mới phát hiện ghi trùng, lập điều chỉnh tham chiếu khoản gốc; không xóa dấu vết.

### 8.2. Cập nhật sai thứ tự

Một bản quét “đã lên xe” đồng bộ đến sau bằng chứng giao một phần không được làm hệ thống quay lại “đang giao” và thu lại COD gốc. Cần giữ thời điểm sự kiện xảy ra, thời điểm hệ thống nhận và nguồn xác nhận.

Khi dữ kiện xung đột, không dùng nguyên tắc “bản tin đến cuối thắng”. Hãy xét loại sự kiện, đối tượng, phiên bản và thẩm quyền. Sự kiện đủ kiện lên xe lúc đầu không hủy bằng chứng thiếu kiện tại điểm giao; nó tạo thêm dữ kiện cho điều tra đoạn sau.

### 8.3. Mất kết nối tại điểm giao

Cần quy định trước phạm vi được làm ngoại tuyến. Nếu chỉ dẫn giao một phần chưa được phê duyệt hoặc không có cơ chế dự phòng hợp lệ, nhân viên không được tự giảm COD rồi coi là đã được chấp thuận.

Nếu chính sách cho phép ghi nhận ngoại tuyến, cần giữ mã lần giao, phiên bản chỉ dẫn đã dùng, phạm vi hàng nhận, biên nhận tiền và bằng chứng tại thời điểm giao. Khi kết nối lại:

1. Kiểm tra tính trùng và tính hợp lệ của chỉ dẫn.
2. Ghi sự kiện theo thời điểm thực tế, không tạo lần thu mới chỉ vì đồng bộ lại.
3. Đưa mâu thuẫn giữa chỉ dẫn và chứng từ thực tế vào ngoại lệ có người xử lý.
4. Không sửa số thực thu cho khớp COD trên máy chủ nếu tiền thực tế khác.

### 8.4. Thu nhầm COD gốc

Biến thể độc lập của tình huống: vẫn có chỉ dẫn hợp lệ phải thu 1.800.000 nhưng biên nhận xác nhận đã thu 2.100.000. Khi chưa hoàn tiền:

```text
Thu thừa = 2.100.000 - 1.800.000 = 300.000
```

Phải mở nghĩa vụ xử lý hoàn 300.000 theo người/bên đang giữ tiền và chính sách. Không sửa “thực thu” thành 1.800.000 để hết lệch, không đổi phần nhận thành đủ bốn kiện để hợp thức hóa khoản thu, và không dùng tiền thu thừa như khoản bảo đảm cho K4. Chỉ ghi “đã hoàn” khi có chứng từ hoàn xác nhận.

Đây là biến thể riêng, không cộng 300.000 này vào các phép tính tiền của tình huống chính.

### 8.5. Được tìm thấy kiện thiếu và giao tiếp

Khi tìm thấy K4, cần quyết định tiếp tục giao hay hoàn theo chỉ dẫn hợp lệ. Nếu giao tiếp, tạo hoặc liên kết đúng lần giao tiếp theo và chỉ dẫn COD dành riêng cho K4. Không đặt lại COD 2.100.000 cho cả vận đơn khi 1.800.000 đã được thu ở A1.

Nếu người nhận tiếp tục nhận K4 với giá trị 300.000, khoản này chỉ được thu sau khi có chỉ dẫn phù hợp. Phí lần tiếp theo phải xét nguyên nhân và chính sách, không tự tính phí như một đơn mới. Việc tìm thấy hàng có thể làm thay đổi hồ sơ trách nhiệm nhưng không tự giải quyết khoản COD 50.000 còn thiếu ở A1.

### 8.6. Lệch tiền do phân bổ sai hoặc hoàn chưa được phản ánh

Trước khi quy trách nhiệm nộp thiếu, kiểm tra:

- Tiền đã vào tài khoản nhưng đang chưa phân bổ hoặc phân bổ nhầm vận đơn?
- Bảng kê có loại trừ đúng giao dịch thất bại hoặc bị đảo không?
- Có khoản hoàn hợp lệ đã chi nhưng chưa gắn vào hồ sơ không?
- Phí bị trừ hai lần, trừ sai người trả hoặc dùng nhầm phiên bản không?
- Giao dịch nộp gộp có chứng từ bàn giao tiền và phân bổ đầy đủ không?

Một khoản chênh lệch cần có loại nguyên nhân và chủ xử lý. Nếu chưa đủ bằng chứng, giữ trạng thái chưa xác định; không chọn mã “khác” rồi đóng hồ sơ chỉ để hết danh sách cảnh báo.

## 9. Biến kết quả đối chiếu thành yêu cầu có thể nghiệm thu

### 9.1. Mô tả đầu ra mà vận hành dùng được

Một màn hình hoặc báo cáo đối chiếu cần cho người xử lý thấy cùng lúc:

- Phạm vi giao dự kiến và phạm vi đã được chấp nhận, tới từng kiện hoặc dòng hàng khi có dữ liệu.
- COD gốc, COD hiện hành, số thực thu, thực hoàn, tiền đã nộp và tiền đã trả người bán.
- Phí tạm tính, phí duyệt, điều chỉnh, bên trả phí và chứng từ quyết toán.
- Phần hàng còn mở, trạng thái trách nhiệm, giá trị yêu cầu và khoản đã duyệt tách biệt.
- Chênh lệch theo từng chặng, hạn xử lý, người phụ trách và bằng chứng dẫn đến kết luận.

Không nên chỉ có cột “thành công/thất bại” và một cột “tiền còn thiếu”. Người xử lý phải biết thiếu ở quan hệ nào và có được hành động gì tiếp theo.

### 9.2. Quy tắc bất biến nghiệp vụ

Các bất biến dưới đây nên được kiểm thử bằng dữ kiện cụ thể:

1. Một phần hàng đã nhận trong một lần giao không được tự tăng chỉ vì quét/gửi lại bản ghi.
2. Không được đánh dấu hoàn tất toàn bộ phạm vi hàng khi còn kiện chưa có kết quả cuối hợp lệ.
3. Bản ghi thu tiền thực tế không được bị ghi đè chỉ để khớp số phải thu; sửa sai cần sự kiện điều chỉnh có lý do và dấu vết.
4. Tổng tiền phân bổ cho các vận đơn không vượt số tiền nộp/giao dịch được xác nhận.
5. Một khoản phí hoặc điều chỉnh không tác động hai lần vì vừa sửa bản gốc vừa ghi dòng giảm.
6. Phí chỉ được trừ đúng bên trả và đúng thỏa thuận; COD gốc và doanh thu phí phải phân biệt.
7. Người nhận đã trả đủ không bị thu lại do lỗi đối soát nội bộ.
8. Kết luận trách nhiệm về hàng không được tự động đóng nghĩa vụ tiền, và ngược lại.
9. Tiền bồi hoàn đã duyệt phải khác với giá trị yêu cầu và giá trị hàng tham chiếu; khoản đã trả phải có xác nhận riêng.
10. Dữ liệu muộn làm thay đổi kỳ đã chốt phải tạo điều chỉnh truy vết được, không làm mất bảng kê lịch sử.

### 9.3. Một số tiêu chí nghiệm thu theo tình huống

| Điều kiện đầu vào | Hành động/sự kiện | Kết quả cần thấy |
|---|---|---|
| W-209 có chỉ dẫn A1 nhận K1–K3, COD 1.800.000 | Xác nhận biên nhận 1.800.000 và bằng chứng nhận ba kiện | A1 giao một phần; chênh lệch người nhận bằng 0; K4 còn mở |
| Cùng mã sự kiện thu tiền đã xử lý | Thiết bị gửi lại sự kiện do mạng yếu | Tổng thực thu vẫn 1.800.000; không có dòng thu hoặc phí thứ hai |
| Bằng chứng giao một phần đã ghi nhận | Bản quét lên xe trước đó đến muộn | Không đổi kết quả thành giao đủ, không khôi phục COD gốc; sự kiện muộn vẫn truy vết được |
| Đã thu 1.800.000, đã nộp 1.750.000, quá hạn nộp | Chạy đối chiếu lúc 17:00 ngày D+1 | Hiển thị 50.000 chưa nộp quá hạn, chủ xử lý và nguồn tiền; không mở nợ cho người nhận |
| Cước cuối 65.000, phí thu hộ 9.000 được duyệt | Lập bảng kê trả từ 1.750.000 đã về | Phí 74.000, trả được 1.676.000 theo chính sách, nghĩa vụ còn 50.000 không bị xóa |
| Chỉ dẫn hợp lệ 1.800.000, chứng từ thu 2.100.000 | Đối chiếu tiền người nhận | Mở khoản thu thừa 300.000; không tự sửa số thực thu hoặc sinh chứng từ hoàn |
| K4 được tìm thấy, A1 đã thu đủ phần được nhận | Đề xuất giao K4 ở A2 | Yêu cầu chỉ dẫn A2; không thu lại phần K1–K3 và không tự tính bồi hoàn đã hoàn thành |
| Chỉ có bản quét cuối, thiếu xác nhận bàn giao đáng tin cậy | Người xử lý yêu cầu kết luận bên chịu mất hàng | Hồ sơ thể hiện thiếu bằng chứng, yêu cầu xác minh; không tự gán trách nhiệm cuối cùng |

Các tiêu chí này cần được điều chỉnh theo đúng hợp đồng, quyền phê duyệt và quy trình thực tế của doanh nghiệp, nhưng không nên bỏ yêu cầu tách hàng, tiền, phí và trách nhiệm.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gộp 300.000 giá trị K4 và 50.000 chưa nộp thành một khoản COD thiếu | Trộn nghĩa vụ hàng với tiền đã thu; có thể đòi lại tiền người nhận hoặc ghi nhận tổn thất trùng | Sai: một khoản nợ 350.000. Đúng: K4 còn mở, giá trị tham chiếu 300.000; tiền nội bộ chưa nộp 50.000; người nhận A1 không nợ |
| Chia COD đều theo số kiện được nhận | Mã kiện không mang giá trị thương mại bằng nhau; thu sai khi một kiện chứa hàng giá trị cao hơn | Nối kiện với dòng hàng, giá và phân bổ trả trước đã duyệt. W-209 nhận 3/4 kiện phải thu 1.800.000, không phải 2.100.000 × 3/4 |
| Sửa cước gốc về 65.000 rồi trừ thêm điều chỉnh 15.000 | Áp dụng cả phiên bản thay thế và dòng giảm cho cùng một quyết định, làm giảm phí hai lần | Chọn một cơ chế có dấu vết: giữ 80.000 và dòng giảm 15.000, hoặc dùng phiên bản phí cuối 65.000 thay thế có tham chiếu; kết quả cước chỉ là 65.000 |
| Sửa thực thu 2.100.000 thành 1.800.000 để bảng cân | Làm mất dấu 300.000 tiền thực có và nghĩa vụ hoàn cho người nhận | Giữ biên nhận gốc; mở thu thừa 300.000 và chỉ ghi thực hoàn khi có chứng từ hoàn xác nhận |
| Cộng lại tiền khi bản tin thu được gửi lại sau mất mạng | Nhầm số lần nhận bản tin với số giao dịch thu thật; COD và phí bị tăng giả | Đối chiếu mã sự kiện, mã biên nhận/giao dịch và phạm vi lần giao; ghi tác động một lần, giữ lịch sử bản tin lặp |
| Bản quét lên xe đến muộn làm kết quả quay về đang giao và khôi phục COD gốc | Dùng thứ tự tiếp nhận thay cho thời điểm nghiệp vụ và thẩm quyền chỉ dẫn; gây thu lại tiền | Lưu cả hai thời điểm, xét phạm vi và phiên bản; giữ kết quả giao một phần hợp lệ, chuyển xung đột sang ngoại lệ thay vì ghi đè |
| Gán bên làm mất hàng theo vị trí quét cuối | Bản quét không phải luôn là xác nhận nhận giữ của hai bên; có nguy cơ quy trách nhiệm sai | Đối chiếu bảng kê từng kiện, xác nhận bàn giao và điểm phát hiện thiếu; ghi đoạn cần điều tra, chỉ kết luận theo bằng chứng và thẩm quyền |

## Bài thực hành

Bốn bài dưới đây độc lập, không cộng dữ kiện với W-209 hoặc cộng các bài với nhau. Mọi số tiền là VND; các mức phí và cơ chế xử lý chỉ là chính sách giả định của từng bài.

1. **Tính COD từ phạm vi nhận.** Đơn `O-P1`, vận đơn `W-P1`, lần giao `A1` có K1 trị giá 420.000, K2 trị giá 360.000, K3 trị giá 220.000 theo danh sách đóng gói đã xác nhận. Người bán duyệt nhận K1–K2, phân bổ trả trước 180.000 cho đúng phần này, không điều chỉnh khác; khoản trả trước đã do người bán nhận, không qua COD. Có bằng chứng nhận K1–K2 và biên nhận tiền mặt 600.000; không hoàn. Cước cuối đã duyệt 45.000; phí thu hộ bằng 0,5% tiền thực thu hợp lệ. Người bán trả phí và đồng ý khấu trừ; toàn bộ tiền thực thu đã nộp xác nhận. **Đầu ra:** lập một dòng đối chiếu gồm giá trị phần nhận, COD phải thu, lệch với người nhận, tổng phí và nghĩa vụ COD ròng; nêu riêng tình trạng K3.

2. **Nhận lại dữ liệu ngoại tuyến.** Vận đơn `W-P2`, lần giao `A1` dự kiến hai kiện P1 và P2. Chỉ dẫn v2 có hiệu lực lúc 08:50, đã lưu trên thiết bị, cho phép giao P1 và thu 700.000; P2 còn chờ tìm. Chính sách cho phép thực hiện ngoại tuyến theo chỉ dẫn còn hiệu lực này. Sự kiện `E-21` kèm biên nhận `R-21` xác nhận nhận P1, thu 700.000 lúc 09:10; máy chủ nhận lúc 10:00. Lúc 10:02 nhận lại đúng `E-21 / R-21`. Lúc 10:03 mới nhận bản quét hai kiện lên xe xảy ra lúc 08:20. Không có giao dịch thu khác. **Đầu ra:** ghi kết quả lần giao, tổng thực thu và trạng thái P2 sau ba lần tiếp nhận; viết ba quy tắc nghiệm thu cho bản tin lặp, sự kiện muộn và hồ sơ ngoại tuyến.

3. **Hoàn tiền có chứng từ và nộp thiếu.** Ở `W-P3 / A1`, chỉ dẫn hợp lệ cho phần hàng đã nhận là 800.000, không trả trước. Nhân viên thu nhầm 1.000.000, sau đó chính nhân viên hoàn 200.000 cho người nhận và có chứng từ hoàn xác nhận. Nhân viên nộp 750.000, đã xác nhận, không có khoản bàn giao tiền khác. Cước cuối duyệt 50.000; phí thu hộ bằng 1% tiền hàng giữ lại hợp lệ sau hoàn, không có mức tối thiểu. Người bán chịu phí, cho khấu trừ; chỉ trả từ tiền đã về, không ứng trước. Bộ phận thanh toán đã trả toàn bộ số có thể trả sau phí và giao dịch thành công. **Đầu ra:** tính lệch với người nhận, tiền nhân viên phải nộp/chưa nộp, tổng phí, nghĩa vụ ròng, đã trả và còn phải trả người bán. Nêu hai chứng từ tiền bắt buộc để không tính sai trách nhiệm nhân viên.

4. **Điều chỉnh sau kỳ chốt và trách nhiệm chưa rõ.** `W-P4 / A1` dự kiến P1 trị giá 600.000 và P2 trị giá 400.000. Chỉ dẫn v2 cho giao P1, COD 600.000; người nhận đã nhận P1, trả đủ 600.000 và nhân viên đã nộp đủ. Tại kỳ D, cước 60.000 và phí thu hộ 3.000 đã duyệt, khấu trừ đúng thỏa thuận của người bán; đã trả thành công 537.000. Ngày D+1 có quyết định giảm cước còn 45.000, phí thu hộ vẫn 3.000; chưa trả thêm. P2 chỉ có bản quét xuất kho, bảng kê xác nhận giữa kho và nhân viên chỉ ghi P1; chưa có chứng cứ nhận giữ P2 tiếp theo, chưa có kết luận bồi hoàn. Không được thu phí hoàn khi chưa có hàng hoàn. **Đầu ra:** lập bảng trạng thái bốn sổ, tính dòng điều chỉnh phí và nghĩa vụ trả bổ sung; nêu đoạn cần xác minh. Viết ba tiêu chí Given–When–Then cho điều chỉnh sau kỳ chốt, kết luận trách nhiệm và đề xuất giao P2 nếu tìm lại được.

<details>
<summary>Đáp án gợi ý bài thực hành (1–4)</summary>

1. **Bài 1:** Giá trị phần nhận = 420.000 + 360.000 = **780.000**. COD phải thu = 780.000 − 180.000 = **600.000**; lệch = 600.000 − 0 − 600.000 = **0**. Phí thu hộ = 3.000, tổng phí = **48.000**, nghĩa vụ COD ròng = 600.000 − 48.000 = **552.000**. Đây là nghĩa vụ từ tiền thu hộ, không bao gồm khoản trả trước do người bán đã nhận. K3 trị giá 220.000 chưa được nhận, cần chỉ dẫn xử lý riêng; không chia đều giá trị theo ba mã kiện hoặc thu tiền K3 ở A1.

2. **Bài 2:** A1 giao một phần, P1 đã nhận; tổng thực thu là **700.000**, P2 vẫn chờ tìm. Ba quy tắc nghiệm thu: (a) nhận lại đúng E-21/R-21 thì không thêm khoản thu hoặc tăng số kiện nhận vì cùng một giao dịch đã có tác động; (b) bản quét 08:20 đến lúc 10:03 chỉ bổ sung lịch sử, không hủy kết quả 09:10 hoặc phục hồi COD khác; (c) hồ sơ ngoại tuyến phải giữ liên kết W-P2/A1, v2, thời điểm thực hiện và bằng chứng thu/nhận, rồi kiểm tra hợp lệ và trùng khi đồng bộ. Ở đây v2 được phép dùng ngoại tuyến, nên mất mạng không tự biến giao dịch thành không được phép.

3. **Bài 3:** Tiền thuần = 1.000.000 − 200.000 = **800.000**, lệch người nhận **0**. Nhân viên phải nộp **800.000** vì chính người này đã chi hoàn có chứng từ; đã nộp 750.000 nên chưa nộp **50.000**. Phí thu hộ = 8.000, tổng phí = **58.000**. Nghĩa vụ ròng = 800.000 − 58.000 = **742.000**; đã trả = 750.000 − 58.000 = **692.000**; còn phải trả **50.000**. Hai chứng từ quyết định ở chặng này là xác nhận hoàn 200.000 do nhân viên chi và xác nhận nộp 750.000 được phân bổ cho W-P3. Nếu chỉ có yêu cầu hoàn mà chưa thực hoàn, không được trừ 200.000 khỏi nghĩa vụ nộp; biên nhận thu gốc 1.000.000 vẫn phải lưu để truy vết.

4. **Bài 4:** Cước giảm **15.000**; giữ bảng kê kỳ D nguyên trạng và lập dòng điều chỉnh giảm phí 15.000, dẫn về quyết định và khoản cước gốc. Phí cuối còn 45.000 + 3.000 = **48.000**; nghĩa vụ COD ròng mới = 600.000 − 48.000 = **552.000**; đã trả 537.000 nên còn **15.000** cần trả bổ sung, không phải tiền nhân viên chưa nộp.

   | Sổ | Kết quả tại D+1 |
   |---|---|
   | Hàng | P1 đã nhận, P2 chưa rõ vị trí; không ghi đã giao đủ hoặc đã hoàn |
   | COD | Người nhận và nhân viên không còn lệch ở chặng thu/nộp; người bán còn phải nhận 15.000 do điều chỉnh phí |
   | Phí | Kỳ D đã chốt 63.000; có điều chỉnh −15.000 tham chiếu kỳ gốc, phí cuối 48.000; chưa coi đã trả phần giảm |
   | Trách nhiệm | P2 đang xác minh, chưa có bồi hoàn được duyệt; không kết luận chỉ từ quét xuất kho |

   Cần kiểm tra P2 tại kho xuất và khâu bàn giao ra tuyến: chưa có xác nhận người nhận giữ P2 nên chưa thể gán mất hàng cho nhân viên. Ba tiêu chí mẫu:
   - **Given** bảng kê D đã trả 537.000 và có quyết định giảm cước, **When** ghi điều chỉnh D+1, **Then** giữ lịch sử D, tổng phí cuối 48.000 và hiển thị 15.000 còn phải trả đến khi có xác nhận xử lý/thanh toán hợp lệ.
   - **Given** P2 chỉ có bản quét, thiếu xác nhận bàn giao, **When** yêu cầu chốt bên chịu mất hàng, **Then** giữ trạng thái chưa đủ bằng chứng và yêu cầu xác minh, không tự tạo quyết định bồi hoàn.
   - **Given** P2 được tìm lại và P1 đã thu đủ, **When** đề xuất giao tiếp P2, **Then** yêu cầu chỉ dẫn cho A2 và COD riêng của P2 theo phê duyệt; không thu lại 600.000 của A1 hoặc tự sinh phí hoàn/giao lại.

</details>

## Câu hỏi tự kiểm tra

Dùng riêng dữ kiện của tình huống W-209 chính cho câu 1–4, chưa áp dụng các biến thể ở mục 8. Câu 5–6 kiểm tra nguyên tắc chung.

1. Vì sao không được ghi 350.000 là “COD còn thiếu” bằng cách cộng giá trị K4 và tiền chưa nộp?
2. Nếu nhân viên nộp bổ sung 50.000 và giao dịch được xác nhận, ba số nào ở chặng tiền cần cập nhật? Phần hàng K4 có tự đóng không?
3. Nếu chưa có phê duyệt cước giảm từ 80.000 xuống 65.000, số 65.000 được xuất hiện với vai trò nào? Có đủ căn cứ dùng nó để chốt thanh toán không?
4. Nếu chỉ có ảnh người nhận cầm K1, K2 và K3 mà không có liên kết rõ với lần giao và xác nhận phạm vi nhận, còn thiếu gì để kết luận giao một phần đáng tin cậy?
5. Vì sao “đủ mã kiện đã quét” không tương đương “đủ sản phẩm được chấp nhận”? Đơn vị đối chiếu nào phải bổ sung khi khiếu nại thiếu hàng bên trong kiện?
6. Giảm COD, giảm phí và bồi hoàn hàng thiếu có thay thế được cho nhau không? Điều gì phải được ghi riêng nếu có thỏa thuận bù trừ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra (1–6)</summary>

1. K4 trị giá 300.000 là hàng chưa nhận và đã được loại khỏi chỉ dẫn COD A1. Khoản 50.000 là tiền của phần đã nhận, đã thu nhưng chưa nộp. Hai khoản khác bản chất và khác nghĩa vụ xử lý; cộng chúng thành COD thiếu sẽ quy sai nghĩa vụ tiền cho người nhận.
2. Tổng đã nộp tăng lên **1.800.000**, chưa nộp về **0**, số có thể trả người bán tăng thêm **50.000** theo chính sách đã nêu. Chỉ khi thực trả được xác nhận mới tăng tổng đã trả lên 1.726.000 và đưa còn phải trả về 0. K4 vẫn phải xử lý độc lập vì nộp tiền không chứng minh kết quả hàng hóa.
3. 65.000 khi chưa duyệt chỉ là mức đề xuất/tạm tính theo quy trình, không mặc nhiên là phí cuối. Cách giữ tiền hoặc chốt phần không tranh chấp phải theo chính sách, không tự quyết bằng mục tiêu làm bảng kê cân; chưa đủ căn cứ dùng mức đề xuất như phí cuối để chốt thanh toán.
4. Cần định danh phạm vi, lần giao, nguồn và thời điểm bằng chứng; đối chiếu danh sách hàng/kiện và xác nhận nhận một phần theo quy trình, cùng chỉ dẫn hợp lệ cho phạm vi đó. Ảnh hỗ trợ không thay thế mọi điều kiện xác nhận và không tự chứng minh nội dung bên trong các kiện.
5. Mã kiện là đơn vị vật lý được quét, còn sản phẩm và số lượng nhận nằm ở dòng hàng. Khi khiếu nại thiếu bên trong phải đối chiếu dòng hàng/số lượng theo danh sách đóng gói với kiểm đếm, niêm phong và bằng chứng nhận/mở kiện phù hợp; quét đủ kiện không tự chứng minh đóng đủ hàng.
6. Không: giảm COD thay đổi nghĩa vụ thu tiền hàng, giảm phí thay đổi giá dịch vụ, còn bồi hoàn xử lý tổn thất theo quyết định hợp lệ. Nếu được phép bù trừ, vẫn phải lưu các nghĩa vụ gốc, bên có quyền/nghĩa vụ, số tiền bù trừ, căn cứ phê duyệt và kết quả thanh toán riêng để không đếm trùng hoặc xóa dấu vết.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng đối chiếu có phạm vi đơn hàng, vận đơn, lần giao, kiện/dòng hàng và thời điểm chốt xác định được.
- [ ] Phạm vi hàng nhận/từ chối/chưa giao khớp chỉ dẫn được duyệt và bằng chứng giao hàng; không suy giao đủ từ quét đủ.
- [ ] COD gốc và hiện hành có phiên bản, hiệu lực và người duyệt; phân bổ trả trước không vượt khoản có thật hoặc lặp giữa các lần giao.
- [ ] Công thức phải thu, thực thu và thực hoàn dùng cùng phạm vi, đơn vị tiền; chứng từ hoàn phân biệt với yêu cầu hoàn chưa thực hiện.
- [ ] Khoản tiền đã nộp có xác nhận và phân bổ không trùng/không vượt tiền thật; nộp thiếu không tạo nợ mới cho người nhận đã trả đủ.
- [ ] Từng khoản phí có bên trả, cơ sở tính, bản duyệt và quyền khấu trừ; một điều chỉnh không vừa sửa gốc vừa giảm thêm lần nữa.
- [ ] Nghĩa vụ ròng, tiền đã trả và còn phải trả người bán thể hiện riêng; kỳ đã chốt chỉ thay đổi qua điều chỉnh truy vết được.
- [ ] Thử gửi lại bản tin và đảo thứ tự đến: không tăng hàng/tiền, không phục hồi COD gốc; hồ sơ ngoại tuyến giữ đúng phiên bản chỉ dẫn và bằng chứng.
- [ ] Phần hàng thiếu có chuỗi bàn giao, đoạn cần xác minh và chủ xử lý; giá trị tham chiếu, yêu cầu bồi hoàn và khoản duyệt không bị đồng nhất.
- [ ] Điều kiện đóng kiểm tra riêng hàng, COD, phí và trách nhiệm; khoản chưa nộp, chưa hoàn hoặc chưa trả có người phụ trách và hạn xử lý, không bị xóa bởi trạng thái chung.

## Kết luận

Đối chiếu đơn giao thiếu bắt đầu từ phạm vi hàng thực nhận và chỉ dẫn hợp lệ, không bắt đầu từ việc làm cho bảng tiền hết lệch. Sau đó mới kiểm tra riêng COD với người nhận, tiền nộp nội bộ, phí được duyệt và tiền trả người bán. Trách nhiệm hàng thiếu cần chuỗi bàn giao và bằng chứng; trách nhiệm về tiền cần chứng từ và đường đi tiền.

Một kết quả đối chiếu tốt phải trả lời được: **phần nào đã xong, phần nào còn mở, lệch ở chặng nào, ai đang xử lý và dựa trên bằng chứng gì**. Bảng kê cân là cần thiết, nhưng không thay thế việc xác nhận hàng, tiền và trách nhiệm đúng bản chất.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)  
   Tra cứu cấu trúc và ngữ nghĩa sự kiện truy vết để mô tả đối tượng, thời điểm, địa điểm và bước nghiệp vụ trong nhật ký quét; không dùng sự kiện quét thay thế biên nhận tiền hoặc quyết định trách nhiệm.
2. [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability)  
   Tra cứu yêu cầu dữ liệu truy vết và liên kết sự kiện qua chuỗi cung ứng, hỗ trợ thiết kế chuỗi bàn giao và xác định khoảng thiếu bằng chứng khi một phần hàng không đến nơi.
3. [UNECE/UN/CEFACT — danh mục chuẩn trao đổi dữ liệu thương mại](https://unece.org/trade/uncefact)  
   Tra cứu UN/EDIFACT với thông điệp DESADV (thông báo gửi hàng), RECADV (thông báo nhận hàng) và REMADV (thông báo thanh toán) để tham khảo cách tách phạm vi hàng gửi, hàng nhận và khoản thanh toán khi lập bảng đối chiếu.

Các nguồn trên hỗ trợ mô hình dữ liệu và chứng từ, không ấn định mức phí, cơ chế ứng trước hay mức bồi hoàn cho các ví dụ. Khi áp dụng, phải dùng thêm hợp đồng dịch vụ, biểu phí, quy trình COD và phân quyền đã được doanh nghiệp phê duyệt.
