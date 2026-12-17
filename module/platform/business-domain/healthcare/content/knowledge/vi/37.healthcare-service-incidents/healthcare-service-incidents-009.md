# Đối chiếu phục hồi để phát hiện dịch vụ, mẫu hoặc giao dịch bị ghi lặp

> **Trọng tâm bài học:** phân biệt lặp nguyên trạng với mâu thuẫn nội dung, thiếu và ngoài chuẩn khi đọc hai bảng thẻ giấy tĩnh. **Nguyên tắc cốt lõi:** mỗi kết luận phải dựa trên bộ nhãn nhận diện, nội dung và kỳ vọng của đề; tổng điểm bằng nhau không thay cho bằng chứng trên từng dòng.

> **Phạm vi bắt buộc: bài tập giấy, hoàn toàn giả lập.** Trong toàn bài, “dịch vụ”, “mẫu” và “giao dịch” chỉ là tên của **ba họ thẻ hành chính đồ chơi không mang ngữ nghĩa nghiệp vụ thực**. Riêng **“mẫu” chỉ là nhãn của một biểu mẫu giấy trơ**, không chỉ bất kỳ vật liệu hay đối tượng chuyên môn nào. Người học chỉ so sánh hai ảnh chụp bảng thẻ tĩnh do đề bài cung cấp. Điểm trên thẻ là **điểm trò chơi không quy đổi**, không phải tiền, quyền lợi hay đại lượng chuyên môn. “Phục hồi” trong tiêu đề chỉ là tên bối cảnh của bài tập đối chiếu giấy, không phải hướng dẫn phục hồi hệ thống. Không dùng dữ liệu thật, không thao tác hệ thống, không hướng dẫn nghiệp vụ lâm sàng, thanh toán hoặc kỹ thuật khôi phục.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Ghi rõ phạm vi của hai bảng tĩnh trước khi so sánh, gồm họ thẻ, mã thẻ và phiên bản được phép đối chiếu.
2. Phân biệt bốn loại phát hiện: lặp nguyên trạng, cùng nhãn nhưng khác nội dung, thiếu so với bảng chuẩn và xuất hiện ngoài bảng chuẩn.
3. Chứng minh từng kết luận bằng tọa độ dòng trên hai bảng giấy, thay vì chỉ dựa vào tổng điểm.
4. Tính lại chênh lệch điểm giả lập, chỉ rõ phần đã giải thích và phần còn chưa đủ căn cứ.
5. Viết kết luận có giới hạn: phát hiện trên bảng giấy không đồng nghĩa với việc được sửa, gộp hoặc loại bỏ đối tượng thực.

## 1. Bối cảnh và giới hạn

Trong chương **Sự cố vận hành** của BUSINESS_DOMAIN_HEALTHCARE, bài học này giới hạn ở cách diễn đạt yêu cầu đối chiếu thông qua một mô hình giấy an toàn. Không được suy diễn các thẻ thành hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả hoặc nghĩa vụ viện phí. Những đối tượng thực đó nằm ngoài tình huống của bài.

Bài không nhắc lại quy trình BA tổng quát. Trọng tâm là tránh kết luận “bị ghi lặp” quá sớm khi đối chiếu một tập thẻ có nhiều loại sai khác.

## 2. Quy ước của mô hình thẻ

### 2.1. Ba họ thẻ là những nhãn đóng

| Nhãn hiển thị | Ký hiệu | Nghĩa duy nhất trong bài |
|---|---|---|
| Dịch vụ | D | Họ thẻ giấy D; không mô tả dịch vụ thật |
| Mẫu | M | Họ biểu mẫu giấy trơ M; không biểu diễn vật liệu hay công việc chuyên môn |
| Giao dịch | G | Họ thẻ giấy G; không biểu diễn thanh toán, chuyển giá trị hoặc sự kiện hệ thống |

Không có quan hệ ngầm giữa D, M và G. Một thẻ D không tạo ra thẻ M hoặc thẻ G. Không dùng quy trình y tế hay tài chính để đoán một thẻ còn thiếu. Mọi quan hệ được phép dùng phải được đề bài ghi rõ; tình huống chính dưới đây không quy định quan hệ chéo nào.

### 2.2. Các cột được phép so sánh

| Cột | Ý nghĩa trong bài tập |
|---|---|
| Tọa độ dòng | Vị trí in trên bảng giấy, giúp người đọc chỉ đúng dòng; không phải danh tính thẻ |
| Họ | Một trong D, M hoặc G |
| Mã thẻ | Chuỗi giả lập không chứa thông tin của người thật |
| Phiên bản | Nhãn bản in giả lập, như v1; không được tự suy thứ tự hợp lệ nếu đề chưa quy định |
| Dấu nội dung | Một ký tự đồ chơi như A, B, C; không chứa nội dung chuyên môn |
| Điểm | Số nguyên của trò chơi, không quy đổi và không phát sinh quyền hay nghĩa vụ |

**Bộ nhãn nhận diện** trong bài này là: **họ + mã thẻ + phiên bản**. Hai dòng có cùng mã nhưng khác họ hoặc khác phiên bản không tự động là cùng một thẻ trong phạm vi đối chiếu.

Hai khái niệm cần tách riêng:

- **Một thẻ dự kiến:** một bộ nhãn nhận diện đã có trong bảng chuẩn của đề bài.
- **Một lần xuất hiện:** một dòng in trong bảng đem đối chiếu. Một thẻ dự kiến có thể xuất hiện nhiều lần trên bảng này.

Đếm dòng không phải đếm thẻ dự kiến. Đây là lý do cần giữ cả tọa độ dòng và bộ nhãn nhận diện trong phiếu phát hiện.

## 3. Chốt hợp đồng đối chiếu trước khi tính

Trong tình huống này, người ra đề trao hai bảng giấy cố định:

- **Bảng A:** chuẩn riêng của bài tập; mỗi bộ nhãn nhận diện được in đúng một lần.
- **Bảng B:** ảnh chụp bảng thẻ cần đối chiếu với A; người học không biết trước dòng nào đúng.

