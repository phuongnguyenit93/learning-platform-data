# Bộ đặt đồng thời chỗ cuối và đặt lặp từ nhiều kênh

> **Trọng tâm bài học:** Lập và nghiệm thu ma trận kết quả mong đợi cho LH7, trong đó YC1 được chấp nhận theo thứ tự giảng viên, còn bản lặp chính xác từ kênh B dẫn về cùng xác nhận. **Nguyên tắc cốt lõi:** Đếm đối tượng nghiệp vụ theo từng mốc, không đếm số phiếu hoặc số kênh thành lịch hẹn hay lượt khám mới; đổi phòng cũng không loại bỏ xung đột M1/T09.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Ghi đúng dữ kiện đầu vào và thứ tự xét của tình huống LH7.
2. Giải thích vì sao YC1 được chấp nhận nhưng YC2 không được chấp nhận dù chọn phòng khác.
3. Chỉ ra bản lặp chính xác từ kênh B phải dùng lại xác nhận LH7 và không phân bổ thêm.
4. Điền độc lập ma trận nghiệm thu, tách mốc kết thúc đặt lịch có một LH7 khỏi mốc tiếp nhận giả lập có đúng một LK7.
5. Phân biệt khử trùng lần đặt với gộp hồ sơ người bệnh, tạo chỉ định hoặc điều chỉnh kết quả, đồng thời chỉ ra thông tin quyền xem mà bộ đề chưa cung cấp.

## 1. Phạm vi của bộ dữ liệu

Bài này dùng **ma trận nghiệm thu trên giấy** để phân biệt hai hiện tượng dễ bị đánh đồng trong nghiệp vụ đặt lịch y tế:

- Hai ý định đặt khác nhau cùng muốn sử dụng một nguồn lực tại cùng một mốc quy ước.
- Một ý định đặt đã được chấp nhận xuất hiện nguyên vẹn lần nữa từ kênh khác.

Hiện tượng thứ nhất cần đối chiếu xung đột của bộ dữ liệu. Hiện tượng thứ hai phải dẫn về cùng xác nhận, không tạo thêm lịch hẹn hoặc lượt khám. Cụm từ “đặt đồng thời” ở đây chỉ là nhãn tình huống học tập: giảng viên cung cấp sẵn thứ tự xét các phiếu giấy. Người học không thực hiện thử nghiệm đồng thời trên hệ thống.

> **Giới hạn thực hành:** Tất cả mã trong bài là nhãn giả lập. T09 không phải giờ hẹn thực; P1, NS1, M1 không đại diện phòng, nhân sự hay thiết bị đang hoạt động. Bài chỉ kiểm tra kết quả của một quy tắc phân bổ đã cho trên giấy, không đưa ra quyết định về tiếp nhận thực tế, nhân sự, chăm sóc, viện phí hay bảo hiểm. Không gửi yêu cầu thật hoặc thao tác trên hệ thống đang vận hành.

## 2. Không trộn các loại đối tượng

Trong phạm vi BUSINESS_DOMAIN_HEALTHCARE, một lần xuất hiện trên kênh đặt lịch không đồng nghĩa với một đối tượng nghiệp vụ mới.

| Đối tượng | Vai trò trong bài | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Chỉ là bối cảnh định danh nếu giảng viên cần bổ sung trong bài học khác | Hai phiếu giống nhau không cho phép tự gộp hồ sơ người bệnh |
| Phiếu đặt trên giấy | Biểu diễn một ý định đặt hoặc một bản lặp chính xác của ý định đó | Số phiếu không phải số lịch hẹn đã được chấp nhận |
| Lịch hẹn LH7 | Lịch hẹn/chỗ giấy duy nhất được phân bổ cho YC1 trong tình huống | Xác nhận lịch hẹn không tự tạo một lượt khám ở bước đặt lịch |
| Lượt khám LK7 | Đối tượng duy nhất của bước đối chiếu tiếp nhận giả lập sau khi đặt lịch | Mỗi kênh xác nhận không được tạo một lượt khám khác |
| Chỉ định dịch vụ | Không có dữ kiện chỉ định trong bộ này | Không phát sinh chỉ định chỉ vì một phiếu đặt được chấp nhận |
| Kết quả dịch vụ | Không có dữ kiện kết quả trong bộ này | Không tạo, sửa hoặc diễn giải kết quả từ trạng thái đặt lịch |

Người học cần giữ hai mốc riêng: **kết thúc xét đặt lịch** và **kết thúc tiếp nhận giả lập**. Ở mốc thứ nhất, LH7 đã có nhưng chưa có LK7 do chính bước đặt lịch tạo ra. Ở mốc thứ hai, bộ kết quả hoàn chỉnh có đúng LK7 liên kết với LH7. Đây là hai bước của cùng tình huống, không phải hai lượt khám độc lập.

**Ranh giới quyền xem:** Kênh A và kênh B chỉ là nhãn xuất hiện của phiếu giấy. Việc bản lặp nhận cùng xác nhận LH7 không chứng minh hai kênh có cùng quyền xem hồ sơ, lượt khám, chỉ định hay kết quả. Bộ đề không cấp các quyền đó; người học chỉ đối chiếu nhãn và kết quả giả lập đã được cung cấp, không suy ra quyền truy cập nào từ quan hệ đặt lặp.

## 3. Dữ kiện cố định của tình huống LH7

### 3.1. Các nhãn được sử dụng

