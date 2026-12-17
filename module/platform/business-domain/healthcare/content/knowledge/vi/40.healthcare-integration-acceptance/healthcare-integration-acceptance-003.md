# Nghiệm thu tiếp nhận lặp mà chỉ tạo một lượt khám hợp lệ

> **Trọng tâm:** Hai lần quan sát cùng một phiếu tiếp nhận trong lớp học phải còn hai dấu vết quan sát, nhưng chỉ chứng minh **một lượt khám hợp lệ** khi có đủ bằng chứng độc lập về lượt đó. Xác nhận lịch hẹn trước đây không tự chứng minh đã có tiếp nhận về sau.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại đúng từng mã trong năm nhóm: yêu cầu, lịch hẹn, phiếu tiếp nhận, lần quan sát và lượt khám.
2. Chỉ ra được cả hai liên kết `phiếu tiếp nhận → LH7` và `LK7 → LH7` từ các tờ bằng chứng khác nhau.
3. Đối chiếu được hai quan sát lịch sử với một lượt riêng biệt, không dùng số dòng lịch sử thay cho số lượt.
4. Viết kết luận “đạt”, “không đạt” hoặc “chưa đủ bằng chứng” kèm căn cứ và phạm vi cụ thể.
5. Hoàn thành một biên bản giấy có kết quả đối chiếu đủ sáu tiêu chí `TN-01` đến `TN-06`, giữ riêng hai quan sát và không suy diễn từ token.

## 1. Mục đích và giới hạn của bài

Trong phân tích vận hành cơ sở y tế, một kết quả nghiệp vụ có thể được nhìn thấy ở nhiều nơi. Nếu người nghiệm thu đếm số lần nhìn thấy thay vì đếm kết quả riêng biệt, một tiếp nhận có thể bị hiểu thành nhiều lượt. Ngược lại, xóa một lần quan sát để làm cho số đếm đẹp sẽ làm mất khả năng giải thích chuyện gì đã được quan sát.

Bài này thuộc phạm vi `BUSINESS_DOMAIN_HEALTHCARE`, tập trung vào kết quả nghiệp vụ của một ca liên thông giả lập. Người học dùng giấy, bảng đối chiếu và mã hoàn toàn hư cấu để phân biệt:

- Xác nhận của yêu cầu lịch hẹn đã có từ trước.
- Phiếu tiếp nhận mô phỏng được quan sát lặp.
- Hai ghi nhận lịch sử của hai lần quan sát.
- Một kết quả lượt khám riêng biệt đủ điều kiện trong đúng ca học tập.

Đây **không phải hướng dẫn tiếp nhận thực tế**, không đặt hoặc điều chỉnh lịch, không xây dựng thuật toán, không thiết kế hay kiểm thử hệ thống/API. Không dùng danh tính, hồ sơ người bệnh hoặc dữ liệu chăm sóc thật; không đưa ra kết luận chuyên môn y tế hay kết luận tài chính. Cụm từ “lượt khám hợp lệ” dưới đây chỉ là nhãn kết quả hành chính của bộ giấy mô phỏng, không có nghĩa đã thực hiện khám hoặc hoàn tất dịch vụ ngoài đời.

## 2. Phân biệt điều đang lặp với điều phải duy nhất

| Khái niệm | Câu hỏi nghiệp vụ | Dấu hiệu dùng trong bài | Không được suy ra |
|---|---|---|---|
| Yêu cầu ban đầu | Đang nói đến yêu cầu nào? | `YC1`, `YC2` là hai yêu cầu khác nhau | Nội dung nhìn gần giống nhau nghĩa là cùng yêu cầu |
| Lịch hẹn đã xác nhận | Kết quả xác nhận nào có từ trước? | `LH7`, gắn bối cảnh `T09`, `P1/NS1/M1` | Đã có tiếp nhận hoặc đã có lượt khám |
| Phiếu tiếp nhận mô phỏng | Hai lần nhìn thấy có cùng phiếu trong ca này không? | Token giấy được giữ nguyên văn, có tờ chứng minh gắn `LH7` | Token là mã người bệnh hoặc tự đủ để công nhận lượt |
| Quan sát lịch sử | Đã có bao nhiêu lần quan sát được ghi nhận? | `QS-TN-1`, `QS-TN-2` | Hai ghi nhận nghĩa là hai lượt khám |
| Lượt khám mô phỏng | Có bao nhiêu lượt riêng biệt đủ điều kiện? | Một dòng kết quả `LK7`, có căn cứ gắn `LH7` | Một dòng mang tên `LK7` tự chứng minh đầy đủ tính hợp lệ |

**Đơn vị đếm phải được ghi cùng con số.** “Có hai” không có ý nghĩa nếu chưa nói hai lần quan sát, hai phiếu hay hai lượt. Trong ca này, đếm mã lượt riêng biệt cũng chưa đủ: một mã lặp lại trên nhiều tờ chỉ là một kết quả khi các tờ nhất quán và chứng minh được liên kết, điều kiện hợp lệ cùng phạm vi.