Quy ước “A là chuẩn” chỉ có hiệu lực vì đề bài tuyên bố như vậy. Không được mang quy ước này áp dụng cho tài liệu thật hoặc coi bảng có ít dòng hơn là đáng tin hơn.

Phiếu phạm vi của ca chính:

| Mục | Quy ước đã được đề xác nhận |
|---|---|
| Đối tượng | Thẻ D, M, G trong hai bảng giấy A và B |
| Bản in thuộc phạm vi | v1 |
| Số lần xuất hiện dự kiến | Một dòng cho mỗi bộ nhãn có trong A |
| Dữ kiện nội dung | So sánh cả dấu nội dung và điểm |
| Dòng không có trong A | Ghi thành phát hiện riêng; không tự bổ sung vào chuẩn |
| Cùng bộ nhãn nhưng khác nội dung | Chưa đủ căn cứ gọi là lặp nguyên trạng |
| Sản phẩm được phép tạo | Phiếu đối chiếu và kết luận trên giấy |
| Điều không được suy ra | Hành động sửa dữ liệu, thực hiện nghiệp vụ hoặc quyền can thiệp hệ thống |

Nếu thiếu một quy ước làm thay đổi kết luận, hãy ghi “chưa đủ dữ kiện”. Không được bù dữ kiện thiếu bằng kiến thức về vận hành cơ sở y tế. Ở đây, ba họ thẻ không có ngữ nghĩa thực để suy đoán như vậy.

### 3.1. Sơ đồ lập luận trên giấy

Sơ đồ mô tả thứ tự lập luận của người học, không phải thao tác trên hệ thống. Nhánh thiếu dữ kiện chỉ cho phép ghi quan sát và câu hỏi còn mở; không tự đi tiếp đến kết luận khớp hoặc lặp.

```mermaid
flowchart TD
    A["Hai bảng thẻ giấy tĩnh"] --> B["Đọc chuẩn, phiên bản và kỳ vọng số lần"]
    B --> C{"Đủ quy ước và cột so sánh?"}
    C -->|Không| D["Ghi điều quan sát được và điều chưa đủ dữ kiện"]
    C -->|Có| E["Liệt kê bộ nhãn trong hợp hai bảng"]
    E --> F["So vị trí xuất hiện, dấu nội dung và điểm"]
    F --> G["Ghi khớp, lặp, mâu thuẫn, thiếu hoặc ngoài chuẩn"]
    G --> H["Lập phiếu với tọa độ bằng chứng"]
    H --> I["Đếm dòng, đếm bộ nhãn và phân rã điểm riêng"]
    I --> J["Kiểm lại phạm vi của kết luận"]
    D --> J
    J --> K["Nộp bản phân tích giấy, giữ nguyên hai bảng"]
```

Số nhóm và tổng điểm là hai kết quả khác nhau trên phiếu. Nếu một cột thiếu chỉ ảnh hưởng một nhóm, có thể kết luận về nhóm khác đủ dữ kiện, nhưng phải giữ trạng thái chưa đủ căn cứ của nhóm bị thiếu.

## 4. Bốn nhóm phát hiện cần phân biệt

### 4.1. Lặp nguyên trạng trên bảng B

Một nhóm chỉ được gọi là **lặp nguyên trạng** khi:

- Có cùng họ, mã thẻ và phiên bản.
- Có cùng dấu nội dung và điểm.
- Xuất hiện nhiều hơn một lần, trong khi đề quy định một lần.
- Bộ nhãn và nội dung đó phù hợp với một dòng chuẩn trong A.

Ví dụ: hai dòng D / D-101 / v1 / A / 8 có thể chứng minh một lần xuất hiện dư trong phạm vi bài tập. Hai tọa độ dòng khác nhau không làm chúng trở thành hai thẻ dự kiến khác nhau.

### 4.2. Cùng bộ nhãn, khác nội dung

Hai dòng cùng bộ nhãn nhưng dấu nội dung hoặc điểm khác nhau tạo ra **mâu thuẫn nội dung**. Việc chúng đứng cạnh nhau hoặc có điểm bằng nhau không giải quyết được mâu thuẫn.

Người học chỉ ghi rõ phần giống, phần khác và điều còn thiếu. Không tự chọn dòng đứng trước, dòng có dấu đẹp hơn hoặc dòng có điểm lớn hơn làm dòng đúng.

### 4.3. Thiếu so với bảng A

Một bộ nhãn có trong A nhưng không xuất hiện trong B là **thiếu trên ảnh chụp B theo phạm vi đề**. Kết luận này không nói vì sao thiếu, cũng không chứng minh đối tượng thực đã mất.

Không dùng một thẻ khác có cùng điểm để bù cho thẻ thiếu. Điểm là thuộc tính của thẻ trong bài tập, không thay thế danh tính thẻ.

### 4.4. Xuất hiện ngoài bảng A

Một bộ nhãn có trong B nhưng không có trong A là **ngoài chuẩn của bài tập**. Chưa có căn cứ coi đó là thẻ hợp lệ mới, bản thay thế hay thẻ lặp.

Đặc biệt, một mã gần giống mã khác không đủ để kết luận hai mã là một. Bài này không có quy tắc gộp mã.

## 5. Ví dụ hoàn chỉnh: đối chiếu hai bảng tĩnh

Sản phẩm đầu-cuối của ca này gồm phiếu phạm vi ở mục 3, bảng đối chiếu đủ nhóm ở mục 5, phân rã điểm ở mục 6, phiếu phát hiện và kết luận ở mục 7, cùng tiêu chí nghiệm thu ở mục 9. Đầu ra chỉ là bản phân tích trên giấy; không có bước thay đổi bảng A hoặc B.

Tất cả mã, dấu và điểm dưới đây được tạo riêng cho bài học. Các hàng chỉ là thẻ giấy, không đại diện cho người, hoạt động chuyên môn hoặc khoản thanh toán.

### 5.1. Bảng A: sáu thẻ chuẩn của đề bài