| Nhãn | Nghĩa trong bộ thực hành |
|---|---|
| T09 | Một mốc quy ước duy nhất trên giấy; không quy đổi sang ngày hoặc giờ thực |
| P1 | Nhãn phòng giả lập của chỗ LH7 |
| NS1 | Nhãn thành phần nhân sự giả lập mà chỗ LH7 cần cùng lúc |
| M1 | Nhãn thành phần thiết bị giả lập mà chỗ LH7 cần cùng lúc |
| LH7 | Chỗ giấy cuối cùng tại T09, cần đồng thời P1, NS1 và M1 |
| YC1 | Ý định đặt được giảng viên cho xét trước và được chấp nhận |
| YC2 | Ý định đặt khác, cũng cần M1 tại T09 nhưng ở một phòng khác P1 |
| LK7 | Lượt khám giả lập duy nhất liên kết với LH7 ở bước tiếp nhận trên giấy |
| Kênh A, kênh B | Hai nhãn nguồn tiếp nhận phiếu, không phải địa chỉ hay dịch vụ thật |

Để dễ đọc bảng, phòng khác của YC2 được ghi là **P2**. Đây chỉ là tên gọi trong bài cho “phòng khác P1”, không phải một địa điểm thực. Không cần bổ sung mã nhân sự hoặc loại dịch vụ cho YC2: dữ kiện đủ để từ chối theo bộ đề là **YC2 cùng dùng M1 tại T09**.

### 3.2. Quy tắc do giảng viên cung cấp

1. Ban đầu chỗ LH7 tại T09 chưa được phân bổ. Bộ ba P1, NS1, M1 của chỗ này còn khả dụng trong tình huống giấy.
2. LH7 cần **cả ba** thành phần tại T09. Không xét việc “giữ được phòng trước rồi tính M1 sau”.
3. Giảng viên đã quy định YC1 được xét trước YC2; YC1 là ý định thắng trong bộ đề này.
4. Sau khi YC1 được chấp nhận, bản lặp chính xác của YC1 đến từ kênh khác phải dẫn về **cùng xác nhận LH7**.
5. YC2 là ý định đặt khác, không phải bản lặp của YC1. YC2 ở phòng khác nhưng vẫn cần M1 tại T09 nên bị từ chối theo tình huống đã cho.
6. Khi đối chiếu tiếp nhận giả lập hoàn tất, chỉ có **một LK7** liên kết với LH7. Việc nhìn thấy cùng xác nhận ở hai kênh không tạo thêm lượt khám.

Đây là kết quả mong đợi cố định, không phải đề bài để chọn ai nên được ưu tiên trong cơ sở y tế thực. Không dùng tính khẩn cấp, loại bệnh, địa vị người bệnh hoặc đánh giá nhân sự để thay đổi người thắng.

### 3.3. Thứ tự phiếu giấy

| Thứ tự giảng viên cho | Phiếu được đọc | Quan hệ với phiếu trước | Dữ kiện cần giữ |
|---:|---|---|---|
| 1 | YC1 từ kênh A | Ý định đặt đầu tiên | LH7, T09, P1 + NS1 + M1 |
| 2 | Bản lặp chính xác của YC1 từ kênh B | Vẫn là cùng ý định YC1; sự trùng khớp đã được giảng viên xác định | Dùng lại xác nhận LH7, không phân bổ lại |
| 3 | YC2 | Ý định đặt khác | T09, phòng P2 khác P1, vẫn cần M1 |

Không suy ra “bản lặp chính xác” chỉ từ việc hai phiếu có cùng tên người bệnh, cùng mốc hoặc cùng phòng. Trong bài này, quan hệ lặp đã được xác định trong dữ kiện. Nếu một bộ đề khác không cho quan hệ đó, người học không được tự khẳng định hai ý định là một.

### 3.4. Sơ đồ các bằng chứng đầu ra cần đối chiếu

```mermaid
flowchart TD
    A["Bộ đề: LH7 cần P1, NS1, M1 tại T09"] --> B["YC1 thắng theo thứ tự giảng viên"]
    B --> C["Xác nhận duy nhất LH7 cho YC1"]
    D["Bản lặp chính xác YC1 từ kênh B"] -->|"Cùng kết quả, không phân bổ thêm"| C
    C --> E["M1 tại T09 đã được phân bổ cho LH7"]
    F["YC2: phòng khác nhưng vẫn cần M1 tại T09"] --> G["Kết quả YC2: không chấp nhận"]
    E -->|"Bằng chứng xung đột"| G
    C --> H["Mốc kết thúc đặt lịch: một LH7"]
    G --> H
    H -->|"Mốc tiếp nhận giả lập riêng"| I["Bộ kết quả hoàn chỉnh: một LK7 liên kết LH7"]
```

Các mũi tên chỉ quan hệ giữa dữ kiện và kết luận để chấm bài trên giấy. Sơ đồ không mô tả thuật toán xử lý đồng thời hoặc cách vận hành một hệ thống đặt lịch.

## 4. Tách hai câu hỏi trước khi điền kết quả

### 4.1. Câu hỏi về quan hệ giữa các phiếu

Trước hết, xác định phiếu đang xét là:

- Ý định YC1 chưa được xử lý.
- Bản lặp chính xác của YC1 đã có xác nhận.
- Ý định khác là YC2.

Bản lặp chính xác của YC1 không phải một người đặt mới cạnh tranh với YC1. Vì vậy, câu trả lời cho bản lặp không phải “chỗ đã hết, từ chối”. Người học phải tìm lại **kết quả đã có của cùng ý định**.

Ngược lại, YC2 không trở thành bản lặp chỉ vì cũng có T09 và M1. Bộ đề nói rõ đây là ý định khác. Dùng lại xác nhận LH7 cho YC2 sẽ làm sai chủ thể của xác nhận và che mất xung đột cần kiểm tra.