HL7 FHIR phân biệt thông tin lịch hẹn với thông tin về lượt tương tác; việc đến nơi cũng không tự xác định rằng lượt tương tác đã bắt đầu. Bài học chỉ mượn sự phân biệt khái niệm này, không ánh xạ bộ giấy thành tài nguyên kỹ thuật. [HL7 FHIR R4: Encounter, phần Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html#bnr)

## 3. Dữ kiện nền đã chốt: không nghiệm thu lại lịch hẹn

Các dữ kiện sau là kết quả của ca trước, được mang sang để giữ mạch học tập:

| Dữ kiện đã cho | Kết quả được giữ nguyên | Vai trò trong bài này |
|---|---|---|
| `YC1` đã được xác nhận một lần | Có `LH7` ở `T09`, đồng thời gắn `P1`, `NS1`, `M1` | Điểm tham chiếu lịch hẹn có từ trước |
| Bản `YC1` khớp hoàn toàn được quan sát ở kênh mô phỏng thứ hai | Vẫn cùng xác nhận `LH7`, không có xác nhận thứ hai | Ví dụ về kết quả xác nhận không nhân đôi |
| `YC2` là yêu cầu riêng, cùng `M1/T09`, dù dùng phòng khác với `P1` | Vẫn có xung đột tại `M1/T09`, nên bị từ chối trong ca trước | Nhánh khác, không được mượn `LH7` của `YC1` |

`T09` là nhãn bối cảnh của đề, không phải chỉ dẫn giờ vận hành. `P1` là mã phòng; `NS1`, `M1` là các mã nguồn lực giả lập, không gán thêm danh tính hay chức danh. Không giải lại bài phân bổ nguồn lực, không tìm phương án thay lịch cho `YC2`.

**Điểm chuyển tầng bằng chứng:** Hai lần thấy cùng xác nhận của `YC1` chỉ chứng minh tính nhất quán của xác nhận trước đó. Chưa có phiếu tiếp nhận và bằng chứng lượt thì số lượt tiếp nhận hợp lệ **chưa xác định**; không tự ghi là một, cũng không tự khẳng định là không có lượt nào.

## 4. Lớp dữ liệu tiếp nhận được sáng tạo riêng cho bài này

Toàn bộ mã giấy, token và ghi nhận từ mục này là **dữ liệu hư cấu bổ sung**, không phải dữ kiện đã tồn tại trong ca lịch hẹn trước.

### 4.1. Quy ước nghiệm thu của bộ giấy

Tờ quy ước `QC-TN7` do người đóng vai chủ trì bài tập xác nhận trước khi đối chiếu quy định:

- Phạm vi chỉ gồm một tiếp nhận mô phỏng gắn với `LH7` của `YC1`.
- Phiếu tiếp nhận phải có liên kết rõ với `LH7` và ghi nhận đủ điều kiện hành chính của tình huống giấy.
- Lượt kết quả phải có mã riêng, liên kết rõ với `LH7` và được đối chiếu với phiếu tiếp nhận.
- Một phiếu đó được quan sát hai lần không làm tăng số lượt kết quả hợp lệ của ca này.
- Hai lần quan sát đều phải còn dấu vết, kể cả lần thứ hai không làm xuất hiện lượt mới.

Đây là quy ước **cục bộ của ca học tập**, không phải khẳng định mọi lịch hẹn ở mọi cơ sở đều chỉ được có một lượt. HL7 FHIR nêu một lịch hẹn có thể dẫn đến một hoặc nhiều Encounter; vì vậy yêu cầu “một lượt” ở đây phải được dẫn về `QC-TN7`, không gán cho chuẩn. [HL7 FHIR R4: Appointment, định nghĩa và phạm vi](https://hl7.org/fhir/R4/appointment.html)

### 4.2. Bộ giấy đủ để người khác đối chiếu độc lập

| Tờ bằng chứng hư cấu | Nội dung được cung cấp | Điều tờ này chứng minh |
|---|---|---|
| `X-LH7`: bản kết quả xác nhận trước | `YC1 → LH7`; `T09`; `P1/NS1/M1` | Bối cảnh lịch hẹn đã chốt, chưa chứng minh tiếp nhận |
| `P-TN7`: phiếu tiếp nhận giấy | Token `PHIEU-GIAY-TN-LH7`; tham chiếu `LH7`; ghi “đủ điều kiện hành chính của ca giấy theo QC-TN7” | Có một phiếu tiếp nhận mô phỏng gắn đúng lịch hẹn |
| `S-LK7`: tờ kết quả lượt | Mã lượt `LK7`; tham chiếu `LH7`; tham chiếu phiếu `P-TN7`; kết luận đủ điều kiện theo `QC-TN7` | Có bằng chứng riêng về lượt, không chỉ về xác nhận hoặc token |
| `H-TN7`: tờ lịch sử quan sát | Hai dòng `QS-TN-1`, `QS-TN-2` trong bảng dưới | Có hai lần quan sát và kết quả đã thấy ở từng lần |
| `D-TN7`: bảng tổng hợp giới hạn ca | Ở cả hai mốc quan sát, danh sách lượt riêng biệt đủ điều kiện của ca chỉ gồm `LK7`; không có mã lượt thứ hai | Kết quả tổng hợp nhất quán với yêu cầu một lượt |

Token `PHIEU-GIAY-TN-LH7` chỉ là nhãn trên giấy. Việc nó chứa chữ `LH7` **không thay thế** ô tham chiếu của `P-TN7`, cũng không chứng minh tờ kết quả `S-LK7` tồn tại. Không dùng cách đoán từ hình thức mã để lấp chỗ thiếu bằng chứng.

“Độc lập” ở đây nghĩa là người đối chiếu được xem riêng tờ xác nhận, phiếu tiếp nhận, tờ kết quả lượt và lịch sử, thay vì chỉ nghe một câu tóm tắt. Hai bản chép của cùng một xác nhận không trở thành hai loại căn cứ. Các tờ vẫn có thể cùng thuộc một bộ bài tập; không tuyên bố chúng là chứng cứ độc lập tuyệt đối về nguồn gốc.

### 4.3. Hai quan sát, nguyên văn một token

| Mã quan sát trên `H-TN7` | Nguồn quan sát trong lớp | Token được nhìn thấy nguyên văn | Tham chiếu phiếu và lịch hẹn | Kết quả lượt được thấy | Danh sách lượt riêng biệt của ca ở mốc đó |
|---|---|---|---|---|---|
| `QS-TN-1` | Tờ trình bày giấy A | `PHIEU-GIAY-TN-LH7` | `P-TN7 → LH7` | `LK7`, đối chiếu `S-LK7` | Chỉ `LK7` |
| `QS-TN-2` | Tờ trình bày giấy B, quan sát sau lần A | `PHIEU-GIAY-TN-LH7` | `P-TN7 → LH7` | Vẫn `LK7`, đối chiếu cùng `S-LK7` | Vẫn chỉ `LK7` |

Đây là **hai lần quan sát riêng** của cùng phiếu, không phải hai lần tiếp nhận thực tế được thực hiện. Kênh giấy A/B ở mục này cũng không phải bằng chứng tiếp nhận được suy ra từ hai kênh xác nhận `YC1` ở mục 3. Lớp xác nhận trước và lớp tiếp nhận giả lập có bằng chứng riêng.

## 5. Quan hệ cần đọc, không phải quy trình triển khai

```mermaid
flowchart LR
    Y["YC1: yêu cầu trước"] --> X["X-LH7: xác nhận LH7"]
    P["P-TN7: một phiếu tiếp nhận giấy"] -->|tham chiếu rõ| X
    S["S-LK7: kết quả LK7"] -->|tham chiếu rõ| X
    S -->|đối chiếu phiếu| P
    A["QS-TN-1: quan sát giấy A"] --> P
    B["QS-TN-2: quan sát giấy B"] --> P
    A -->|thấy LK7| S
    B -->|vẫn thấy LK7| S
    D["D-TN7: chỉ một lượt riêng biệt"] --> S
```

Các mũi tên biểu diễn tham chiếu nghiệp vụ trên giấy, không phải luồng gọi hệ thống. `LK7` không phải tên mới của `LH7`; `P-TN7` không phải bản ghi người bệnh; `QS-TN-1` và `QS-TN-2` không phải hai mã lượt.

Người nghiệm thu cần đọc cả hai chiều: từ mỗi quan sát đến phiếu và lượt đã thấy, rồi từ lượt quay lại phiếu và lịch hẹn gốc. Nếu chỉ đọc lịch sử và thấy hai dòng `LK7`, chưa thể bỏ qua tờ chứng minh tính hợp lệ của `LK7`. Nếu chỉ đọc bảng tổng hợp “1”, chưa thể kết luận hai lần quan sát đã được lưu đủ.

## 6. Ma trận tiêu chí và bằng chứng chấp nhận

| Mã tiêu chí | Kết quả nghiệp vụ cần chứng minh | Bằng chứng tối thiểu trong ca | Dấu hiệu không thể chấp nhận |
|---|---|---|---|
| `TN-01` | Đúng ca `YC1/LH7`, không mượn kết quả của `YC2` | `X-LH7`, tham chiếu trên `P-TN7` và `S-LK7` | Chỉ trùng `M1/T09` hoặc dùng kết quả của yêu cầu khác |
| `TN-02` | Hai quan sát cùng phiếu tiếp nhận hư cấu | Hai dòng lịch sử có cùng token nguyên văn và cùng tham chiếu phiếu | Chỉ nói “giống nhau”, token khác hoặc không có tờ phiếu |
| `TN-03` | Có đúng một lượt riêng biệt đủ điều kiện trong ca | `S-LK7`, `QC-TN7`, `D-TN7` ở cả hai mốc | Không có lượt; có thêm lượt khác đủ điều kiện; hoặc chưa rõ điều kiện |
| `TN-04` | Lần quan sát thứ hai vẫn cùng `LK7` | `QS-TN-1`, `QS-TN-2` cùng dẫn `LK7` và bảng tổng hợp không đổi | Quan sát sau dẫn sang lượt khác hoặc không chỉ được kết quả |
| `TN-05` | Không mất lịch sử để làm đẹp số liệu | Có cả `QS-TN-1` và `QS-TN-2`, phân biệt nguồn giấy A/B | Xóa hoặc nhập hai quan sát thành một dòng không truy lại được |
| `TN-06` | Không suy diễn vượt khỏi giấy mô phỏng | Kết luận ghi rõ giới hạn `LH7`, hai quan sát, bộ giấy hiện có | Khẳng định quy trình thật hoạt động đúng hoặc mọi ca đều được bảo đảm |

**Ba mức kết luận:**

- **Đạt:** Đủ tờ để đối chiếu và tất cả tiêu chí trên đều phù hợp.
- **Không đạt:** Có bằng chứng cụ thể trái tiêu chí, chẳng hạn quan sát thứ hai dẫn đến một lượt đủ điều kiện khác ngoài `LK7`, hoặc bộ giấy đã xóa một quan sát được yêu cầu giữ.
- **Chưa đủ bằng chứng:** Thiếu phiếu, thiếu liên kết, thiếu tờ kết quả lượt hoặc thiếu bảng tổng hợp theo mốc. Không biến “chưa thấy sai” thành “đạt”.

Không dùng kết luận đạt có điều kiện để bỏ qua liên kết bắt buộc. Nếu có bản ghi dư nhưng bộ giấy chưa nói bản đó đủ điều kiện hay không, chưa thể kết luận đúng một lượt hợp lệ. Chỉ ghi nhận điểm chưa rõ và đề nghị bổ sung **trong bộ giấy học tập**, không tự xử lý hay hợp nhất dữ liệu thật.

## 7. Sản phẩm mẫu: đọc trọn ca và lập biên bản giấy hoàn chỉnh

Người đóng vai trình bày đưa ra bộ giấy ở mục 4. Người đóng vai đối chiếu không tạo lượt hay thực hiện tiếp nhận; họ đọc bằng chứng có sẵn. Người đóng vai chủ trì kết luận theo `QC-TN7` đã thống nhất, không tự đổi tiêu chí sau khi thấy kết quả.

### 7.1. Bảng đối chiếu của ca đầy đủ

| Đối tượng được đếm | Kết quả trong phạm vi ca | Căn cứ |
|---|---|---|
| Xác nhận trước của `YC1` | Một xác nhận `LH7` | `X-LH7`; bản khớp ở kênh trước không thêm xác nhận |
| Phiếu tiếp nhận đang xét | Một phiếu `P-TN7`, một token | `P-TN7`, được thấy nguyên văn ở hai quan sát |
| Quan sát lịch sử tiếp nhận | Hai quan sát riêng | `QS-TN-1`, `QS-TN-2` trên `H-TN7` |
| Lượt riêng biệt đủ điều kiện sau quan sát thứ nhất | Một: `LK7` | `S-LK7`, mốc thứ nhất trên `D-TN7` |
| Lượt riêng biệt đủ điều kiện sau quan sát thứ hai | Vẫn một: `LK7` | Cùng `S-LK7`, mốc thứ hai trên `D-TN7` |
| Lượt tăng thêm do quan sát thứ hai | Không có trong ca giấy | Danh sách trước và sau đều chỉ gồm `LK7` |

Hai dòng lịch sử không được cộng thành hai lượt. Cũng không cộng số lượt ở hai mốc thành hai: đó là hai ảnh chụp cùng kết quả, không phải hai nhóm lượt độc lập.

### 7.2. Mẫu kết luận đầy đủ

> **Đạt trong phạm vi bộ giấy mô phỏng này.** `P-TN7`, có token hư cấu `PHIEU-GIAY-TN-LH7`, tham chiếu rõ `LH7` của `YC1`. `S-LK7` chứng minh riêng kết quả `LK7` đủ điều kiện theo `QC-TN7`, liên kết cùng phiếu và `LH7`. Lịch sử giữ hai quan sát `QS-TN-1`, `QS-TN-2`; cả hai cùng chỉ đến `LK7`. Bảng `D-TN7` cho thấy ở cả hai mốc chỉ có một lượt riêng biệt đủ điều kiện. Xác nhận trước không bị tính thành lượt; `YC2` không nằm trong kết quả được chấp nhận. Không suy rộng kết luận sang tiếp nhận thực tế hoặc các lượt ngoài ca.

Một biên bản chỉ viết “đã xác nhận thành công hai lần, đạt” là không đủ: chưa nói xác nhận nào, chưa nêu liên kết tiếp nhận, chưa có căn cứ của lượt và có thể đã nhầm số lần quan sát với số kết quả.

### 7.3. Biên bản đối chiếu đã điền của ca đầy đủ

Đây là **sản phẩm học tập đã điền**, không phải biểu mẫu cho phép tiếp nhận hoặc tạo lượt thật. Kịch bản đi từ nhận bộ giấy hư cấu ở mục 4, phân loại từng tờ, đối chiếu sáu tiêu chí, đến ghi kết luận có giới hạn. Không có bước thao tác với người bệnh hoặc phần mềm.

| Trường biên bản giấy | Nội dung đã điền |
|---|---|
| Phạm vi chấp nhận | Ca giấy `YC1/LH7`; một phiếu `P-TN7` được quan sát hai lần; không bao gồm `YC2` |
| Quy ước dùng để đối chiếu | `QC-TN7`, đã được người đóng vai chủ trì xác nhận trước khi đọc kết quả |
| Bộ giấy đã xem | `QC-TN7`, `X-LH7`, `P-TN7`, `S-LK7`, `H-TN7`, `D-TN7` |
| Bối cảnh nền giữ nguyên | `LH7/T09`, gắn `P1/NS1/M1`; bản `YC1` khớp ở kênh xác nhận thứ hai vẫn là `LH7` |
| Phiếu và token | `P-TN7`, token nguyên văn `PHIEU-GIAY-TN-LH7`; có ô tham chiếu `LH7` và ghi đủ điều kiện hành chính theo `QC-TN7` |
| Kết quả có bằng chứng riêng | `S-LK7` ghi `LK7`, tham chiếu cả `LH7` và `P-TN7`, kết luận đủ điều kiện theo `QC-TN7` |
| Lịch sử được giữ | `QS-TN-1` ở giấy A và `QS-TN-2` ở giấy B; cùng token, cùng phiếu, cùng thấy `LK7` |
| Đếm theo từng mốc | Sau `QS-TN-1`: danh sách chỉ `LK7`, một lượt riêng biệt đủ điều kiện. Sau `QS-TN-2`: vẫn chỉ `LK7`, vẫn một lượt. Số lượt tăng thêm giữa hai mốc: không có |
| Vướng mắc trong ca đầy đủ | Không có bằng chứng mâu thuẫn hoặc tờ bắt buộc bị thiếu trong bộ giấy đã cho |
| Người đóng vai đối chiếu | Đã đối chiếu từng tiêu chí trong bảng kết quả dưới đây, chỉ trên giấy học tập |
| Người đóng vai chủ trì | Chấp nhận kết luận giấy theo `QC-TN7`, không xác nhận hoạt động ngoài ca |

| Tiêu chí | Kết quả đã điền | Căn cứ cụ thể đã đối chiếu |
|---|---|---|
| `TN-01` | Đạt | `X-LH7` ghi `YC1 → LH7`; `P-TN7` và `S-LK7` cùng tham chiếu `LH7`; không dùng kết quả cho `YC2` |
| `TN-02` | Đạt | `QS-TN-1` và `QS-TN-2` cùng ghi nguyên văn `PHIEU-GIAY-TN-LH7`, cùng chỉ `P-TN7` |
| `TN-03` | Đạt | `S-LK7` có điều kiện và liên kết đầy đủ; `D-TN7` liệt kê chỉ `LK7` ở mỗi mốc theo `QC-TN7` |
| `TN-04` | Đạt | Quan sát sau vẫn thấy `LK7`; danh sách lượt ở mốc sau không thêm mã khác |
| `TN-05` | Đạt | `H-TN7` còn đủ hai dòng `QS-TN-1`, `QS-TN-2`, phân biệt giấy A/B |
| `TN-06` | Đạt | Phạm vi và kết luận đều giới hạn ở bộ giấy `LH7`, không tuyên bố hiệu lực cho tiếp nhận thực tế |

**Kết luận biên bản:** Đạt cả sáu tiêu chí trong phạm vi bộ giấy mô phỏng `YC1/LH7` theo `QC-TN7`: một phiếu, hai quan sát còn nguyên dấu vết, một `LK7` riêng biệt đủ điều kiện ở từng mốc. Không cộng hai mốc thành hai lượt; không dùng kết quả này để chấp nhận `YC2` hoặc chứng nhận một quy trình ngoài đời.

### 7.4. Vì sao sản phẩm mẫu được thiết kế như vậy?

1. **Tách bằng chứng xác nhận, phiếu, lượt và lịch sử:** từng tờ trả lời một câu hỏi khác nhau. Nhờ vậy, hai bản xác nhận trước không bị dùng thay cho bằng chứng về `LK7`; hai kênh giấy A/B của tiếp nhận cũng không bị đánh đồng với hai kênh xác nhận trước.
2. **Ghi danh sách theo từng mốc, không chỉ ghi tổng:** `D-TN7` cho biết lượt nào được tính và cho thấy kết quả không tăng ở mốc sau. Một số “1” đứng riêng không giải thích được lượt thuộc ca nào hoặc đã được chứng minh đủ điều kiện chưa.
3. **Giữ cả hai quan sát:** tính duy nhất của kết quả và tính đầy đủ của lịch sử là hai điều kiện cần đối chiếu riêng. Xóa một dòng có thể làm số liệu trông gọn hơn nhưng vi phạm `TN-05`.
4. **Dẫn quy tắc về đúng ca giấy:** `QC-TN7` là căn cứ cho yêu cầu một lượt trong bài này. Không biến lựa chọn cục bộ thành quy tắc phổ quát của cơ sở y tế hoặc của HL7 FHIR.

### 7.5. Hai nhánh làm thay đổi kết luận mẫu

- **Thiếu bằng chứng:** Biến thể độc lập bỏ tờ `S-LK7`, giữ các tờ còn lại như ca đầy đủ. Chưa đủ căn cứ riêng cho điều kiện và liên kết của lượt ở `TN-03`; kết luận chung chuyển thành **chưa đủ bằng chứng**, ghi rõ cần tờ kết quả lượt để đối chiếu. Không sao chép phần “Đạt” từ biên bản mẫu và không tự điền tờ thiếu.
- **Có mâu thuẫn rõ:** Biến thể độc lập có tờ kết quả `LK7` ghi một lịch hẹn khác, trong khi ca cần `LH7`. Đây là bằng chứng trái `TN-01`, không phải chỉ là thiếu thông tin; kết luận **không đạt tiêu chí liên kết**, giữ nguyên mâu thuẫn trong biên bản thay vì đổi mã để làm khớp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trên bài giấy |
|---|---|---|
| Chỉ có hai bản xác nhận `YC1 → LH7` nhưng công nhận tiếp nhận | Nhầm xác nhận với lượt; chưa có bằng chứng về `LK7` | Ghi **chưa đủ bằng chứng về tiếp nhận**; giới hạn điều đã chứng minh ở xác nhận, yêu cầu lớp giấy tiếp nhận và lượt |
| Cùng token xuất hiện hai lần nhưng thiếu `P-TN7 → LH7`, rồi đoán liên kết từ hậu tố | Nhầm hình thức mã với quan hệ đã chứng minh; có thể chấp nhận sai ca | Ghi **chưa đủ bằng chứng**; cần đúng tờ phiếu có căn cứ liên kết, không tự điền từ token |
| Có phiếu gắn `LH7` nhưng thiếu `S-LK7`, vẫn báo một lượt hợp lệ | Nhầm phiếu với kết quả lượt; điều kiện của lượt chưa được chứng minh | Ghi **chưa đủ bằng chứng**; chỉ rõ cần tờ kết quả lượt có điều kiện và liên kết, không dùng phiếu thay cho tờ đó |
| Có tờ `LK7` tham chiếu lịch hẹn khác nhưng đổi mã để khớp | Bỏ qua bằng chứng trái tiêu chí, che mất mâu thuẫn | Ghi **không đạt tiêu chí liên kết**; giữ nguyên nội dung tờ và nêu lịch hẹn trên tờ khác `LH7` |
| Quan sát sau dẫn sang lượt khác và cả hai đều đủ điều kiện trong cùng ca, nhưng bỏ lượt thứ hai khỏi kết luận | Chọn bằng chứng thuận lợi, làm sai yêu cầu một lượt của `QC-TN7` | Ghi **không đạt yêu cầu một lượt**; giữ cả hai quan sát và mô tả hai mã kết quả, không xóa dấu vết |
| Xóa một quan sát vì cho rằng lần lặp “không cần giữ” | Nhầm một kết quả với một lần quan sát; mất lịch sử bắt buộc | Ghi **không đạt tiêu chí lịch sử**; khôi phục trong bài tập từ bằng chứng nguồn nếu được cung cấp, không tự sáng tác quan sát bị mất |
| Bảng tổng hợp chỉ ghi “1” và được dùng làm căn cứ duy nhất | Không biết đó là lượt nào, thuộc ca nào và hợp lệ theo gì | Ghi **chưa đủ bằng chứng**; yêu cầu danh sách lượt từng mốc và tờ có liên kết, điều kiện tương ứng |
| Chấp nhận luôn `YC2` vì cùng `M1/T09` hoặc vì dùng phòng khác | Nhầm yêu cầu riêng thành cùng ca; bỏ qua xung đột `M1/T09` vẫn còn | Ghi **không đạt nếu dùng kết quả này cho YC2**; giữ kết quả từ chối của ca trước, chỉ kết luận `LH7/LK7` cho `YC1` |

Một lỗi khác là gọi đây là “hợp nhất hồ sơ trùng”. Bài không xét bản ghi người bệnh, không chứng minh cùng danh tính và không cho phép gộp các lượt khác nhau. Tính duy nhất của `LK7` chỉ có ý nghĩa trong phạm vi tiếp nhận giấy đang xét.

Về nguyên tắc lưu dấu vết, HL7 FHIR giải thích một sự kiện có thể được nhiều bên ghi nhận; số ghi nhận có thể nhiều hơn số sự kiện. Điều này giúp người học hiểu vì sao không thể suy số kết quả từ số dòng lịch sử. `H-TN7` vẫn chỉ là giấy học tập, không được tuyên bố tuân thủ chuẩn AuditEvent. [HL7 FHIR R4: AuditEvent, phần Background and Context](https://hl7.org/fhir/R4/auditevent.html#background)

## Bài thực hành

Mỗi câu dưới đây là một **biến thể độc lập** của ca mẫu. Không cộng dữ kiện giữa các câu. Chỉ viết kết luận trên giấy, không thực hiện thao tác với hệ thống hoặc hồ sơ thật.

### Bài 1: Có hai dòng thì có hai lượt?

Giữ nguyên toàn bộ bộ giấy ở mục 4. Một học viên ghi: “Quan sát A có `LK7`, quan sát B cũng có `LK7`, tổng cộng hai lượt hợp lệ”. Hãy sửa nhận định, nêu ba con số kèm đơn vị đếm và ít nhất hai tờ căn cứ.

### Bài 2: Chỉ còn xác nhận trước

Chỉ được xem `X-LH7` và bản khớp của `YC1` ở kênh xác nhận thứ hai. Không cung cấp lớp tiếp nhận giấy. Có được kết luận rằng đã có đúng một `LK7` không? Nêu chính xác phần đã chứng minh và phần còn thiếu.

### Bài 3: Token giống nhưng thiếu liên kết

Có hai quan sát giữ nguyên token `PHIEU-GIAY-TN-LH7`; trên phiếu `P-TN7` bị bỏ ô tham chiếu `LH7`. Các tờ còn lại vẫn được cung cấp như ca mẫu. Có được điền liên kết bằng cách đọc hậu tố của token không? Viết kết luận và chỉ ra tờ cần làm rõ.

### Bài 4: Kết quả thứ hai khác thật

Token và `LH7` không đổi. Tờ quan sát thứ hai dẫn đến một lượt hư cấu khác là `LK-X`; bảng tổng hợp ghi cả `LK7` và `LK-X` đều đủ điều kiện theo `QC-TN7` trong cùng ca. Có được bỏ `LK-X` để giữ kết luận một lượt không? Nêu tiêu chí bị vi phạm.

### Bài 5: Mượn kết quả của yêu cầu khác

Người trình bày nói: “`YC2` dùng phòng khác nên không ảnh hưởng; cứ dùng `LH7/LK7` để kết luận luôn cho `YC2`”. Hãy bác bỏ nhận định bằng hai dữ kiện nền, nhưng không đề xuất lịch thay thế hay giải pháp vận hành thật.

### Bài 6: Hoàn thiện biên bản có điểm chưa rõ

Biến thể độc lập: `QC-TN7`, `X-LH7`, `P-TN7`, `H-TN7`, `D-TN7` đều như mục 4. `S-LK7` vẫn ghi `LK7`, `LH7`, `P-TN7`, nhưng ô kết luận đủ điều kiện theo `QC-TN7` để trống; không có tờ khác bổ sung điều kiện này. Hai quan sát vẫn cùng thấy `LK7`; `D-TN7` vẫn tuyên bố chỉ `LK7` đủ điều kiện.

Viết biên bản ngắn gồm: phạm vi, số phiếu và quan sát đã chứng minh, kết quả từng tiêu chí `TN-01` đến `TN-06`, điểm chưa rõ, kết luận chung và đúng tờ cần bổ sung nội dung. Phân biệt điều tờ tổng hợp đang tuyên bố với bằng chứng riêng còn thiếu; không tự điền ô trống và không tạo lượt mới.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1:** Một phiếu tiếp nhận; hai quan sát lịch sử; một lượt riêng biệt đủ điều kiện. `H-TN7` chứng minh hai quan sát, `S-LK7` và `D-TN7` chứng minh cùng một `LK7`; `P-TN7` chứng minh phiếu. Không cộng ảnh chụp của hai mốc.

**Bài 2:** Không. Chỉ chứng minh một xác nhận `LH7` của `YC1` được nhìn thấy nhất quán. Chưa có phiếu tiếp nhận, bằng chứng liên kết và kết quả lượt, lịch sử quan sát tiếp nhận, hoặc tổng hợp giới hạn ca. Kết luận về lượt là “chưa đủ bằng chứng”, không tự nói đã có một hay chắc chắn không có lượt.

**Bài 3:** Không. Token không tự mang giá trị chứng minh quan hệ. `TN-02` về chuỗi token có thể phù hợp, nhưng liên kết bắt buộc trên `P-TN7` chưa được chứng minh đầy đủ, nên chưa chấp nhận ca. Cần làm rõ chính tờ phiếu, không sửa hộ từ suy đoán.

**Bài 4:** Không được bỏ. Có bằng chứng hai lượt riêng biệt cùng đủ điều kiện, trái `TN-03` và `TN-04`. Giữ cả hai quan sát, kết luận không đạt trong bộ giấy và ghi rõ mâu thuẫn với quy ước một lượt của ca.

**Bài 5:** `YC2` là yêu cầu riêng; vẫn xung đột tại `M1/T09` dù phòng khác. `LH7` là xác nhận của `YC1`; liên kết giấy của `LK7` chỉ quay về `LH7`, không chứng minh kết quả cho `YC2`. Dùng chung kết quả để chấp nhận `YC2` vi phạm `TN-01` và giới hạn phạm vi.

**Bài 6:** Biên bản chỉ xét ca giấy `YC1/LH7` theo `QC-TN7`. Đã chứng minh một phiếu `P-TN7` và hai quan sát `QS-TN-1`, `QS-TN-2`, cùng thấy mã `LK7`. `TN-01` đạt về liên kết; `TN-02` đạt về cùng phiếu/token; `TN-03` **chưa đủ bằng chứng** vì ô điều kiện của `S-LK7` còn trống, dù `D-TN7` tuyên bố chỉ có một lượt đủ điều kiện; `TN-04` đạt về cùng mã được thấy ở cả hai mốc và danh sách không đổi; `TN-05` đạt vì còn hai quan sát; `TN-06` đạt nếu biên bản giữ đúng giới hạn mô phỏng. Kết luận chung **chưa đủ bằng chứng**, chưa công nhận một lượt hợp lệ và cũng chưa có căn cứ nói không tồn tại lượt hợp lệ. Cần nội dung xác nhận điều kiện trên tờ `S-LK7` để đối chiếu theo `QC-TN7`; không suy ra từ `D-TN7` và không tự điền hộ. Một tiêu chí về cùng mã có thể đạt nhưng không thay thế tiêu chí hợp lệ đang thiếu căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lần quan sát và số lượt riêng biệt phải được ghi thành hai đại lượng khác nhau?
2. Điều kiện “một lượt” trong bài có phải quy tắc phổ quát của HL7 FHIR không? Căn cứ trực tiếp ở đâu?
3. Nếu bỏ toàn bộ chữ `LH7` ra khỏi hình thức token nhưng vẫn có các ô tham chiếu rõ ràng, bằng chứng liên kết có tự mất không?
4. Vì sao một dòng mang mã `LK7` chưa đủ để chứng minh đó là lượt đủ điều kiện của ca `LH7`?
5. “Thiếu tờ chứng minh liên kết” khác “tờ được cung cấp chỉ sang lịch hẹn khác” ở loại kết luận nào?
6. Một bộ giấy đầy đủ có hai mốc, mỗi mốc chỉ có `LK7`; vì sao không được cộng thành hai lượt, cũng không được xóa bớt một mốc?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

**Câu 1:** Quan sát là lần nhìn thấy đã được ghi; lượt riêng biệt là kết quả được chứng minh trong phạm vi ca. Một kết quả có thể được nhìn thấy nhiều lần, nên đếm dòng lịch sử thay cho kết quả sẽ làm tăng sai số lượt.

**Câu 2:** Không. Căn cứ trực tiếp là `QC-TN7` của ca giấy. Appointment trong FHIR có thể dẫn đến một hoặc nhiều Encounter; bài chỉ dùng chuẩn để phân biệt khái niệm, không suy một quy tắc duy nhất cho mọi ca. [HL7 FHIR R4 – Appointment](https://hl7.org/fhir/R4/appointment.html)

**Câu 3:** Không tự mất. Hình thức token không phải căn cứ của liên kết; căn cứ nằm ở tham chiếu trên phiếu và tờ kết quả. Nếu quy ước token của bộ giấy thay đổi thì phải đối chiếu tính nhất quán của token riêng, không dùng chữ trong token để khẳng định hay phủ nhận quan hệ.

**Câu 4:** Cần tờ kết quả gắn rõ với cả phiếu và `LH7`, có điều kiện theo `QC-TN7` và được đối chiếu với tổng hợp từng mốc. Mã chỉ là nhãn; nó không tự chứng minh phạm vi hay tính hợp lệ.

**Câu 5:** Thiếu tờ là **chưa đủ bằng chứng** cho liên kết, chưa biết quan hệ đúng hay sai. Tờ hiện có chỉ sang lịch hẹn khác là bằng chứng trái yêu cầu `LH7`, nên **không đạt tiêu chí liên kết**; không làm hai tình huống này thành cùng một kết luận.

**Câu 6:** Hai mốc đang mô tả cùng danh sách `LK7`, không phải hai tập lượt độc lập để cộng dồn. Cả hai mốc vẫn phải được giữ để chứng minh lần quan sát sau không làm xuất hiện lượt khác; xóa mốc sẽ mất lịch sử mà `TN-05` yêu cầu.

</details>

## Checklist nghiệm thu

- [ ] Giới hạn kết luận ở bộ giấy `YC1/LH7` theo `QC-TN7`, không dùng làm giấy cho phép tiếp nhận thật.
- [ ] Giữ nguyên bối cảnh `LH7/T09`, `P1/NS1/M1`; bản `YC1` khớp ở kênh trước vẫn chỉ cùng `LH7`.
- [ ] Không mượn kết quả cho `YC2`; nêu đúng xung đột `M1/T09` vẫn còn dù phòng khác.
- [ ] Đối chiếu riêng `X-LH7`, `P-TN7`, `S-LK7`, `H-TN7`, `D-TN7`, không thay bằng một lời tóm tắt.
- [ ] Kiểm tra `P-TN7` có tham chiếu `LH7` và điều kiện theo `QC-TN7`, không đoán từ `PHIEU-GIAY-TN-LH7`.
- [ ] Kiểm tra `S-LK7` ghi `LK7`, gắn cả `LH7` và `P-TN7`, có căn cứ đủ điều kiện theo quy ước.
- [ ] Giữ cả `QS-TN-1` và `QS-TN-2`, phân biệt giấy A/B, đối chiếu cùng token nguyên văn và cùng phiếu.
- [ ] Đọc danh sách lượt riêng biệt tại từng mốc trên `D-TN7`; không cộng hai mốc hoặc số dòng quan sát thành số lượt.
- [ ] Điền kết quả và căn cứ cho đủ `TN-01` đến `TN-06`; không kết luận đạt chung khi còn thiếu căn cứ bắt buộc.
- [ ] Tách “chưa đủ bằng chứng” khỏi bằng chứng mâu thuẫn “không đạt”; giữ nguyên tờ và lịch sử khi nêu ngoại lệ.
- [ ] Ghi rõ “một lượt” là quy ước của ca học tập, không là quy tắc phổ quát của FHIR hay bảo đảm cho các ca khác.
- [ ] Chỉ sử dụng dữ liệu hư cấu và kết luận hành chính trên giấy; không bổ sung thao tác tiếp nhận thật, chuyên môn y tế, tài chính hoặc triển khai kỹ thuật.

## 8. Tóm tắt

Kết quả chấp nhận của ca mẫu có thể viết ngắn: **một `LH7` đã xác nhận từ trước; một phiếu tiếp nhận giấy được nhìn thấy hai lần; hai quan sát được giữ; một `LK7` riêng biệt đủ điều kiện được chứng minh bằng các tờ liên kết nhất quán.** Thiếu liên kết hay bằng chứng lượt thì dừng ở “chưa đủ bằng chứng”, không suy ra từ xác nhận trước hoặc hình thức token.

## Tài liệu tham khảo

Các nguồn chính thức đã được mở đối chiếu; chỉ dùng cho phân biệt khái niệm, không làm hướng dẫn triển khai:

1. [HL7 FHIR R4 – Encounter, Scope và Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): phân biệt thông tin lượt với lịch hẹn; ý nghĩa của lượt phụ thuộc bối cảnh nghiệp vụ. Không suy tình trạng thực tế từ một xác nhận trước.
2. [HL7 FHIR R4 – Appointment](https://hl7.org/fhir/R4/appointment.html): lịch hẹn và lượt là hai khái niệm khác nhau; không có quy tắc phổ quát một lịch hẹn chỉ sinh một lượt. Quy tắc duy nhất trong bài do `QC-TN7` đặt cho ca giấy.
3. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): phân biệt sự kiện với các ghi nhận về sự kiện. Bài không thiết kế nhật ký kỹ thuật hoặc khẳng định bộ giấy đáp ứng một chuẩn tích hợp.