| Tọa độ | Họ | Mã thẻ | Phiên bản | Dấu nội dung | Điểm |
|---|---|---|---|---|---:|
| A01 | D | D-101 | v1 | A | 8 |
| A02 | D | D-102 | v1 | B | 8 |
| A03 | M | M-201 | v1 | C | 5 |
| A04 | M | M-202 | v1 | D | 7 |
| A05 | G | G-301 | v1 | E | 13 |
| A06 | G | G-302 | v1 | F | 9 |

Bảng A có **6 bộ nhãn khác nhau**, 6 dòng và **50 điểm**. D-101 và D-102 cùng có 8 điểm nhưng là hai thẻ khác nhau.

### 5.2. Bảng B: chín lần xuất hiện cần đối chiếu

| Tọa độ | Họ | Mã thẻ | Phiên bản | Dấu nội dung | Điểm |
|---|---|---|---|---|---:|
| B01 | D | D-101 | v1 | A | 8 |
| B02 | D | D-101 | v1 | A | 8 |
| B03 | D | D-102 | v1 | B | 8 |
| B04 | M | M-201 | v1 | C | 5 |
| B05 | M | M-201 | v1 | X | 5 |
| B06 | G | G-301 | v1 | E | 13 |
| B07 | G | G-301 | v1 | E | 13 |
| B08 | G | G-302 | v1 | F | 9 |
| B09 | G | G-303 | v1 | H | 4 |

Bảng B có **9 dòng**, **6 bộ nhãn khác nhau** và **73 điểm**. Việc số bộ nhãn của B bằng số bộ nhãn của A không chứng minh hai bảng tương đương: M-202 vắng mặt, còn G-303 chỉ xuất hiện ở B.

### 5.3. Đối chiếu từng bộ nhãn

| Nhóm | Dòng chuẩn | Dòng trên B | Kết luận có căn cứ |
|---|---|---|---|
| D / D-101 / v1 | A01 | B01, B02 | Lặp nguyên trạng: hai lần xuất hiện thay vì một |
| D / D-102 / v1 | A02 | B03 | Khớp theo phạm vi đề |
| M / M-201 / v1 | A03 | B04, B05 | Mâu thuẫn dấu C và X; không gọi cả nhóm là lặp nguyên trạng |
| M / M-202 / v1 | A04 | Không có | Thiếu trên B |
| G / G-301 / v1 | A05 | B06, B07 | Lặp nguyên trạng: hai lần xuất hiện thay vì một |
| G / G-302 / v1 | A06 | B08 | Khớp theo phạm vi đề |
| G / G-303 / v1 | Không có | B09 | Ngoài chuẩn của bài tập |

Có **7 nhóm trong tập hợp hai bảng**, không phải 6: năm nhóm cùng xuất hiện, một nhóm chỉ ở A và một nhóm chỉ ở B.

Đối với M-201, B04 khớp A03 còn B05 khác dấu. Có thể ghi “một dòng khớp chuẩn và một dòng cùng bộ nhãn nhưng khác dấu”. Không được viết “hai bản giống nhau” chỉ vì chúng đều có 5 điểm.

### 5.4. Ba quyết định thiết kế của phiếu đối chiếu

1. **Dùng bộ nhãn gồm đủ ba phần:** họ, mã và phiên bản ngăn việc coi hai bản in khác phạm vi là cùng thẻ. Tọa độ chỉ dùng chỉ dẫn bằng chứng, nên B01/B02 có thể cùng nhận diện D-101 mà vẫn là hai lần xuất hiện.
2. **Giữ cả dấu nội dung lẫn điểm:** B04/B05 cùng 5 điểm nhưng dấu C/X khác nhau. Phiếu phải ghi mâu thuẫn thay vì che mất khác biệt bằng một phép đếm hoặc tổng điểm.
3. **Lập danh sách từ cả hai bảng:** cách này giữ được cả M-202 chỉ có ở A và G-303 chỉ có ở B. Chỉ xem những mã có trong B sẽ bỏ sót thẻ thiếu; chỉ xem A sẽ bỏ sót thẻ ngoài chuẩn.

**Nhánh biên:** nếu đề không xác nhận A là chuẩn, không được dùng các nhãn “thiếu so với chuẩn” hay “ngoài chuẩn” như kết luận đã chốt. Khi ấy đầu ra chỉ nêu bộ nhãn chỉ có ở A, chỉ có ở B, các khác biệt nội dung và câu hỏi cần đề bài xác nhận; phép cộng điểm vẫn là phép cộng của hai bảng đã cho.

## 6. Đối chiếu số lượng và điểm, không đánh đồng hai việc

### 6.1. Số dòng dư không bằng số nhóm lặp

- D-101 có 2 lần xuất hiện; với kỳ vọng 1 lần, có **1 lần xuất hiện dư nguyên trạng**.
- G-301 cũng có **1 lần xuất hiện dư nguyên trạng**.
- Như vậy có **2 nhóm lặp nguyên trạng**, tương ứng **2 lần xuất hiện dư nguyên trạng** trong ca này.

Nếu một nhóm xuất hiện 4 lần, kỳ vọng 1 lần, thì nhóm đó có 3 lần xuất hiện dư. Không báo thành 4 “thẻ lặp” và cũng không báo thành 3 nhóm lặp.

M-201 vẫn là nhóm mâu thuẫn nội dung. Không gộp nhóm này vào thống kê lặp nguyên trạng để làm số liệu có vẻ đầy đủ hơn.

### 6.2. Phân rã chênh lệch điểm của hai bảng

Tổng điểm trên A:

**8 + 8 + 5 + 7 + 13 + 9 = 50 điểm.**

Tổng điểm trên B:

**8 + 8 + 8 + 5 + 5 + 13 + 13 + 9 + 4 = 73 điểm.**

Chênh lệch B so với A là **+23 điểm trò chơi**. Có thể giải thích phép tính tĩnh này như sau:

| Thành phần so với A | Chênh lệch điểm | Ý nghĩa được phép ghi |
|---|---:|---|
| Thêm một lần D-101 nguyên trạng | +8 | Phần gắn với nhóm lặp đã chứng minh |
| Thêm một lần G-301 nguyên trạng | +13 | Phần gắn với nhóm lặp đã chứng minh |
| B05 cùng bộ nhãn M-201, khác dấu | +5 | Phần thuộc mâu thuẫn nội dung, chưa phải lặp nguyên trạng |
| Không có M-202 trên B | −7 | Phần thiếu theo chuẩn đề |
| G-303 chỉ có trên B | +4 | Phần ngoài chuẩn đề |
| **Tổng** | **+23** | Khớp chênh lệch tổng của hai bảng |