### 4.2. Câu hỏi về sự khả dụng của bộ thành phần

Khi xét ý định đặt mới, cần nhìn đủ bộ thành phần của chỗ, không chỉ nhìn phòng.

- Với YC1 theo thứ tự đã cho, P1, NS1, M1 tại T09 đều chưa được phân bổ trong bộ đề. YC1 được chấp nhận cho LH7.
- Sau đó M1 tại T09 đã thuộc phân bổ của LH7.
- YC2 chọn P2 không giải phóng M1. Do vẫn cần M1 tại T09, YC2 không được chấp nhận.

Kết luận này không nói rằng M1 chỉ có một công suất trong mọi cơ sở y tế. **Bộ thực hành quy định M1 tại T09 chỉ được phân bổ cho một lịch hẹn trong tình huống này.** Không mang giả định ấy thành hướng dẫn khai thác thiết bị hoặc bố trí nhân sự ngoài bài học.

## 5. Sản phẩm mẫu: ma trận nghiệm thu đầu-cuối

**Bối cảnh và đầu vào:** Giảng viên đưa ba phiếu theo mục 3.3, bộ P1, NS1, M1 tại T09 ban đầu khả dụng cho LH7, YC1 thắng; sau phần đặt lịch có mốc tiếp nhận giả lập riêng liên kết LK7 với LH7. Sản phẩm nộp là ma trận A1–A4 dưới đây cùng bảng mốc ở mục 6 và kết luận nghiệm thu, không phải một lần thử đặt lịch thật.

Người học có thể che các cột “Kết quả mong đợi” và “Trạng thái sau” để tự điền, sau đó mở lại để đối chiếu. Không biến bảng này thành thao tác gửi dữ liệu tới bất kỳ hệ thống nào.

| Dòng | Trạng thái trước | Phiếu được xét | Kết quả mong đợi | Trạng thái sau |
|---|---|---|---|---|
| A1 | LH7 chưa được phân bổ; P1, NS1, M1 tại T09 còn khả dụng trên giấy | YC1 từ kênh A, theo thứ tự giảng viên | Chấp nhận YC1; ghi xác nhận gốc LH7 với T09 và bộ P1, NS1, M1 | Một LH7 được phân bổ cho YC1; không có lịch hẹn thứ hai |
| A2 | YC1 đã có xác nhận LH7 | Bản lặp chính xác YC1 từ kênh B | Dùng lại cùng xác nhận LH7; không đánh giá bản lặp như một ý định đặt mới | Vẫn một LH7; bộ phân bổ giữ nguyên |
| A3 | M1 tại T09 đã được phân bổ cho LH7 | YC2 tại T09, phòng P2, cũng cần M1 | Không chấp nhận YC2 trong tình huống; lý do là M1/T09 đã được phân bổ | Vẫn chỉ LH7; không có lịch hẹn cho YC2 |
| A4 | Hoàn tất ba dòng trên | Đối chiếu danh sách lịch hẹn của bộ đề | YC1 gắn với LH7; hai kênh cùng chỉ tới xác nhận đó; YC2 không có lịch hẹn được chấp nhận | Tổng lịch hẹn được chấp nhận bằng một |

### Điểm thiết kế của sản phẩm nghiệm thu

1. **Ghi cả trạng thái trước và sau:** Nhờ đó người chấm thấy bản lặp không tăng số lịch hẹn và YC2 không chiếm thêm thành phần, thay vì chỉ thấy những chữ “chấp nhận” hoặc “từ chối” rời rạc.
2. **Gắn mỗi kết luận với dữ kiện đủ:** A2 dựa vào quan hệ lặp chính xác đã cho; A3 dựa vào M1/T09. Cách trình bày này tránh dùng lý do không có trong đề như YC2 thiếu NS1 hoặc cần được ưu tiên hơn.
3. **Tách kết quả đặt lịch khỏi lượt khám:** A4 chỉ chốt một LH7. Bảng mục 6 mới chốt một LK7 tại mốc tiếp nhận giả lập riêng, nên hai kênh không bị biến thành hai lượt khám.
4. **Không biến tham chiếu thành quyền xem:** Cùng xác nhận chỉ chứng minh cùng lịch hẹn trong bộ giấy. Nó không mở rộng quyền xem hồ sơ hay kết quả chưa được bộ đề cho phép.

### Tiêu chí chấp nhận và nhánh biên

| Mã | Với dữ kiện đã cho | Khi đối chiếu trên giấy | Đầu ra đủ để chấp nhận bài làm |
|---|---|---|---|
| N1 | LH7 còn khả dụng, cần P1, NS1, M1/T09; YC1 được xét trước | Đọc dòng A1 | Xác nhận LH7 cho YC1, ghi đủ bộ ba; số lịch hẹn từ không lên một |
| N2 | YC1 đã có LH7; kênh B mang bản lặp chính xác | Đọc dòng A2 | Vẫn LH7 của YC1, không thêm phân bổ hoặc lịch hẹn; không từ chối bản lặp vì hết chỗ |
| N3 | M1/T09 đã thuộc LH7; YC2 khác phòng nhưng cần M1/T09 | Đọc dòng A3 | YC2 không được chấp nhận, nêu đúng xung đột M1/T09; không gán LH7 của YC1 cho YC2 |
| N4 | Ba phiếu đã đối chiếu xong, chưa tới mốc tiếp nhận giả lập | Chốt dòng A4 | Một LH7, chưa phát sinh LK7 từ chính bước đặt lịch |
| N5 | Đã hoàn tất mốc tiếp nhận giả lập riêng cho LH7 | Chốt bảng mục 6 | Một LK7 liên kết LH7; hai dòng theo kênh vẫn chỉ tham chiếu cùng đối tượng |