Phép tính **8 + 13 + 5 − 7 + 4 = 23** chứng minh rằng chênh lệch số học đã được phân rã hết theo các dòng đã cho. Nó **không** giải quyết dấu X của B05 và không làm G-303 trở nên hợp lệ.

Nếu chỉ xét hai nhóm lặp nguyên trạng, phần tương ứng là **21 điểm**, không phải toàn bộ 23 điểm chênh lệch. Báo “23 điểm đều do ghi lặp” là sai.

### 6.3. Vì sao không nên chỉ giữ một dòng cho mỗi bộ nhãn?

Nếu tùy tiện giữ một dòng cho mỗi bộ nhãn trên B và cộng điểm, người học có thể thu được **47 điểm**:

**8 + 8 + 5 + 13 + 9 + 4 = 47.**

Con số này vẫn chứa G-303 ngoài chuẩn, vẫn thiếu M-202 và che khuất mâu thuẫn C/X của M-201. Đây chỉ là minh họa hậu quả của một phép rút gọn trên giấy, **không phải đề xuất chỉnh sửa**.

Kết luận đúng phải có hai lớp độc lập:

1. **Lớp nhận diện:** biết thẻ nào khớp, lặp, thiếu, ngoài chuẩn hoặc mâu thuẫn.
2. **Lớp số học:** biết từng nhóm đóng góp bao nhiêu điểm vào chênh lệch tĩnh.

Một lớp đạt không bù cho lớp kia chưa đạt.

## 7. Ghi phiếu phát hiện để người khác kiểm tra được

Một phiếu ngắn nhưng kiểm tra được nên chứa các cột sau:

| Mã phát hiện | Bộ nhãn liên quan | Bằng chứng trên giấy | Phân loại | Kết luận giới hạn |
|---|---|---|---|---|
| F01 | D / D-101 / v1 | A01; B01, B02 | Lặp nguyên trạng | B có một lần xuất hiện nguyên trạng vượt kỳ vọng |
| F02 | M / M-201 / v1 | A03; B04, B05 | Mâu thuẫn nội dung | B05 khác dấu chuẩn; chưa có quy tắc giải thích dấu X |
| F03 | M / M-202 / v1 | A04; không có dòng tương ứng ở B | Thiếu | Chỉ khẳng định vắng trên ảnh chụp B |
| F04 | G / G-301 / v1 | A05; B06, B07 | Lặp nguyên trạng | B có một lần xuất hiện nguyên trạng vượt kỳ vọng |
| F05 | G / G-303 / v1 | Không có ở A; B09 | Ngoài chuẩn | Đề chưa xác nhận đây là thẻ dự kiến |

Hai nhóm khớp D-102 và G-302 cũng cần được ghi nhận trong bảng đối chiếu tổng ở mục 5.3; chỉ liệt kê phát hiện bất thường không thay thế được việc kiểm đủ phạm vi.

Trong lớp học có thể chia ba vai:

- **Người lập phiếu:** chỉ ghi quan sát dựa trên hai bảng đã cho.
- **Người đối chiếu độc lập:** kiểm lại tọa độ, dấu nội dung, điểm và phép cộng.
- **Người duyệt bài tập:** xác nhận kết luận nào được dữ kiện hỗ trợ, đánh dấu điều chưa được giải thích.

Các vai này chỉ được xem bảng giả lập của bài. Không vai nào được suy ra quyền xem hoặc thay đổi dữ liệu thực. Không ghi tên, mã định danh hay thông tin của người thật vào phiếu.

### Một cách viết kết luận cho ca chính

> Trên hai bảng giấy A và B thuộc phạm vi v1, có hai nhóm lặp nguyên trạng: D-101 tại B01/B02 và G-301 tại B06/B07. M-201 có mâu thuẫn dấu nội dung; M-202 thiếu trên B; G-303 nằm ngoài chuẩn A. Hai nhóm còn lại khớp. Tổng điểm B cao hơn A 23 điểm, trong đó 21 điểm gắn với hai lần xuất hiện dư nguyên trạng. Toàn bộ chênh lệch số học đã giải thích được, nhưng các vấn đề nhận diện và nội dung chưa được coi là đã giải quyết. Kết luận chỉ áp dụng cho bảng giấy của bài tập.

Không thay đoạn cuối bằng “đã phục hồi thành công” hoặc “có thể tiếp tục vận hành”. Hai bảng tĩnh không cung cấp bằng chứng cho những phát biểu đó.

## 8. Những nhánh dễ nhầm và cách giới hạn kết luận

| Tình huống trên giấy | Điều được kết luận | Điều không được tự suy |
|---|---|---|
| Hai mã khác nhau có cùng điểm | Chỉ bằng nhau về điểm | Là cùng một thẻ |
| Cùng họ và mã, khác phiên bản | Hai bộ nhãn khác nhau theo quy ước của bài | Bản này được phép thay bản kia |
| Cùng bộ nhãn, khác dấu hoặc điểm | Mâu thuẫn nội dung cần được ghi riêng | Chọn một dòng rồi coi phần còn lại là lặp |
| Cùng mã nhưng khác họ D/M/G | Hai bộ nhãn khác nhau | Có quan hệ thay thế hoặc liên đới |
| Một dòng thiếu dấu nội dung | Chưa đủ cột để chứng minh khớp toàn bộ | Bỏ qua cột trống và xác nhận nguyên trạng |
| Tổng điểm hai bảng bằng nhau | Chỉ xác nhận một phép cộng tổng bằng nhau | Không có thẻ thiếu, thừa hay lặp |
| Bộ nhãn chỉ có ở B | Ngoài chuẩn đề | Được tự đưa vào A |
| Người học không biết bảng nào là chuẩn | Chỉ mô tả khác biệt giữa hai bảng | Tự gọi bảng ít dòng hơn là bảng đúng |