**Nhánh ngoại lệ nằm trong bộ đề:** Ở A2, chỗ đã được phân bổ nhưng phiếu là bản lặp chính xác của YC1, nên kết quả là cùng xác nhận LH7, không phải từ chối một ý định mới. Ở A3, khác phòng vẫn không đủ điều kiện chấp nhận vì M1/T09 bị trùng. Cả hai nhánh đều giữ nguyên người thắng đã cho.

**Biên về thiếu minh chứng:** Nếu bản bài làm chỉ viết “có hai xác nhận” mà không cho biết chúng cùng tham chiếu LH7 hay là hai lịch hẹn khác nhau, chưa thể kết luận bài đạt. Cần đối chiếu lại mã tham chiếu với dữ kiện gốc; không sáng tác mã lịch hẹn để lấp chỗ thiếu.

### Cách đọc kết quả ở A2

“Cùng xác nhận” phải giữ nguyên **ý nghĩa nghiệp vụ**:

- Cùng lịch hẹn LH7.
- Cùng ý định được chấp nhận là YC1.
- Cùng T09 và bộ P1, NS1, M1.
- Không xuất hiện việc phân bổ bổ sung hoặc lượt khám mới chỉ vì khác kênh.

Dòng A2 có thể được ghi nhận là một lần xuất hiện khác của cùng ý định để người học lần theo nguồn kênh. Lần xuất hiện đó không phải lịch hẹn mới. Trong ma trận, tách “lần xuất hiện phiếu” khỏi “đối tượng nghiệp vụ được chấp nhận” sẽ tránh cách đếm nhầm hai phiếu thành hai lịch hẹn.

### Cách đọc kết quả ở A3

P2 chỉ chứng minh YC2 khác phòng với YC1. P2 không chứng minh YC2 có đủ mọi thành phần cần thiết. Minh chứng đủ của việc không chấp nhận là:

1. YC1 đã được chấp nhận trước theo thứ tự đề bài.
2. LH7 đã phân bổ M1 tại T09.
3. YC2 cũng cần M1 tại T09.
4. Bộ đề không cho phép phân bổ M1/T09 lần thứ hai.

Không bổ sung lý do thiếu NS1 cho YC2, vì bộ dữ kiện không nói YC2 cần NS1. Cũng không tự chuyển YC2 sang mốc khác, thiết bị khác hoặc cơ sở khác. Đó là thay đổi tình huống, không phải nghiệm thu tình huống đang có.

## 6. Đối chiếu riêng lượt khám LK7

Đặt lịch và tiếp nhận là hai bước khác nhau. Để kiểm tra trùng lượt khám mà không trộn hai bước, bộ thực hành dùng thêm mốc **tiếp nhận giả lập trên giấy** sau phần đặt lịch.

| Mốc đối chiếu | Lịch hẹn được chấp nhận | Lượt khám của tình huống | Điều cần chứng minh |
|---|---|---|---|
| Sau A1–A4, chưa làm bước tiếp nhận giả lập | LH7 | Chưa tạo lượt khám từ chính các phiếu đặt | Không tự coi mỗi xác nhận lịch hẹn là một lượt khám |
| Khi hoàn thành bước tiếp nhận giả lập đã quy ước cho LH7 | LH7 | LK7 | LK7 liên kết về đúng LH7 |
| Khi đối chiếu cả hai kênh trong bộ kết quả hoàn chỉnh | Vẫn LH7 | Vẫn LK7 | Cả hai cách nhìn xác nhận cùng dẫn về một lịch hẹn và một lượt khám |
| Khi tìm đối tượng được tạo cho YC2 trong bộ kết quả | Không có lịch hẹn được chấp nhận cho YC2 | Không có lượt khám phát sinh từ YC2 | Phiếu không được chấp nhận không tạo thêm đối tượng trong tình huống |

Mốc cuối của bộ thực hành phải có **đúng một LK7**, không phải một LK7 cho kênh A và một lượt khám khác cho kênh B. Việc LK7 xuất hiện hai lần trong báo cáo theo kênh cũng chưa chứng minh có hai lượt khám: người học phải xem đó là hai dòng tham chiếu tới cùng LK7 hay hai đối tượng khác nhau.

**Kết luận mẫu để nộp:** Ba lần xuất hiện phiếu gồm YC1 kênh A, bản lặp YC1 kênh B và YC2 dẫn tới hai ý định đặt, nhưng chỉ một lịch hẹn được chấp nhận là LH7 cho YC1. Bản lặp không phân bổ thêm; YC2 không có lịch hẹn riêng do xung đột M1/T09. Tại mốc tiếp nhận giả lập hoàn tất có đúng một LK7 liên kết LH7. Đây là kết quả cố định của bộ đề, không phải quy tắc ưu tiên hoặc quy tắc một lịch hẹn luôn tương ứng một lượt khám trong thực tế.

Không đưa LK2 hoặc dữ liệu của bài học khác vào tổng của tình huống LH7. Không sử dụng những mã không có nghĩa được cung cấp để suy đoán người bệnh, thứ tự ưu tiên hoặc quyền lợi tài chính.

## 7. Các bất biến cần nhìn thấy trong bài làm

“Bất biến” ở đây là điều phải còn đúng qua các dòng của ma trận, không phải một kỹ thuật triển khai.

| Mã kiểm tra | Nội dung phải giữ | Minh chứng trên giấy |
|---|---|---|
| B1 | YC1 thắng theo đúng thứ tự giảng viên | A1 ghi YC1 được chấp nhận cho LH7 |
| B2 | Bộ P1, NS1, M1 tại T09 được xét cùng nhau cho LH7 | Không có trạng thái LH7 được xác nhận nhưng còn bỏ ngỏ M1 hoặc NS1 |
| B3 | Bản lặp chính xác không tạo phân bổ mới | A2 dẫn về xác nhận LH7 và không tăng số lịch hẹn |
| B4 | Đổi phòng không giải quyết xung đột M1/T09 | A3 không chấp nhận YC2 dù phòng P2 khác P1 |
| B5 | Phiếu bị từ chối không chiếm thêm bộ thành phần | Trạng thái sau A3 giữ nguyên phân bổ của LH7 |
| B6 | Lịch hẹn và lượt khám không bị nhập làm một | Bảng mốc tách đặt lịch khỏi tiếp nhận giả lập |
| B7 | Một LH7 dẫn về đúng một LK7 trong bộ kết quả hoàn chỉnh | Các dòng theo kênh cùng tham chiếu LH7 và LK7 |
| B8 | Kết luận không vượt dữ kiện | Không tự gộp hồ sơ, tạo chỉ định, sửa kết quả hoặc tính tiền |

Số lần xuất hiện phiếu có thể lớn hơn số lịch hẹn. Số dòng hiển thị theo kênh cũng có thể lớn hơn số lượt khám. Các phép đếm này chỉ có ý nghĩa khi ghi rõ đang đếm **phiếu**, **tham chiếu** hay **đối tượng nghiệp vụ**.

## 8. Hồ sơ nghiệm thu tối thiểu của người học

Bài nộp chỉ cần là các bảng và diễn giải trên giấy, gồm:

1. **Bảng dữ kiện:** T09, LH7, P1, NS1, M1; quan hệ giữa YC1 và bản lặp; YC2 ở phòng khác nhưng cùng M1/T09.
2. **Thứ tự giảng viên:** YC1 trước, bản lặp của YC1 được đối chiếu về xác nhận cũ, YC2 được xét với trạng thái M1 đã được phân bổ.
3. **Ma trận kết quả:** Hoàn thành A1–A4, không thay người thắng.
4. **Bảng mốc lượt khám:** Tách mốc kết thúc đặt lịch và mốc kết thúc tiếp nhận giả lập; chỉ một LK7 ở mốc hoàn chỉnh.
5. **Giải thích ngoại lệ:** Một đoạn giải thích vì sao A2 không bị coi là đặt mới và vì sao P2 không giúp YC2 được chấp nhận.
6. **Kết luận phạm vi:** Không có thao tác thật, dữ liệu cá nhân thật hoặc quyết định chăm sóc và tài chính.

Bản nghiệm thu nên cho phép người đọc lần theo một dòng kết luận về đúng dữ kiện đã cho. Chẳng hạn, kết luận “YC2 không được chấp nhận” phải gắn với M1/T09, không gắn với lời giải thích chung chung “đã hết lịch” mà không chỉ rõ thành phần gây xung đột.

Nếu thiếu minh chứng về quan hệ lặp, thứ tự xét hoặc thành phần dùng chung, ghi rõ phần thiếu trong bài làm. Không chữa thiếu dữ kiện bằng cách sáng tác danh tính người bệnh, thông tin thiết bị hay quy trình bệnh viện thật.

## Lỗi thường gặp và cách sửa

| Lỗi trong bài làm | Vì sao sai với bộ đề | Cách sửa |
|---|---|---|
| Chấp nhận cả YC1 và YC2 vì khác phòng | Bỏ qua M1 dùng chung tại T09 | Bổ sung cột M1/T09 và giữ YC2 ở kết quả không chấp nhận |
| Từ chối bản lặp YC1 vì LH7 đã được phân bổ | Đánh đồng bản lặp với ý định mới cạnh tranh chỗ | Dẫn bản lặp về cùng xác nhận LH7 |
| Tạo LH8 cho kênh B để “dễ theo dõi” | Biến nguồn kênh thành một lịch hẹn mới | Theo dõi lần xuất hiện theo kênh, giữ nguyên LH7 |
| Gắn xác nhận LH7 cho cả YC2 | Đánh đồng dùng chung nguồn lực với cùng ý định | Giữ YC2 là ý định khác, không được chấp nhận |
| Cho YC2 thắng vì người học đánh giá đáng ưu tiên hơn | Tự thay đổi thứ tự cố định do giảng viên cho | Trả về kết quả YC1 thắng; không đưa đánh giá chăm sóc vào bài |
| Ghi LH7 đã được xác nhận nhưng M1 “sẽ xét sau” | Không bảo toàn yêu cầu bộ ba cùng lúc của tình huống | Ghi đủ P1, NS1, M1 trong trạng thái chấp nhận LH7 |
| Đếm hai dòng theo kênh thành hai LK | Nhầm tham chiếu hiển thị với lượt khám độc lập | Đối chiếu mã LK7 và quan hệ với LH7 ở mốc hoàn chỉnh |
| Tạo LK7 ngay từ mỗi phiếu đặt | Trộn đặt lịch với bước tiếp nhận giả lập riêng | Tách hai mốc trước khi đếm lượt khám |
| Gộp hồ sơ người bệnh để khắc phục đặt lặp | Trùng ý định đặt không phải bằng chứng hồ sơ người bệnh trùng | Chỉ xử lý quan hệ phiếu/xác nhận trong phạm vi bài |
| Tự tính phí cho YC2 hoặc hoàn tiền cho YC1 | Không có dữ liệu thu tiền, hủy dịch vụ hay phân chia trách nhiệm | Ghi các phần tài chính nằm ngoài bộ dữ liệu này |