Ví dụ về tổng điểm bằng nhau: một thẻ 8 điểm thiếu đi và một thẻ khác 8 điểm xuất hiện thêm có thể giữ nguyên tổng. Chênh lệch bằng 0 vẫn không chứng minh danh sách thẻ đúng.

Nếu đề chưa chỉ rõ phạm vi phiên bản hoặc kỳ vọng số lần xuất hiện, kết quả phải dừng ở mô tả quan sát. Không hạ thấp tiêu chuẩn bằng chứng để có một kết luận dứt khoát.

## 9. Yêu cầu nghiệm thu đối với sản phẩm bài tập

Một bản đối chiếu có thể được chấp nhận về **độ đầy đủ của phân tích** khi đáp ứng các điều kiện sau:

- Có tên hai bảng giấy, phạm vi họ thẻ, phiên bản và quy ước một lần xuất hiện.
- Liệt kê đủ 7 nhóm trong tập hợp A và B của ca chính.
- Phân biệt đúng hai nhóm lặp nguyên trạng với một nhóm mâu thuẫn nội dung.
- Chỉ đúng M-202 bị thiếu và G-303 ngoài chuẩn; không cho hai nhóm bù trừ nhau.
- Mỗi phát hiện dẫn đúng tọa độ dòng và chỉ rõ cột dùng làm bằng chứng.
- Số dòng, số bộ nhãn và tổng điểm được báo riêng, không dùng thay thế nhau.
- Phân rã được +23 điểm, trong đó +21 điểm thuộc các lần xuất hiện dư nguyên trạng.
- Giữ nguyên điều chưa đủ căn cứ trong kết luận và không đề xuất can thiệp thực.

**Chấp nhận bản phân tích** không có nghĩa là **chấp nhận bảng B như một bản đúng**. Người duyệt có thể đồng ý rằng phiếu phát hiện đã đầy đủ trong khi các phát hiện trên B vẫn còn nguyên.

Đây là một ranh giới quan trọng khi viết yêu cầu: tiêu chí đánh giá chất lượng đối chiếu khác tiêu chí đánh giá đối tượng đang được đối chiếu.

Các tiêu chí có thể viết thành các câu kiểm tra cho đúng ca giấy này:

| Mã | Cho trước | Khi người học đối chiếu | Thì đầu ra phải có |
|---|---|---|---|
| AC01 | A01 và B01/B02 cùng bộ nhãn, dấu A, 8 điểm; kỳ vọng một lần | Đánh giá D-101 | Một nhóm lặp nguyên trạng, một lần dư; dẫn đủ ba tọa độ |
| AC02 | A03 mang C; B04 mang C, B05 mang X; tất cả cùng 5 điểm | Đánh giá M-201 | Một dòng khớp và một dòng khác dấu; không gọi cả nhóm là lặp nguyên trạng |
| AC03 | A04 không có dòng tương ứng ở B; B09 không có dòng tương ứng ở A | Kiểm độ phủ | Hai phát hiện riêng: thiếu M-202 và ngoài chuẩn G-303, không bù trừ danh tính |
| AC04 | Tổng A là 50, tổng B là 73 | Kiểm số học | Chênh lệch +23, phân rã +8 +13 +5 −7 +4; chỉ +21 gắn với lặp nguyên trạng |
| AC05 | Một bản đề phụ không chỉ rõ bảng chuẩn | Đọc bản đề phụ thay cho ca chính | Giữ kết luận ở mức khác biệt quan sát được, ghi thiếu quy ước; không tự chọn chuẩn |

Đây là điều kiện đánh giá bản phân tích, không là chỉ dẫn thực hiện hành động ngoài bảng giấy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách viết sai | Nguyên nhân và hệ quả trên bài giấy | Cách sửa cụ thể |
|---|---|---|
| “B nhiều dòng hơn nên chắc chắn có thẻ lặp” | Chỉ xét tổng số dòng, bỏ qua ngoài chuẩn và khác phiên bản; có thể gán sai loại phát hiện | Đối chiếu đủ từng bộ nhãn với chuẩn và kỳ vọng. Sai: coi cả 9 dòng B là bằng chứng lặp. Đúng: dẫn B01/B02 hoặc B06/B07 và dòng chuẩn tương ứng |
| “Hai dòng đều 5 điểm nên giống nhau” | Bỏ qua dấu nội dung; mâu thuẫn C/X bị che | Ghi cả dấu và điểm. B04/B05 cùng 5 điểm nhưng khác dấu, nên ghi mâu thuẫn nội dung |
| “Chỉ cần tổng điểm về 50 là xong” | Dùng một đại lượng tổng thay danh tính; thẻ thiếu và ngoài chuẩn có thể triệt tiêu về điểm | Báo riêng độ phủ bộ nhãn và số học. Giữ kết luận về M-202, G-303 dù một tổng số tình cờ khớp |
| “Bỏ dòng thứ hai trong nhóm là giải quyết được” | Lấy thứ tự in làm căn cứ và vượt yêu cầu đề; có thể che mâu thuẫn | Giữ nguyên hai bảng. Chỉ lập phiếu dẫn tọa độ, nội dung, kỳ vọng và điều chưa đủ căn cứ |
| “Người duyệt đồng ý phiếu nên B không còn vấn đề” | Nhầm chất lượng lập luận với tình trạng đối tượng được mô tả; kết luận vượt bằng chứng | Viết “bản phân tích đủ phạm vi; các phát hiện trên B vẫn được ghi nhận”. Không suy ra kết luận về khả năng vận hành |
| “Có thể áp dụng nguyên trạng cho hoạt động y tế thực” | Gán ngữ nghĩa thật cho nhãn đồ chơi; suy sai phạm vi, quyền và thẩm quyền | Giữ D/M/G là ba họ thẻ trơ; mọi kết luận chỉ thuộc ca giấy, không chuyển thành quy tắc hoặc hướng dẫn nghiệp vụ thật |

## Bài thực hành