## Bài thực hành

Không cần phần mềm hoặc môi trường dịch vụ để làm các bài tập dưới đây. Chỉ sử dụng dữ kiện của LH7 và trả lời bằng bảng hoặc câu ngắn.

Các bài độc lập: mỗi bài cung cấp lại phần dữ kiện cần dùng, không yêu cầu lấy bài làm trước làm đầu vào. Làm theo thứ tự từ nhận diện phiếu đến đối chiếu biên và tổng hợp hồ sơ nghiệm thu.

### Bài 1 — Điền ma trận rút gọn

**Đầu vào:** LH7 tại T09 cần P1, NS1, M1; ban đầu chưa phân bổ. Giảng viên cho YC1 kênh A thắng, rồi xét bản lặp chính xác YC1 kênh B, rồi YC2 ở phòng P2 khác P1 nhưng cùng cần M1/T09. M1/T09 chỉ được phân bổ cho một lịch hẹn trong bộ đề.

Điền năm cột cho từng phiếu: quan hệ với YC1, kết quả, lịch hẹn được tham chiếu, có tăng số lịch hẹn không, lý do.

| Phiếu | Quan hệ với YC1 | Kết quả | Lịch hẹn được tham chiếu | Có tăng số lịch hẹn không? | Lý do |
|---|---|---|---|---|---|
| YC1 từ kênh A | Tự điền | Tự điền | Tự điền | Tự điền | Tự điền |
| Bản lặp chính xác YC1 từ kênh B | Tự điền | Tự điền | Tự điền | Tự điền | Tự điền |
| YC2 tại T09, phòng P2, cần M1 | Tự điền | Tự điền | Tự điền | Tự điền | Tự điền |

### Bài 2 — Tìm lỗi trong kết luận

Một bài nộp ghi: “YC1 được LH7. Bản từ kênh B bị từ chối vì hết chỗ. YC2 được chấp nhận vì phòng P2 còn khác phòng P1.”

**Dữ kiện để chấm:** YC1 được giảng viên cho thắng; bản kênh B là bản lặp chính xác YC1. LH7 cần P1, NS1, M1 tại T09; sau YC1, M1/T09 đã được phân bổ và không được phân bổ lần hai. YC2 là ý định khác cũng cần M1/T09.

Hãy xác định hai kết luận sai và sửa từng kết luận bằng dữ kiện cụ thể của bộ đề. Không đổi thứ tự người thắng hoặc đề xuất thay đổi nguồn lực.

### Bài 3 — Đếm đúng đối tượng

Báo cáo kết quả hoàn chỉnh có hai dòng: dòng theo kênh A tham chiếu LH7, LK7; dòng theo kênh B cũng tham chiếu LH7, LK7. YC2 được ghi ở phần không chấp nhận và không có lịch hẹn riêng.

1. Có bao nhiêu lịch hẹn được chấp nhận?
2. Có bao nhiêu lượt khám của tình huống?
3. Vì sao số dòng báo cáo không dùng trực tiếp để trả lời hai câu trên?

### Bài 4 — Giữ ranh giới nghiệp vụ

**Đầu vào:** Bản giấy chỉ có YC1 và bản lặp kênh B cùng tham chiếu LH7, YC2 không được chấp nhận do M1/T09, cùng một LK7 tại mốc tiếp nhận giả lập riêng. Không có danh tính, hồ sơ, chỉ định, kết quả, dữ kiện tài chính hoặc phân quyền xem.

Chỉ từ dữ kiện đó, có thể kết luận người bệnh nào cần gộp hồ sơ, YC2 cần loại chăm sóc gì hoặc bên nào phải thanh toán không? Hai kênh có tự có quyền xem hồ sơ và kết quả như nhau không? Viết bốn dòng: điều đối chiếu được; điều không thể suy ra; lý do không thể suy ra; giới hạn quyền xem.

### Bài 5 — Tự hoàn thiện ma trận nghiệm thu theo mốc

**Đầu vào độc lập:** LH7 tại T09 cần đủ P1, NS1, M1, ban đầu chưa phân bổ. Giảng viên đã cho YC1 kênh A thắng; phiếu tiếp theo ở kênh B là bản lặp chính xác của YC1. YC2 ở phòng P2 nhưng cùng cần M1/T09 nên không được chấp nhận; M1/T09 không được phân bổ lần hai. Sau phần đặt lịch là mốc tiếp nhận giả lập riêng liên kết LK7 với LH7. Một bản bài nộp không ghi mốc nhưng kết luận: “Hai dòng xác nhận nghĩa là hai lịch hẹn và hai lượt khám; hai kênh đương nhiên xem được kết quả dịch vụ.”

**Đầu ra:** Tự điền đủ bốn hàng dưới đây, mỗi ô kết luận kèm dữ kiện làm bằng chứng. Sau đó viết nhận xét nghiệm thu hai câu, chỉ ra vì sao bản bài nộp chưa đạt và cần sửa minh chứng nào. Không đề xuất quy trình vận hành hoặc giải pháp kỹ thuật.

| Điểm đối chiếu | Kết quả mong đợi | Đếm loại đối tượng nào, tại mốc nào? | Điều không được suy ra |
|---|---|---|---|
| YC1 và bản lặp kênh B sau đặt lịch | Tự điền | Tự điền | Tự điền |
| YC2 sau đối chiếu M1/T09 | Tự điền | Tự điền | Tự điền |
| LH7 tại mốc tiếp nhận giả lập hoàn tất | Tự điền | Tự điền | Tự điền |
| Kết luận quyền xem từ nhãn kênh | Tự điền | Tự điền | Tự điền |

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở sau khi đã hoàn thành bài làm</summary>

### Bài 1

| Phiếu | Quan hệ với YC1 | Kết quả | Lịch hẹn được tham chiếu | Có tăng số lịch hẹn không? | Lý do |
|---|---|---|---|---|---|
| YC1 từ kênh A | Chính ý định đầu tiên | Chấp nhận | LH7 | Có, từ không lên một | Được xét trước; bộ P1, NS1, M1/T09 còn khả dụng trong tình huống |
| Bản lặp chính xác YC1 từ kênh B | Cùng ý định đã được xác nhận | Dùng lại cùng xác nhận | LH7 | Không | Khác kênh không tạo một ý định đặt mới |
| YC2 tại T09, phòng P2, cần M1 | Ý định khác | Không chấp nhận | Không có lịch hẹn được chấp nhận cho YC2 | Không | M1/T09 đã được phân bổ cho LH7; khác phòng không loại bỏ xung đột này |

### Bài 2

- Sai ở kết luận về kênh B: bộ đề đã xác định đây là bản lặp chính xác của YC1 nên phải dẫn về cùng xác nhận LH7, không từ chối như một ý định mới.
- Sai ở kết luận về YC2: YC2 vẫn cần M1 tại T09. Sau YC1, M1/T09 đã được phân bổ cho LH7 nên YC2 không được chấp nhận dù dùng phòng P2.

Kết luận YC1 được LH7 giữ nguyên vì phù hợp thứ tự giảng viên.

### Bài 3

1. Một lịch hẹn được chấp nhận: LH7.
2. Một lượt khám ở mốc tiếp nhận giả lập hoàn chỉnh: LK7.
3. Hai dòng là hai cách nhìn theo kênh, cùng tham chiếu hai đối tượng đó. Không có bằng chứng về hai lịch hẹn hoặc hai lượt khám độc lập. YC2 không làm tăng hai tổng này.

### Bài 4

Không thể kết luận về gộp hồ sơ, chăm sóc hoặc bên thanh toán. Bộ đề chỉ cho quan hệ giữa các phiếu, thứ tự xét, phân bổ LH7 với P1, NS1, M1 tại T09, cùng liên kết duy nhất tới LK7 ở bước tiếp nhận giả lập. Không có dữ kiện để gộp hồ sơ, tạo chỉ định, điều chỉnh kết quả, hủy dịch vụ đã thu tiền hay phân chia viện phí. Những nghiệp vụ đó cần bộ tình huống riêng và không được suy từ việc đặt lặp.

Về quyền xem, hai nhãn kênh không phải hai vai trò đã được cấp quyền. Cùng tham chiếu LH7 không cung cấp căn cứ cho phép xem hồ sơ hay kết quả, càng không chứng minh hai kênh có quyền ngang nhau.

### Bài 5

| Điểm đối chiếu | Kết quả mong đợi | Đếm loại đối tượng nào, tại mốc nào? | Điều không được suy ra |
|---|---|---|---|
| YC1 và bản lặp kênh B sau đặt lịch | Cùng xác nhận LH7 cho YC1; bản lặp không phân bổ thêm vì đã được xác định là cùng ý định | Một lịch hẹn LH7 sau đặt lịch; hai dòng xác nhận không phải hai lịch hẹn | Không suy ra hai lượt khám từ hai kênh |
| YC2 sau đối chiếu M1/T09 | Không chấp nhận vì M1/T09 đã phân bổ cho LH7, dù phòng P2 khác P1 | Không tăng số lịch hẹn; tổng sau đặt lịch vẫn một LH7 | Không gán LH7 của YC1 cho YC2 hoặc viện lý do thiếu NS1 chưa được đề cho |
| LH7 tại mốc tiếp nhận giả lập hoàn tất | Một LK7 liên kết LH7 theo mốc riêng đã cho | Một lượt khám LK7 ở mốc tiếp nhận giả lập hoàn tất, không phải ở bước xét phiếu | Không biến quy ước một LH7/một LK7 của bộ đề thành quy tắc thực tế cho mọi lịch hẹn |
| Kết luận quyền xem từ nhãn kênh | Chưa có căn cứ cấp hoặc so sánh quyền xem hồ sơ, kết quả vì đề không cung cấp phân quyền | Không dùng số kênh để đếm hoặc suy quyền; chỉ đối chiếu nhãn giả lập được phát | Không coi cùng xác nhận là quyền xem dữ liệu khác |

Nhận xét mẫu: “Bản bài nộp chưa đạt vì đếm dòng xác nhận thành đối tượng mới và suy quyền xem khi không có dữ kiện. Cần bổ sung mã tham chiếu LH7/LK7 theo hai mốc riêng, ghi đúng tổng một lịch hẹn/một lượt khám ở mốc tương ứng và bỏ kết luận quyền xem không được đề cấp.”

</details>

## Câu hỏi tự kiểm tra