Các ca độc lập, tăng từ đối chiếu đầy đủ đến dữ kiện thiếu và thiết kế nghiệm thu. Chỉ dùng ba họ thẻ giấy trơ và điểm trò chơi không quy đổi; không cộng điểm giữa các ca.

### Bài 1. Đối chiếu đầy đủ với một bản in ngoài phạm vi

Tiếp tục dùng đúng ba họ thẻ đồ chơi và điểm không quy đổi. Không bổ sung ý nghĩa nghiệp vụ thật cho bất kỳ dòng nào.

**Dữ kiện.**

Bảng C là chuẩn của bài tập mới, với bản in thuộc phạm vi **v1**, kỳ vọng một lần xuất hiện cho mỗi bộ nhãn.

| Tọa độ | Họ | Mã thẻ | Phiên bản | Dấu nội dung | Điểm |
|---|---|---|---|---|---:|
| C01 | D | D-401 | v1 | J | 6 |
| C02 | M | M-401 | v1 | K | 4 |
| C03 | G | G-401 | v1 | L | 10 |

Bảng E cần đối chiếu:

| Tọa độ | Họ | Mã thẻ | Phiên bản | Dấu nội dung | Điểm |
|---|---|---|---|---|---:|
| E01 | D | D-401 | v1 | J | 6 |
| E02 | D | D-401 | v1 | J | 6 |
| E03 | M | M-401 | v1 | K | 4 |
| E04 | G | G-401 | v2 | L | 10 |
| E05 | G | G-402 | v1 | N | 3 |

Đề không cho phép v2 thay v1. Hai ca A/B và C/E độc lập, không cộng điểm qua hai ca.

**Yêu cầu đầu ra.**

1. Đếm số dòng và số bộ nhãn khác nhau của từng bảng.
2. Chỉ ra nhóm lặp nguyên trạng, nhóm khớp và mọi sai khác về phạm vi.
3. Giải thích vì sao E04 không làm C03 trở thành khớp.
4. Tính tổng điểm C, tổng điểm E và phân rã chênh lệch.
5. Viết kết luận không quá bốn câu, chỉ dựa trên các bảng giấy.

### Bài 2. Tổng điểm bằng nhau nhưng danh sách khác nhau

**Dữ kiện.** P là chuẩn, chỉ v1, mỗi bộ nhãn dự kiến xuất hiện một lần. Q là bảng cần đối chiếu. Hai bảng độc lập với mọi ca khác trong bài.

| Bảng / tọa độ | Họ | Mã thẻ | Phiên bản | Dấu nội dung | Điểm |
|---|---|---|---|---|---:|
| P01 | D | D-501 | v1 | P | 6 |
| P02 | M | M-501 | v1 | Q | 4 |
| P03 | G | G-501 | v1 | R | 10 |
| Q01 | D | D-501 | v1 | P | 6 |
| Q02 | D | D-501 | v1 | P | 6 |
| Q03 | M | M-501 | v1 | Q | 4 |
| Q04 | G | G-502 | v1 | S | 4 |

**Yêu cầu đầu ra.** Lập bảng đối chiếu đủ các bộ nhãn trong hợp P/Q; ghi số dòng, số bộ nhãn của mỗi bảng và số nhóm lặp. Tính hai tổng điểm, phân rã chênh lệch và viết kết luận tối đa ba câu giải thích vì sao tổng bằng nhau chưa đủ để xác nhận Q khớp P.

### Bài 3. Thiếu nội dung và thiếu kỳ vọng số lần

**Dữ kiện.** R được đề xác nhận là chuẩn và phạm vi là v1. Đề quy định họ M kỳ vọng một lần cho mỗi bộ nhãn, nhưng **chưa quy định kỳ vọng số lần của họ D**. Chữ “không được cung cấp” ở S02 là thông báo thiếu dữ kiện, không phải một dấu nội dung đồ chơi.

| Bảng / tọa độ | Họ | Mã thẻ | Phiên bản | Dấu nội dung | Điểm |
|---|---|---|---|---|---:|
| R01 | M | M-601 | v1 | T | 5 |
| R02 | D | D-601 | v1 | U | 7 |
| S01 | M | M-601 | v1 | T | 5 |
| S02 | M | M-601 | v1 | Không được cung cấp | 5 |
| S03 | D | D-601 | v1 | U | 7 |
| S04 | D | D-601 | v1 | U | 7 |

**Yêu cầu đầu ra.** Viết phiếu hai dòng, mỗi dòng nêu quan sát chắc chắn, kết luận chưa được phép chốt và dữ kiện còn thiếu. Soạn hai câu hỏi gửi **người ra đề trong lớp**, chỉ hỏi về bảng giấy. Nêu số nhóm lặp nguyên trạng có thể chứng minh đầy đủ theo hợp đồng hiện tại, không đoán cột trống hoặc kỳ vọng của D. Không dùng tổng điểm để bù các dữ kiện thiếu.

### Bài 4. Thiết kế bộ đầu ra và tiêu chí nghiệm thu

**Dữ kiện.** H là chuẩn; v1 thuộc phạm vi; mỗi bộ nhãn trong H kỳ vọng một lần. K là bảng đối chiếu. Mọi điểm là điểm đồ chơi không quy đổi.

| Bảng / tọa độ | Họ | Mã thẻ | Phiên bản | Dấu nội dung | Điểm |
|---|---|---|---|---|---:|
| H01 | D | D-701 | v1 | V | 3 |
| H02 | M | M-701 | v1 | W | 6 |
| H03 | G | G-701 | v1 | Y | 8 |
| K01 | D | D-701 | v1 | V | 3 |
| K02 | D | D-701 | v1 | V | 3 |
| K03 | M | M-701 | v1 | W | 6 |
| K04 | M | M-701 | v1 | Z | 6 |
| K05 | G | G-702 | v1 | A | 8 |

**Yêu cầu đầu ra.** Nộp phiếu phạm vi ngắn, bảng đủ các nhóm với tọa độ bằng chứng, bảng phân rã điểm và kết luận tối đa bốn câu. Viết ba tiêu chí “Cho trước / Khi / Thì” lần lượt kiểm lặp nguyên trạng, mâu thuẫn dấu và việc không dùng thiếu/ngoài chuẩn bù nhau. Phân biệt chấp nhận bản phân tích với xác nhận bảng K khớp chuẩn. Chỉ dùng ba vai học tập đã nêu ở mục 7; không thêm quyền ngoài việc đọc và nhận xét bảng giấy.

<details>
<summary>Đáp án gợi ý cho cả 4 bài thực hành</summary>

### Đáp án bài 1

- C có 3 dòng, 3 bộ nhãn; E có 5 dòng, 4 bộ nhãn.
- D / D-401 / v1 có một lần xuất hiện dư nguyên trạng tại E01/E02. M / M-401 / v1 khớp tại C02/E03.
- G / G-401 / v1 có ở C03 nhưng không có trên E. E04 mang v2, ngoài phạm vi v1; không có quy tắc cho phép thay thế. G / G-402 / v1 tại E05 nằm ngoài chuẩn C.
- Tổng C là 20 điểm, tổng E là 29 điểm; chênh lệch +9 điểm.
- Phân rã trên giấy: +6 do một lần D-401 dư nguyên trạng; −10 do không có G-401/v1; +10 do G-401/v2 ngoài phạm vi; +3 do G-402 ngoài chuẩn. Tổng là +9.
- Không được kết luận rằng chỉ có một vấn đề vì toàn bộ chênh lệch không lớn. Việc v1 thiếu và v2 xuất hiện là hai quan sát riêng theo hợp đồng đề bài, dù cùng mã và cùng điểm.

Kết luận gợi ý: “Trên bảng C/E, D-401 có một lần dư nguyên trạng, M-401 khớp; G-401/v1 thiếu, còn G-401/v2 và G-402/v1 ngoài chuẩn. E cao hơn C 9 điểm theo phân rã đã nêu. Hai bảng chưa khớp phạm vi và danh sách thẻ dù chênh lệch số học đã được giải thích.” Lý do phải giữ cả hai bộ nhãn G-401 là phiên bản thuộc bộ nhãn nhận diện và đề không cho phép thay thế.

### Đáp án bài 2

| Bộ nhãn | Bằng chứng | Kết luận |
|---|---|---|
| D / D-501 / v1 | P01; Q01, Q02 | Một nhóm lặp nguyên trạng, một lần dư |
| M / M-501 / v1 | P02; Q03 | Khớp |
| G / G-501 / v1 | P03; không có ở Q | Thiếu trên Q |
| G / G-502 / v1 | Không có ở P; Q04 | Ngoài chuẩn |

P có 3 dòng, 3 bộ nhãn; Q có 4 dòng, 3 bộ nhãn. Hợp hai bảng có 4 bộ nhãn, không phải 3. Hai tổng đều 20 điểm: P = 6 + 4 + 10; Q = 6 + 6 + 4 + 4. Phân rã chênh lệch: **+6 −10 +4 = 0**.

Kết luận gợi ý: “Q có D-501 dư một lần nguyên trạng, thiếu G-501 và có G-502 ngoài chuẩn; M-501 khớp. Tổng điểm bằng nhau do các sai khác triệt tiêu về số học. Danh sách và số lần xuất hiện của Q chưa khớp P.” Hai mã G khác nhau nên điểm không thể thay thế bằng chứng danh tính.

### Đáp án bài 3

| Nhóm | Quan sát chắc chắn | Chưa được chốt | Dữ kiện cần bổ sung từ đề |
|---|---|---|---|
| M / M-601 / v1 | S01 khớp R01; S02 cùng bộ nhãn và cùng 5 điểm, chưa có dấu; số lần xuất hiện 2 vượt kỳ vọng 1 | Chưa chứng minh S02 nguyên trạng hoặc khác dấu R01 | Dấu nội dung của S02 |
| D / D-601 / v1 | S03/S04 cùng bộ nhãn, dấu U và 7 điểm, đều khớp nội dung R02 | Chưa chứng minh vượt kỳ vọng số lần; không tự gọi là nhóm lặp nguyên trạng theo hợp đồng | Kỳ vọng số lần xuất hiện của bộ nhãn D-601/v1 |

Hai câu hỏi: (1) “Trong đề giấy, dấu nội dung của S02 là gì?” (2) “Đề quy định D-601/v1 dự kiến xuất hiện bao nhiêu lần trên S?” **Chưa có nhóm nào đủ cả điều kiện nội dung và kỳ vọng để chứng minh lặp nguyên trạng**. Điều này không xác nhận S không có vấn đề: nhóm M đã có số lần vượt kỳ vọng, còn loại sai khác nội dung chưa đủ căn cứ; nhóm D thiếu kỳ vọng để kết luận dư.

### Đáp án bài 4

Phiếu phạm vi: “H là chuẩn; K là bảng đối chiếu; ba họ D/M/G trơ, v1; kỳ vọng một lần cho mỗi bộ nhãn trong H; so đủ dấu và điểm; chỉ lập bản phân tích giấy.”

| Bộ nhãn | Bằng chứng | Phân loại |
|---|---|---|
| D / D-701 / v1 | H01; K01, K02 | Một nhóm lặp nguyên trạng, một lần dư |
| M / M-701 / v1 | H02; K03, K04 | K03 khớp; K04 khác dấu W/Z, nhóm mâu thuẫn |
| G / G-701 / v1 | H03; không có ở K | Thiếu trên K |
| G / G-702 / v1 | Không có ở H; K05 | Ngoài chuẩn |

H có 3 dòng, 3 bộ nhãn và **17 điểm**. K có 5 dòng, 3 bộ nhãn và **26 điểm**; hợp hai bảng có 4 bộ nhãn. Chênh lệch **+9 = +3 +6 −8 +8**: lần D dư +3; dòng K04 thuộc nhóm mâu thuẫn +6; thiếu G-701 −8; ngoài chuẩn G-702 +8. Chỉ **3 điểm** gắn với lặp nguyên trạng; không gọi toàn bộ +9 là do lặp.