1. Trong bài này, “đặt đồng thời” có yêu cầu người học phát sinh nhiều yêu cầu cùng lúc trên một hệ thống không? Thứ tự xét đến từ đâu?
2. Vì sao nhìn thấy P2 khác P1 chưa đủ để kết luận YC2 được chấp nhận?
3. Nếu chỉ biết hai phiếu có cùng T09 và M1, đã đủ chứng minh chúng là cùng một ý định chưa? Cần dữ kiện gì của bộ đề?
4. Xác nhận LH7 xuất hiện ở hai kênh có chứng minh LK7 đã tồn tại ngay sau đặt lịch không? Mốc nào cho phép chốt LK7 trong bài này?
5. Vì sao một ma trận chỉ ghi “đã xử lý” cho bản lặp kênh B chưa đủ làm bằng chứng nghiệm thu?
6. Cùng tham chiếu xác nhận LH7 có nghĩa là hai kênh được xem toàn bộ hồ sơ hoặc kết quả dịch vụ như nhau không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. Đây là tên tình huống trên giấy; thứ tự YC1 trước, bản lặp YC1 rồi YC2 do giảng viên cho sẵn. Người học đánh giá đầu ra theo dữ kiện, không tiến hành thử nghiệm đồng thời hoặc quyết định ưu tiên thực tế.
2. Vì YC2 vẫn cần M1 tại T09 mà M1/T09 đã thuộc phân bổ LH7; khác một thành phần không làm thành phần dùng chung khả dụng trở lại. Đây là giới hạn cố định của bộ đề, không phải đánh giá năng lực thiết bị thật.
3. Chưa đủ. Cùng nguồn lực hoặc cùng mốc không chứng minh cùng ý định; cần quan hệ “bản lặp chính xác của YC1” được giảng viên xác định. YC2 chính là ví dụ có M1/T09 giống nhưng là ý định khác.
4. Không. Bước đặt lịch chỉ chốt LH7; LK7 được chốt ở mốc tiếp nhận giả lập riêng đã quy ước sau đó. Số kênh và số dòng xác nhận không thay thế bằng chứng về mốc này.
5. Vì “đã xử lý” không cho biết phiếu dẫn về xác nhận LH7 hay sinh lịch hẹn khác, cũng không chứng minh phân bổ giữ nguyên. Cần ghi cùng LH7 của YC1, không tăng số lịch hẹn và không phân bổ thêm.
6. Không. Bộ đề chỉ cho nhãn kênh và quan hệ xác nhận, không cho vai trò hoặc quyền xem hồ sơ/kết quả. Không thể mở rộng phạm vi quyền từ việc hai phiếu cùng chỉ tới một lịch hẹn.

</details>

## Checklist nghiệm thu

- [ ] Tôi ghi T09 là mốc quy ước trên giấy, không phải lịch thực tế.
- [ ] Tôi giữ đúng YC1 thắng theo thứ tự giảng viên cung cấp.
- [ ] Tôi đối chiếu đủ P1, NS1, M1 cho LH7, không chỉ nhìn phòng.
- [ ] Tôi dẫn bản lặp chính xác từ kênh B về cùng xác nhận LH7.
- [ ] Tôi không chấp nhận YC2 vì xung đột M1/T09 dù YC2 khác phòng.
- [ ] Tôi phân biệt số phiếu, số dòng theo kênh, số lịch hẹn và số lượt khám.
- [ ] Tôi tách mốc đặt lịch khỏi mốc tiếp nhận giả lập và chỉ có một LK7 trong bộ kết quả hoàn chỉnh.
- [ ] Tôi không gộp hồ sơ người bệnh, tạo chỉ định, sửa kết quả hoặc tính tiền từ bộ đặt lịch này.
- [ ] Tôi chỉ đối chiếu nhãn giả lập được cung cấp, không suy quyền xem hồ sơ hoặc kết quả từ việc cùng xác nhận.
- [ ] Bài làm chỉ là ma trận nghiệm thu trên giấy, không chứa dữ liệu cá nhân thật hoặc thao tác gửi yêu cầu thật.

Điểm cần giữ lại: **khác ý định thì phải kiểm tra xung đột của toàn bộ thành phần liên quan; cùng ý định đã được xác nhận thì dẫn về cùng kết quả. Khác kênh không tự sinh lịch hẹn mới, khác phòng không tự làm M1/T09 khả dụng trở lại.**

## Tài liệu tham khảo

1. [HL7 FHIR R4 — Appointment, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/appointment.html). Tra cứu khái niệm lịch hẹn và sự tham gia của địa điểm, nhân sự, thiết bị; dùng để phân biệt lịch hẹn được xác nhận với những lần xuất hiện phiếu trong ma trận.
2. [HL7 FHIR R4 — Slot, Scope and Usage](https://hl7.org/fhir/R4/slot.html). Tra cứu sự phân biệt chỗ thời gian với lịch hẹn và việc sức chứa có thể thay đổi theo ngữ cảnh; không suy “chỗ cuối” hoặc giới hạn một phân bổ M1/T09 của bộ đề thành quy tắc chung.
3. [HL7 FHIR R4 — Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html). Tra cứu ranh giới lượt khám với lịch hẹn và sự khác nhau giữa các mốc nghiệp vụ; dùng để giải thích vì sao số dòng xác nhận không phải số lượt khám.

Các nguồn trên phục vụ tra cứu khái niệm, không phải hướng dẫn triển khai chuẩn hoặc vận hành hệ thống. YC1 thắng, bản lặp dùng cùng LH7, YC2 bị từ chối vì M1/T09 và đúng một LK7 sau mốc tiếp nhận riêng đều là quy ước của bộ thực hành này, không phải yêu cầu phổ quát của HL7 FHIR; một lịch hẹn trong các mô hình khác có thể liên quan nhiều lượt khám.