| Cho trước | Khi | Thì |
|---|---|---|
| H01 và K01/K02 đủ cột, kỳ vọng một lần | Kiểm D-701/v1 | Phiếu nêu một nhóm lặp, một lần dư và đủ tọa độ |
| H02, K03/K04 cùng bộ nhãn nhưng dấu W/Z | Kiểm M-701/v1 | Phiếu tách dòng khớp và dòng khác dấu; không gọi cả nhóm là lặp nguyên trạng |
| H03 thiếu ở K, K05 không có ở H; cả hai 8 điểm | Kiểm độ phủ | Ghi hai phát hiện riêng dù −8 +8 = 0 |

Kết luận gợi ý: “Bản phân tích đã phủ đủ bốn nhóm và giải thích chênh lệch +9 điểm. K có một nhóm lặp nguyên trạng, một nhóm mâu thuẫn, một nhóm thiếu và một nhóm ngoài chuẩn. Chấp nhận bản phân tích chỉ xác nhận lập luận đầy đủ, không xác nhận K khớp H. Ba vai trong lớp chỉ đọc, kiểm và nhận xét trên giấy, giữ nguyên H/K.” Lý do tách hai loại chấp nhận là một phiếu có thể mô tả chính xác những sai khác vẫn còn trên bảng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai tọa độ dòng khác nhau chưa đủ chứng minh có hai thẻ dự kiến khác nhau?
2. Nếu cùng bộ nhãn nhưng khác dấu, tổng điểm có thể giúp chọn dấu đúng không? Vì sao?
3. Khi nào được dùng nhãn “thiếu so với chuẩn” thay cho “chỉ có ở bảng A”?
4. Một nhóm xuất hiện bốn lần, kỳ vọng một lần, mọi cột đều khớp chuẩn: có bao nhiêu nhóm lặp và bao nhiêu lần dư?
5. Tại sao phải liệt kê bộ nhãn từ hợp cả hai bảng thay vì chỉ từ bảng cần đối chiếu?
6. Việc người duyệt chấp nhận phiếu phát hiện có thay đổi tình trạng của hai bảng đầu vào không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tọa độ chỉ vị trí in, còn thẻ dự kiến được nhận diện bằng họ, mã và phiên bản. Hai vị trí có thể là hai lần xuất hiện của cùng một bộ nhãn.
2. Không. Tổng điểm không mã hóa dấu đúng; một dấu khác vẫn có thể đi kèm cùng điểm. Chỉ dữ kiện chuẩn và quy ước đề mới hỗ trợ kết luận về nội dung.
3. Khi đề xác nhận bảng A là chuẩn, phạm vi đối chiếu đã rõ và bộ nhãn trong A không có ở bảng kia. Nếu chưa có quy ước chuẩn thì chỉ được mô tả sự có mặt khác nhau.
4. Có một nhóm lặp nguyên trạng và ba lần xuất hiện dư, vì 4 −1 = 3. Đếm nhóm và đếm lần dư trả lời hai câu hỏi khác nhau.
5. Hợp hai bảng giữ được cả nhóm chỉ có ở chuẩn và nhóm chỉ có ở bảng đối chiếu. Chỉ lấy một phía sẽ bỏ sót một loại sai khác dù phép cộng tổng có đúng.
6. Không. Người duyệt xác nhận chất lượng bản phân tích; hai bảng tĩnh vẫn nguyên trạng và các phát hiện còn đó. Không suy từ việc duyệt phiếu sang quyền thay đổi đối tượng thật.

</details>

## Checklist trước khi xuất bản

- [ ] Tôi đã giữ “mẫu” đúng nghĩa biểu mẫu giấy trơ và không gán nghĩa chuyên môn cho D/M/G.
- [ ] Tôi chỉ sử dụng mã, dấu và điểm giả lập của đúng ca đang giải.
- [ ] Tôi đã ghi rõ chuẩn đối chiếu, phiên bản và kỳ vọng số lần xuất hiện.
- [ ] Tôi phân biệt tọa độ dòng với bộ nhãn nhận diện thẻ.
- [ ] Tôi đã so sánh đủ họ, mã, phiên bản, dấu nội dung và điểm.
- [ ] Tôi không gộp mâu thuẫn nội dung vào lặp nguyên trạng.
- [ ] Tôi không dùng tổng điểm hoặc số lượng bộ nhãn để bỏ qua thẻ thiếu/ngoài chuẩn.
- [ ] Mỗi phát hiện có tọa độ giấy để người khác kiểm lại.
- [ ] Kết luận nêu rõ điều đã chứng minh và điều chưa được giải thích.
- [ ] Tôi không suy từ bài tập sang quyền sửa dữ liệu hoặc thực hiện công việc ngoài mô hình giấy.

**Điểm cần nhớ:** đối chiếu đáng tin là giải thích được từng nhóm khác biệt bằng bằng chứng đúng phạm vi. Một tổng điểm khớp, một số dòng giảm hoặc một phiếu đã được duyệt đều không thay thế được việc chứng minh danh tính và nội dung của từng thẻ trong bài tập.

## Tài liệu tham khảo

Các nguồn dưới đây chỉ hỗ trợ khái niệm chất lượng, bằng chứng và phạm vi kết luận của bản đối chiếu. Quy ước thẻ và các con số là quy ước riêng của bài giấy, không phải quy trình được các nguồn này quy định; không triển khai hệ thống hoặc áp dụng cho hoạt động thực.

1. [GOV.UK — The Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework). Tra mục “Data quality dimensions” để phân biệt tính duy nhất, tính đầy đủ và tính nhất quán; dùng làm nền cho việc không đánh đồng lặp, thiếu và mâu thuẫn.
2. [W3C — Data on the Web Best Practices: Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/). Tra “Vocabulary Overview” và “Quality Measurement” để phân biệt tiêu chí chất lượng, kết quả đo và nhận xét chất lượng; ở đây chỉ vận dụng vào cách viết phiếu giấy.
3. [W3C — Data on the Web Best Practices](https://www.w3.org/TR/dwbp/). Tra các mục “Data Quality” và “Data Versioning” để tham khảo cách nêu giới hạn chất lượng và chỉ dấu phiên bản; không suy diễn một phiên bản được tự thay thế phiên bản khác trong đề.
