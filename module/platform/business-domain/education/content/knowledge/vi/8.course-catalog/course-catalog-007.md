# Chuỗi điều kiện kết hợp nhiều học phần

> **Trọng tâm bài học:** chuẩn hóa các nhánh điều kiện nhiều học phần thành cây ALL/ANY, rồi kiểm chứng bằng hồ sơ học tập có hiệu lực của đúng khóa. **Nguyên tắc cốt lõi:** thỏa tiên quyết không đồng nghĩa đăng ký thành công; quyết định còn phải đúng chương trình, phiên bản chính sách, gói đồng đăng ký, lịch và chỗ của lớp cụ thể.

## Mục tiêu học tập

- Phân biệt điều kiện tham chiếu học phần với kiểm tra tham chiếu lớp học phần, lần đăng ký và lần thi.
- Chuyển mô tả có AND/OR lồng nhau thành cây điều kiện không làm mất ngữ nghĩa.
- Đánh giá THỎA, KHÔNG THỎA và CHƯA XÁC MINH bằng kết quả chính thức, kể cả học lại, phúc khảo và công nhận tín chỉ.
- Đặc tả kết quả đầu-cuối của gói đăng ký, tách lý do học thuật khỏi trùng lịch, hết chỗ và danh sách chờ.
- Thiết kế tiêu chí nghiệm thu có truy vết chương trình áp dụng cho khóa, phiên bản chính sách và bằng chứng ra quyết định.

## 1. Bài toán nghiệp vụ: điều kiện không chỉ là một học phần đứng trước

Trong danh mục học phần, câu “đạt học phần A trước khi đăng ký học phần B” mới là trường hợp đơn giản. Khi chương trình đào tạo có nhiều nhánh kiến thức, điều kiện của một học phần có thể là:

- Phải đạt đồng thời nhiều học phần nền tảng.
- Phải đạt một trong các học phần thay thế nhau.
- Phải đạt một nhánh gồm nhiều học phần, hoặc một nhánh khác có cấu trúc khác.
- Phải đạt điều kiện trước đó và học đồng thời một học phần thực hành.
- Phải tích lũy đủ một số tín chỉ trong nhóm học phần, không tính trùng học phần tương đương.

Phân tích đúng chuỗi điều kiện giúp trả lời ba câu hỏi khác nhau:

1. **Đường học:** Người học cần hoàn thành những gì để có thể đi tới học phần đích?
2. **Điều kiện đăng ký tại một thời điểm:** Hồ sơ hiện có đã thỏa quy tắc đang áp dụng chưa?
3. **Khả năng ghi danh thực tế:** Có lớp học phần phù hợp, không trùng lịch và còn chỗ hay không?

Không được dùng câu trả lời của câu hỏi thứ nhất thay cho hai câu còn lại. Có một đường học hợp lệ không đồng nghĩa được đăng ký ngay; đủ điều kiện học thuật cũng không đồng nghĩa đã giữ được chỗ.

Bài này tập trung vào cấu trúc và cách kiểm chứng các điều kiện học vụ kết hợp nhiều học phần. Mọi quy tắc cụ thể dưới đây đều thuộc **tình huống giả định**, không phải quy định chung cho tất cả cơ sở đào tạo.

## 2. Chốt đúng đối tượng trước khi viết quy tắc

| Đối tượng | Ý nghĩa trong chuỗi điều kiện | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục; có mã, nội dung và số tín chỉ theo phiên bản | TIN201 – Cấu trúc dữ liệu |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có kỳ học, lịch, giảng viên và sức chứa | TIN201-N01 trong HK1 năm học 2028–2029 |
| Kỳ học | Khung thời gian học vụ; là căn cứ phân biệt học trước và học đồng thời | HK1 năm học 2028–2029 |
| Lần đăng ký | Quan hệ người học đăng ký một lớp học phần trong một đợt; có trạng thái riêng | Đăng ký DKG-015 đã xác nhận |
| Lần thi | Một lần đánh giá gắn với quá trình học hoặc đăng ký theo quy định của trường | Thi lần đầu LT-01, thi lại LT-02; phúc khảo sửa kết quả của lần thi liên quan, không tự tạo lần thi mới |
| Kết quả học phần có hiệu lực | Kết luận học vụ được phép dùng để xét điều kiện | Đạt, được công nhận tín chỉ, bị hủy kết quả |
| Chương trình áp dụng | Phiên bản chương trình gắn với người học/khóa, có thể kèm quyết định chuyển đổi | CNTT-K2027-v1 |

Một lần đăng ký đã xác nhận chưa phải là kết quả đạt. Một lần thi có điểm cũng chưa chắc là kết quả học phần được công bố chính thức. Một người có thể có nhiều lần đăng ký và nhiều lần thi cho cùng một học phần nhưng chỉ được tính tín chỉ tích lũy theo cách mà chính sách áp dụng cho phép.

**Điểm cần thống nhất:** quy tắc tiên quyết thường tham chiếu **học phần và kết quả được công nhận**, còn kiểm tra trùng lịch và sức chứa tham chiếu **lớp học phần cụ thể**. Không dùng mã lớp học phần thay cho mã học phần trong quy tắc tiên quyết.

## 3. Ngữ cảnh chính sách của tình huống xuyên suốt

Giả sử Trường Minh Hòa có:

- Chương trình **CNTT-K2027-v1**, áp dụng cho khóa K2027.
- Chính sách học vụ **HV-2027.1**, được cơ sở đào tạo xác nhận áp dụng cho nhóm người học này và đợt đăng ký đang xét.
- Đợt đăng ký cho **HK1 năm học 2028–2029**.
- Thời điểm kiểm tra là lúc xử lý yêu cầu đăng ký; kết quả học phần chỉ được dùng khi đã được công bố hoặc công nhận chính thức và còn hiệu lực.
- Học phần đang học, điểm thi chưa công bố, dự kiến hoàn thành và yêu cầu phúc khảo chưa được giải quyết không tạo thêm một kết quả đạt.
- Học lại không tự xóa kết quả đạt cũ. Nếu có quyết định hủy hoặc thay thế kết quả, hệ thống phải dùng trạng thái hiệu lực sau quyết định.
- Tín chỉ được công nhận từ bên ngoài có thể thỏa điều kiện “đạt học phần” nếu quyết định công nhận chỉ rõ học phần đích trong chương trình này.
- Học phần thực hành thuộc gói đồng đăng ký phải được xác nhận cùng gói, trừ khi người học đã đạt học phần đó từ trước. Đứng trong danh sách chờ chưa được coi là đã đăng ký thành công.

Đây là một bộ giả định có phiên bản để học cách phân tích. Khi áp dụng ở trường khác, phải thay bằng quy định và quyết định thực tế của trường đó, gồm cả phạm vi áp dụng, ngày hiệu lực và điều khoản chuyển tiếp.

### Danh mục minh họa

| Mã | Học phần | Tín chỉ | Điều kiện liên quan trong ví dụ |
|---|---|---:|---|
| TIN101 | Nhập môn lập trình | 3 | Không xét điều kiện trong bài này |
| TIN201 | Cấu trúc dữ liệu | 3 | Phải đạt TIN101 |
| TIN202 | Cơ sở dữ liệu | 3 | Phải đạt TIN101 |
| TOA201 | Toán rời rạc | 3 | Không xét điều kiện trong bài này |
| THK201 | Xác suất thống kê | 3 | Không xét điều kiện trong bài này |
| TIN310 | Kỹ thuật dữ liệu | 3 | Áp dụng biểu thức kết hợp ở mục 4 |
| TIN311 | Thực hành kỹ thuật dữ liệu | 1 | Đã đạt, hoặc đồng đăng ký được xác nhận cùng TIN310 |

TIN310 và TIN311 là **hai học phần**, không phải hai lớp của cùng một học phần. Mỗi học phần có thể được mở thành nhiều lớp học phần với lịch và sức chứa khác nhau.

## 4. Diễn đạt chính xác AND, OR và các nhóm lồng nhau

### 4.1. “Và”: phải thỏa tất cả

`Đạt TIN201 VÀ đạt TIN202` có nghĩa là thiếu bất kỳ học phần nào cũng chưa đủ điều kiện.

Khi viết bằng lời, nên dùng “phải đạt đồng thời cả…” thay cho dấu phẩy không rõ nghĩa. Chuỗi “TIN201, TIN202” có thể bị hiểu thành danh sách cần đạt tất cả hoặc danh sách được chọn một.

### 4.2. “Hoặc”: tối thiểu một nhánh

`Đạt TOA201 HOẶC đạt THK201` có nghĩa là đạt một trong hai đã đủ; đạt cả hai vẫn thỏa. Đây là **hoặc bao hàm**, không phải “chỉ được chọn đúng một”.

Nếu nghiệp vụ yêu cầu đúng một lựa chọn, phải mô tả thành quy tắc riêng. Không để lập trình viên tự suy từ chữ “hoặc”.

### 4.3. Nhóm lồng nhau quyết định ý nghĩa

Điều kiện tiên quyết của TIN310 trong chương trình CNTT-K2027-v1 là:

> Phải đạt TIN201, đồng thời phải đạt TIN202 hoặc đạt cả TOA201 và THK201.

Biểu thức chuẩn hóa:

```text
P(TIN310) =
  ĐẠT(TIN201)
  VÀ
  (
    ĐẠT(TIN202)
    HOẶC
    (ĐẠT(TOA201) VÀ ĐẠT(THK201))
  )
```

Có hai nhánh thỏa điều kiện:

- Nhánh 1: TIN201 + TIN202.
- Nhánh 2: TIN201 + TOA201 + THK201.

Không được biến thành “đạt bất kỳ hai trong bốn học phần”. Người đạt TIN202 và TOA201 nhưng chưa đạt TIN201 vẫn không thỏa. Người đạt TIN201 và TOA201 nhưng chưa đạt TIN202 lẫn THK201 cũng chưa thỏa.

| TIN201 | TIN202 | TOA201 | THK201 | Tiên quyết TIN310 |
|---|---|---|---|---|
| Đạt | Đạt | Chưa đạt | Chưa đạt | Thỏa qua nhánh 1 |
| Đạt | Chưa đạt | Đạt | Đạt | Thỏa qua nhánh 2 |
| Đạt | Chưa đạt | Đạt | Chưa đạt | Chưa thỏa |
| Chưa đạt | Đạt | Đạt | Đạt | Chưa thỏa |
| Đạt | Đạt | Đạt | Đạt | Thỏa; không cần chọn duy nhất một nhánh |

Điều kiện đồng đăng ký của TIN311 được xét **sau khi hiểu đúng loại quan hệ**, không trộn vào “đạt trước”:

```text
C(TIN310) =
  ĐẠT(TIN311)
  HOẶC
  XÁC_NHẬN_CÙNG_GÓI(TIN310, TIN311, kỳ đang xét)
```

Một kết quả đánh giá cho cả yêu cầu có thể có dạng:

```text
Có thể xác nhận yêu cầu đăng ký =
  P(TIN310)
  VÀ C(TIN310)
  VÀ đáp ứng giới hạn học vụ của người học
  VÀ không trùng lịch của các lớp được chọn
  VÀ cấp được chỗ cho toàn bộ gói
```

“Cấp được chỗ” là điều kiện xử lý giao dịch, không phải điều kiện tiên quyết của học phần trong danh mục.

### 4.4. “Đủ k học phần” khác “đủ k tín chỉ”

Hai quy tắc sau không tương đương:

- Đạt ít nhất 2 học phần trong nhóm.
- Tích lũy ít nhất 6 tín chỉ trong nhóm.

Nếu nhóm có học phần 2, 3 và 4 tín chỉ, hai học phần 2 + 3 tín chỉ thỏa quy tắc thứ nhất nhưng chưa thỏa quy tắc thứ hai. Học phần 2 + 4 tín chỉ thỏa cả hai.

Đối với điều kiện theo nhóm, phải chốt:

- Danh sách thành viên theo phiên bản chương trình.
- Đếm số học phần hay tổng tín chỉ.
- Số tín chỉ dùng theo danh mục nào khi học phần đổi số tín chỉ.
- Học phần tương đương hoặc thay thế có được tính không.
- Một nguồn tín chỉ đã công nhận có được dùng cho nhiều yêu cầu không.
- Một học phần có thể đồng thời thỏa nhiều nhóm hay phải phân bổ vào một nhóm duy nhất.

Các câu trả lời phải đến từ quy định áp dụng. Không mặc định cộng tín chỉ của mọi lần học hoặc mọi mã học phần đã được ánh xạ.

## 5. Phân tích chuỗi nhiều tầng bằng đồ thị

Với quan hệ tiên quyết, có thể vẽ mũi tên từ học phần cần đạt trước tới học phần đích:

```text
TIN101 ──► TIN201 ──────────────────────┐
   └─────► TIN202 ──┐                  │
                   ├── một nhánh ─────┤──► TIN310
TOA201 ────────────┤                  │
THK201 ────────────┘                  │
                 TOA201 và THK201 là một nhóm AND
```

Sơ đồ đơn giản chỉ cho thấy các học phần liên quan. **Danh sách mũi tên không đủ biểu diễn AND/OR**. Nếu nhìn mọi mũi tên vào TIN310 là điều kiện bắt buộc, người đọc sẽ tưởng phải đạt cả bốn học phần. Biểu thức hoặc cây điều kiện mới là mô tả quyết định.

Cây điều kiện dưới đây diễn đạt đúng các nhóm lồng nhau. Mũi tên đi từ nhóm đến thành phần để phân rã biểu thức, **không** diễn đạt thứ tự học:

```mermaid
flowchart TD
    ROOT["ALL: tiên quyết TIN310"] --> T201["ĐẠT TIN201"]
    ROOT --> CHOICE["ANY: ít nhất một nhánh"]
    CHOICE --> T202["ĐẠT TIN202"]
    CHOICE --> PAIR["ALL: đủ cả hai học phần"]
    PAIR --> M201["ĐẠT TOA201"]
    PAIR --> S201["ĐẠT THK201"]
```

### 5.1. Chuỗi phục vụ lập kế hoạch

Người học mới chưa đạt học phần nào cần nhìn xa hơn điều kiện trực tiếp của TIN310. TIN101 mở đường tới TIN201 và TIN202. Nếu các học phần tiên quyết phải hoàn thành ở kỳ trước, việc xếp TIN101 cùng kỳ với TIN201 không tự làm cho TIN201 hợp lệ.

Đường học khả thi còn phụ thuộc lịch mở lớp. Một nhánh ít tín chỉ hơn chưa chắc giúp học sớm hơn nếu học phần trong nhánh đó chỉ được mở vào một kỳ nhất định.

Không xác định “đường ngắn nhất” chỉ bằng số học phần. Cần nêu rõ mục tiêu: ít tín chỉ phải học thêm, ít kỳ chờ, ít xung đột lịch hay ít chi phí học lại.

### 5.2. Không tự áp lại toàn bộ quy tắc hiện hành cho kết quả đã có

Đối với đăng ký TIN310, điều kiện trực tiếp yêu cầu kết quả đạt TIN201. Khi người học đã có kết quả TIN201 hợp lệ, không được tự ý truy ngược rồi loại kết quả đó chỉ vì:

- Quy định tiên quyết của TIN201 đã thay đổi sau khi người học hoàn thành.
- TIN201 được công nhận từ một cơ sở khác theo quyết định hợp lệ.
- Dữ liệu lịch sử của TIN101 không được di chuyển đầy đủ sang hệ thống mới.

Việc truy chuỗi giúp lập kế hoạch và phát hiện bất thường dữ liệu. Nó không tự tạo thẩm quyền thu hồi kết quả học tập đã được cơ sở đào tạo xác nhận. Nếu chính sách yêu cầu kiểm tra bổ sung thì phải có điều khoản và phạm vi áp dụng cụ thể.

### 5.3. Chu trình cần được phân loại, không chỉ phát hiện

Nếu A bắt buộc đạt B **trước**, còn B bắt buộc đạt A **trước**, người chưa đạt cả hai không có điểm bắt đầu. Cần cảnh báo khi công bố danh mục và chuyển người có thẩm quyền xử lý.

Tuy nhiên, không phải mọi quan hệ quay lại đều là lỗi:

- A và B được phép học đồng thời có thể tạo thành một gói hợp lệ.
- A yêu cầu “B hoặc C”, B yêu cầu A, nhưng C không phụ thuộc A: vẫn có đường đi qua C. Một bộ dò chu trình trên đồ thị phẳng có thể báo quá mức.
- Ngoại lệ công nhận tín chỉ có thể mở một đường cho một người học, nhưng không chứng minh cấu hình chương trình cho người học mới là hợp lệ.

Vì vậy phải giữ loại cạnh “đạt trước”/“đồng đăng ký” và cấu trúc AND/OR khi kiểm tra khả năng hoàn thành chuỗi. Không sửa lỗi bằng cách bỏ qua một cạnh trong lúc đăng ký.

## 6. Dữ liệu cần có để kiểm chứng một yêu cầu

Một quyết định có thể giải thích được cần ghi nhận các nhóm dữ liệu sau:

| Nhóm dữ liệu | Nội dung tối thiểu |
|---|---|
| Người học và chương trình áp dụng | Mã người học, khóa, ngành/chuyên ngành, phiên bản chương trình, quyết định chuyển chương trình nếu có |
| Quy tắc áp dụng | Cơ sở đào tạo, mã quy tắc, phiên bản, phạm vi, kỳ/đợt áp dụng, thời điểm hiệu lực, điều khoản chuyển tiếp |
| Cây điều kiện | Toán tử ALL/ANY, các học phần hoặc nhóm đích, ngưỡng số lượng/tín chỉ, loại quan hệ |
| Bằng chứng học tập | Kết quả học phần còn hiệu lực, các lần đăng ký liên quan, nguồn điểm chính thức, quyết định công nhận |
| Lớp được yêu cầu | Mã lớp học phần, kỳ học, lịch, nhóm thực hành, sức chứa và trạng thái mở đăng ký |
| Quyết định | Thời điểm, dữ liệu/phiên bản đã dùng, kết quả từng nhánh, lý do, người duyệt ngoại lệ nếu có |

### 6.1. Phiên bản không chỉ là một trường ngày hiệu lực

Cùng một ngày, hai người học có thể dùng hai quy tắc khác nhau vì thuộc hai khóa hoặc có quyết định chuyển chương trình khác nhau.

Cần phân biệt:

- Phiên bản mới nhất của danh mục đang được biên soạn.
- Phiên bản đã công bố cho một đợt đăng ký.
- Phiên bản chương trình thực sự áp dụng cho người học.
- Quy tắc chuyển tiếp được phép ưu tiên hơn điều kiện thông thường.

Không lấy “bản mới nhất” làm mặc định cho mọi người. Nếu chưa xác định được quy tắc áp dụng, kết luận phải là chưa thể xác minh, không phải tự chọn bản có điều kiện dễ hơn.

### 6.2. Công nhận tín chỉ không chỉ là so khớp tên

Quyết định công nhận phải chỉ rõ đích được thỏa. “Đã học Database ở trường cũ” chưa đủ để tự đánh dấu đạt TIN202.

Trong ví dụ, nếu quyết định QD-CN-18 công nhận một kết quả ngoài trường tương đương TIN202 của CNTT-K2027-v1, kết quả đó có thể làm nhánh TIN202 đúng. Nếu chỉ công nhận vào tổng tín chỉ tự chọn, nó chưa chắc thỏa điều kiện đích danh TIN202.

Nếu một kết quả ngoài trường ánh xạ tới nhiều yêu cầu, phải xem quyết định cho phép:

- Thỏa đồng thời nhiều yêu cầu; hay
- Chọn một trong các học phần tương đương.

Không tự nhân đôi tín chỉ khi cùng một nguồn kết quả được tham chiếu nhiều lần. Khi điều kiện còn yêu cầu điểm tối thiểu cụ thể, kết quả công nhận chỉ ghi “đạt” không tự sinh ra một điểm quy đổi.

## 7. Quy trình đánh giá và cách giải thích kết quả

### Bước 1: Xác định đúng chính sách

Tìm chương trình áp dụng cho người học và quy tắc có hiệu lực cho đợt đăng ký. Xử lý quyết định chuyển đổi hoặc ngoại lệ đã được duyệt. Ngoại lệ phải chỉ rõ điều kiện được miễn, phạm vi và thời hạn; không biến một lần miễn cá nhân thành sửa quy tắc toàn khóa.

### Bước 2: Chốt bằng chứng tại thời điểm đánh giá

Lấy kết quả chính thức còn hiệu lực và quyết định công nhận. Không suy “đạt” từ điểm thi nháp, từ việc có tên trong lớp hoặc từ việc đã nộp đơn phúc khảo.

Phân biệt hai tình huống:

- Hồ sơ chính thức cho biết chưa có kết quả đạt: điều kiện “đạt” là **không thỏa** tại thời điểm này.
- Không truy cập được nguồn dữ liệu hoặc có hai bản chính thức mâu thuẫn chưa xử lý: **chưa thể xác minh**.

Chưa có điểm được công bố không phải là lý do tự coi như đạt. Lỗi đồng bộ cũng không phải bằng chứng người học trượt.

### Bước 3: Đánh giá từng nút của cây

Có thể dùng ba kết quả nghiệp vụ:

- **THỎA:** đã có đủ bằng chứng.
- **KHÔNG THỎA:** có đủ thông tin để biết yêu cầu chưa được đáp ứng.
- **CHƯA XÁC MINH:** thiếu hoặc mâu thuẫn dữ liệu có thẩm quyền, chưa thể kết luận.

Quy tắc kết hợp:

| Nút | THỎA khi | KHÔNG THỎA khi | CHƯA XÁC MINH khi |
|---|---|---|---|
| ALL | Mọi phần tử con đều thỏa | Có ít nhất một phần tử con không thỏa | Không có phần tử không thỏa nhưng còn phần tử chưa xác minh |
| ANY | Có ít nhất một phần tử con thỏa | Mọi phần tử con đều không thỏa | Chưa có phần tử thỏa và còn phần tử chưa xác minh |

Một nhánh OR đã thỏa không phải chờ nhánh khác có đủ dữ liệu. Ví dụ TIN201 và TIN202 đều đạt thì thiếu dữ liệu THK201 không ngăn kết luận tiên quyết TIN310 thỏa.

### Bước 4: Kiểm tra gói đồng đăng ký và điều kiện lớp

Sau tiên quyết, kiểm tra lớp TIN310, lớp TIN311 cần ghép và các lớp đã xác nhận của người học:

- Có thuộc kỳ và đợt được phép không?
- Gói có đúng cặp lớp lý thuyết/thực hành được phép không?
- Có trùng giờ, vượt giới hạn tín chỉ hoặc gặp khóa đăng ký theo chính sách không?
- Mỗi lớp còn chỗ hoặc có cơ chế chờ hợp lệ không?

Tách lý do học thuật và lý do vận hành. “Bạn đã đủ tiên quyết nhưng lớp thực hành đã hết chỗ” khác hoàn toàn “Bạn chưa đạt THK201”.

### Bước 5: Lưu dấu quyết định, trả lời có thể hành động

Ví dụ thông báo khi chưa thỏa:

> Theo CNTT-K2027-v1 và HV-2027.1, bạn đã đạt TIN201 và TOA201. Để thỏa tiên quyết TIN310, bạn cần thêm TIN202 hoặc THK201. THK201 hiện đang học nên chưa được tính là đạt. Quyết định này chưa bao gồm kiểm tra chỗ và lịch của lớp cụ thể.

Ví dụ khi chưa thể xác minh:

> Chưa xác minh được điều kiện TIN310 vì quyết định công nhận TIN202 chưa có trạng thái hiệu lực thống nhất. Yêu cầu chưa được xác nhận; cần kiểm tra hồ sơ công nhận tại bộ phận học vụ.

Thông báo chỉ nên hiển thị hồ sơ người học được phép xem. Nhật ký nội bộ có thể giữ mã bằng chứng để tra soát, nhưng không đưa dữ liệu học tập của người khác vào thông báo lỗi.

## 8. Những biến động thường làm chuỗi điều kiện sai

### 8.1. Học lại và nhiều lần thi

Ví dụ một người học có:

- Lần đăng ký TIN201 đầu: kết quả học phần không đạt.
- Lần đăng ký học lại: kết quả chính thức đạt.
- Một dòng điểm của lần thi cũ vẫn còn trong lịch sử.

Nếu lấy dòng đầu tiên hoặc điểm thấp nhất một cách tùy tiện, hệ thống sẽ chặn sai. Nếu lấy điểm thi cao nhất bất kể hiệu lực, hệ thống có thể chấp nhận một điểm đã bị hủy.

Cần một cách xác định **kết quả học phần được phép sử dụng** theo HV-2027.1. Các lần thi là bằng chứng đầu vào của kết quả đó, không phải mỗi lần thi tạo thêm một học phần hoàn thành.

### 8.2. Phúc khảo

Nếu TIN202 đang không đạt và người học đã nộp phúc khảo:

- Trước quyết định chính thức: chưa có thêm bằng chứng đạt.
- Sau quyết định sửa kết quả thành đạt: đánh giá lại yêu cầu dựa trên kết quả mới có hiệu lực.
- Nếu kết quả thay đổi sau hạn đăng ký: có được đăng ký bổ sung hay không là quy tắc khác, phải có thẩm quyền và thời hạn rõ ràng.

Không tự giữ chỗ vô thời hạn vì có đơn phúc khảo. Nếu trường cho giữ chỗ có điều kiện thì đó phải là trạng thái riêng có hạn xử lý, không báo là đã đăng ký chính thức.

### 8.3. Hủy hoặc rút học phần đồng đăng ký

Nếu TIN310 và TIN311 đã được xác nhận cùng gói, sau đó người học xin rút TIN311, phải kiểm tra lại ràng buộc gói.

Đối với tình huống này, giả sử HV-2027.1 quy định: người chưa đạt TIN311 không được giữ riêng TIN310; phải rút cả gói hoặc có quyết định ngoại lệ. Hệ thống không được rút TIN311 thành công rồi để TIN310 vi phạm mà không thông báo.

Quy tắc khi trường chủ động hủy lớp, khi người học rút và khi điểm cũ bị hủy có thể khác nhau. Không dùng một xử lý chung cho mọi nguyên nhân.

### 8.4. Thay đổi chương trình trong lúc đang đăng ký

Nếu bản quy tắc thay đổi giữa lúc kiểm tra và lúc xác nhận, cần cơ chế xác định bản áp dụng cho yêu cầu. Đợt đăng ký có thể đóng băng bản quy tắc hoặc yêu cầu đánh giá lại khi thay đổi có hiệu lực, tùy chính sách.

Điều không chấp nhận được là dùng bản cũ để báo đủ điều kiện, bản mới để giữ chỗ, rồi lưu kết quả không biết dựa vào bản nào.

## 9. Tranh suất cuối, danh sách chờ và tính nhất quán của gói

Giả sử TIN310-N01 và TIN311-T01 đều chỉ còn một chỗ. Hai người học cùng thỏa tiên quyết và cùng gửi gói đăng ký.

Kết quả đúng không phải là cả hai đều được xác nhận vì hai lượt kiểm tra đều từng nhìn thấy “còn 1”. Việc đánh giá trạng thái cuối và cấp chỗ phải được xử lý nhất quán:

1. Kiểm tra lại bằng chứng/quy tắc quan trọng khi xác nhận nếu chúng đã thay đổi.
2. Cấp đủ chỗ cho cả gói và xác nhận các lần đăng ký cùng nhau.
3. Nếu không cấp đủ gói, không để một nửa gói được xác nhận.
4. Trả kết quả hết chỗ hoặc đưa vào danh sách chờ theo chính sách đã công bố.

Nếu trường có mô hình giữ chỗ tạm, phải chỉ rõ thời hạn và cách trả chỗ. Giữ chỗ tạm không tự đồng nghĩa với lần đăng ký đã xác nhận.

### Danh sách chờ không hoàn thành điều kiện đồng đăng ký

Người đã có mặt trong danh sách chờ TIN311 chưa đáp ứng “đồng đăng ký được xác nhận”. Nếu gói yêu cầu TIN310 và TIN311, một lựa chọn phù hợp là chờ theo gói và chỉ chuyển cả gói sang xác nhận khi đủ điều kiện.

Khi đến lượt được mời hoặc được chuyển tự động:

- Xét lại chương trình/chính sách áp dụng.
- Xét kết quả học tập hoặc công nhận mới, kể cả kết quả bị hủy.
- Xét lịch hiện tại vì người học có thể đã đăng ký lớp khác trong thời gian chờ.
- Kiểm tra chỗ cho cả gói.
- Áp dụng đúng thời hạn phản hồi và thứ tự ưu tiên đã được cơ sở đào tạo quy định.

Hết chỗ là vấn đề cấp chỗ, không phải bằng chứng người học chưa đạt tiên quyết. Tách hai kết quả giúp giữ danh sách chờ đúng người, đúng lý do.

## 10. Đặc tả nghiệp vụ gọn nhưng không mất ngữ nghĩa

Một dạng biểu diễn minh họa cho quy tắc tiên quyết:

```yaml
institution: MINH_HOA
programVersion: CNTT-K2027-v1
policyVersion: HV-2027.1
ruleId: TIN310-PREREQ-01
targetCourse: TIN310
relation: COMPLETED_BEFORE
expression:
  all:
    - passed: TIN201
    - any:
        - passed: TIN202
        - all:
            - passed: TOA201
            - passed: THK201
```

Đây là ví dụ cấu trúc nghiệp vụ, không phải yêu cầu chọn một công nghệ hay định dạng lưu trữ cụ thể. Quy tắc đồng đăng ký TIN311 nên có định danh và loại quan hệ riêng. Mã phiên bản ở trên cũng chưa thay được thông tin đầy đủ về ngày hiệu lực, phạm vi và quyết định phê duyệt.

Các bất biến cần bảo vệ:

- Cây điều kiện không có nhóm rỗng hoặc học phần không xác định.
- Mã học phần được tham chiếu đúng danh mục/phiên bản và có đường ánh xạ hợp lệ nếu đã thay thế.
- Không dùng một lần đăng ký đang chờ thay cho kết quả đạt.
- Không cộng tín chỉ từ các lần học lại của cùng học phần như các học phần độc lập.
- Không xác nhận nửa gói bắt buộc đồng đăng ký.
- Mỗi quyết định lưu được quy tắc và bằng chứng tại thời điểm xử lý.
- Ngoại lệ có phạm vi và căn cứ, không sửa ngầm dữ liệu gốc để ép điều kiện thành đúng.

Với cây trên, hệ thống nên lưu được “thỏa qua nhánh 2 nhờ TIN201, TOA201, THK201”, không chỉ một cờ “true”. Khi có khiếu nại, có thể giải thích mà không phải tái tạo hồ sơ quá khứ từ dữ liệu hiện tại.

## Sản phẩm mẫu: quyết định cho một gói đăng ký

### Bối cảnh và đầu vào đã chốt

Tiếp tục dùng **Trường Minh Hòa, CNTT-K2027-v1, HV-2027.1, HK1 năm học 2028–2029**. Đây là ca minh họa độc lập với các bài thực hành bên dưới. Với ca này, quyết định minh họa QD-DK-2829-01 được duyệt ngày 01/08/2028, áp dụng cho K2027 trong đợt DK-HK1-2829 từ 08:00 ngày 15/08/2028 đến 17:00 ngày 20/08/2028, giờ Việt Nam. Quyết định đóng băng hai quy tắc TIN310-PREREQ-01 và TIN310-COREQ-01; danh sách chờ theo cả gói chỉ được tạo khi người học chọn tham gia. Chính sách ca này không cho phép trùng lịch và giới hạn 18 tín chỉ đang đăng ký trong kỳ, không cộng lại tín chỉ lịch sử vào tải đăng ký hiện tại.

| Dữ kiện | Giá trị đầu vào |
|---|---|
| Người học | MH-027, khóa K2027, chương trình áp dụng CNTT-K2027-v1 |
| TIN201 | Lần đăng ký DK201-01 không đạt; lần học lại DK201-02 có kết quả học phần KQ201-02 chính thức, còn hiệu lực và đạt; không lấy riêng một điểm thi làm kết luận |
| TIN202 | Quyết định QD-CN-18 đã hiệu lực, công nhận kết quả ngoài trường tương đương đích danh TIN202 của CNTT-K2027-v1 |
| TIN311 | Chưa có kết quả đạt; do đó cần xác nhận cùng gói với TIN310 |
| Yêu cầu | REQ-027 chọn gói GP-027 gồm TIN310-N01 (3 tín chỉ) và TIN311-T01 (1 tín chỉ), đúng cặp lớp được phép của đợt |
| Lịch | TIN310-N01 thứ Hai 08:00–10:00, TIN311-T01 thứ Ba 13:00–15:00; đều trong cùng khung tuần của kỳ, không trùng các lớp hiện có |
| Tải hiện tại | 10 tín chỉ đã xác nhận ở các lớp khác trong kỳ; thêm gói thành 14 tín chỉ, không vượt 18 |
| Chỗ và quyền đăng ký | Mỗi lớp còn 1 chỗ khi tiếp nhận; người học không bị khóa đăng ký, yêu cầu được xử lý lúc 09:00 ngày 15/08/2028, giờ Việt Nam, trong thời hạn hợp lệ |

### Luồng đầu-cuối và đầu ra hoàn chỉnh

1. Chốt hồ sơ MH-027 và đúng hai quy tắc đã đóng băng của đợt, không dùng bản đang biên soạn cho khóa mới.
2. Đánh giá cây tiên quyết: TIN201 THỎA nhờ KQ201-02; nhánh TIN202 THỎA nhờ QD-CN-18. Do đó ANY và ALL gốc đều THỎA, không cần kết quả TOA201/THK201 để chứng minh nhánh còn lại.
3. Vì TIN311 chưa đạt, kiểm tra gói GP-027 gồm đúng hai lớp; xác minh lịch, tải 14/18 tín chỉ, quyền và thời hạn đăng ký.
4. Khi xác nhận, kiểm tra dữ liệu quyết định còn hiệu lực và cấp được **cả hai** chỗ. Trong nhánh thành công này, không có yêu cầu khác lấy chỗ trước, nên tạo hai lần đăng ký đã xác nhận trong một kết quả nhất quán.
5. Lưu dấu quyết định; trả cho MH-027 kết quả của chính hồ sơ đó. Bảng dưới đây là sản phẩm nghiệp vụ của nhánh thành công, không phải một cờ đúng/sai thiếu ngữ cảnh.

| Trường của quyết định DEC-027 | Kết quả đã lưu |
|---|---|
| Yêu cầu/gói/người học | REQ-027 / GP-027 / MH-027 |
| Phạm vi | MINH_HOA / CNTT-K2027-v1 / HV-2027.1 / DK-HK1-2829 |
| Quy tắc đã dùng | TIN310-PREREQ-01 và TIN310-COREQ-01, bản đóng băng theo QD-DK-2829-01 cho đợt |
| Kết quả học thuật | THỎA; đường chứng minh: TIN201 + TIN202; bằng chứng KQ201-02 và QD-CN-18 |
| Kết quả gói | Đáp ứng đồng đăng ký bằng hai lần đăng ký được xác nhận cùng GP-027, không bằng trạng thái chờ |
| Kiểm tra vận hành | Lịch không trùng; tải sau đăng ký 14/18 tín chỉ; đúng thời hạn và không bị khóa; cấp đủ hai chỗ |
| Lần đăng ký tạo ra | DK310-027 → TIN310-N01: ĐÃ XÁC NHẬN; DK311-027 → TIN311-T01: ĐÃ XÁC NHẬN |
| Chỗ còn lại sau xác nhận | TIN310-N01 còn 0 chỗ, TIN311-T01 còn 0 chỗ; sức chứa thiết kế của lớp không bị thay đổi |
| Dấu vết thời điểm | 09:00 ngày 15/08/2028, giờ Việt Nam; lưu bản KQ201-02 và QD-CN-18 đang hiệu lực lúc này cùng DEC-027, không tái dựng từ hồ sơ hiện tại |
| Thông báo | “Đã xác nhận gói TIN310-N01 và TIN311-T01. Bạn thỏa tiên quyết TIN310 qua TIN201 và TIN202 theo CNTT-K2027-v1, HV-2027.1.” |

Các mã trên là định danh minh họa. Dữ liệu lưu trữ thực tế phải có thời điểm xử lý cụ thể, liên kết tới bản chính sách đã duyệt và bằng chứng còn truy xuất được; tên phiên bản tự nó chưa chứng minh phạm vi hiệu lực.

### Điểm phân tích thiết kế và nhánh ngoại lệ

- **Giữ đúng nguồn của kết quả đạt:** KQ201-02 thuộc lần học lại và QD-CN-18 là quyết định công nhận có đích rõ ràng. Không bỏ qua học lại, không tự đổi một điểm thi hoặc tên môn ngoài trường thành kết quả đạt.
- **Lưu đường chứng minh:** TIN201 + TIN202 đủ cho biểu thức đang xét. Thiếu dữ liệu nhánh TOA201/THK201 không chặn nhánh đã được chứng minh, nhưng vẫn không được bỏ TIN201 bắt buộc.
- **Tách tiên quyết khỏi cấp chỗ:** thông báo đủ điều kiện chỉ là kết quả học thuật; hai lần đăng ký chỉ trở thành ĐÃ XÁC NHẬN khi cấp đủ gói. Tải 14 tín chỉ được tính từ lớp đang đăng ký, không từ tổng tín chỉ tích lũy.
- **Gắn quyết định với bản áp dụng:** phạm vi cơ sở, khóa, đợt và bằng chứng giúp giải thích DEC-027 kể cả khi chương trình hoặc kết quả học tập sau này thay đổi.

**Ngoại lệ tranh suất cuối:** nếu một gói khác hợp lệ đã chiếm chỗ TIN311-T01 trước bước 4, MH-027 vẫn THỎA tiên quyết nhưng **không có DK310-027 hoặc DK311-027 được xác nhận**; không giữ riêng chỗ TIN310-N01. Đầu ra thay bằng kết quả GP-027: CHƯA XÁC NHẬN, lý do KHÔNG ĐỦ CHỖ TOÀN GÓI. Nếu MH-027 đã chọn tham gia chờ, tạo mục chờ WL-027 cho cả gói theo thứ tự của đợt, không coi đó là hai lần đăng ký thành công. Khi được xét chuyển từ chờ, phải kiểm tra lại kết quả/công nhận, lịch, tải, thời hạn và hai chỗ. Nếu QD-CN-18 đã bị thu hồi mà không có nhánh thay thế đủ bằng chứng, không tự động xác nhận chỉ vì đã tới lượt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết “TIN201, TIN202 hoặc TOA201, THK201” rồi để người triển khai đoán | Mất nhóm AND/OR, có thể cho người thiếu TIN201 đăng ký | Sai: bất kỳ hai học phần → Đúng: ALL(TIN201, ANY(TIN202, ALL(TOA201, THK201))); kiểm chứng từng nhánh bằng bảng chân trị |
| Dùng mã TIN310-N01 làm đích điều kiện tiên quyết | Trộn danh mục với tổ chức lớp; đổi lớp có thể làm mất quy tắc | Đặt quy tắc cho TIN310 trong chương trình áp dụng; mã N01 chỉ dùng khi xét lịch, sức chứa và tạo lần đăng ký |
| Lấy điểm thi cao nhất trong lịch sử hoặc thấy “đang phúc khảo” thì đánh dấu đạt | Điểm có thể chưa công bố hoặc đã hủy; phúc khảo chưa tạo kết quả mới | Xác định kết quả học phần chính thức có hiệu lực theo HV-2027.1, giữ liên kết lần đăng ký/lần thi; chỉ đánh giá lại khi quyết định sửa kết quả có hiệu lực |
| Cho học phần “Database” ở trường cũ tự thỏa TIN202 | Cùng tên chưa chứng minh tương đương hay phạm vi công nhận | Yêu cầu quyết định công nhận có đích TIN202 của CNTT-K2027-v1; công nhận vào nhóm tự chọn không tự thỏa đích danh học phần |
| Áp bản chương trình mới nhất cho mọi khóa | Cùng một hồ sơ có thể bị chặn trái điều khoản chuyển tiếp | Tra chương trình của người học, chính sách/đợt và quyết định chuyển đổi; chưa xác định được bản áp dụng thì trả CHƯA XÁC MINH |
| ANY có nhánh đạt nhưng vẫn chặn do nhánh khác lỗi đồng bộ | Đánh đồng thiếu dữ liệu với không đạt, bỏ sai quy tắc ba kết quả | ANY có một nhánh THỎA thì THỎA; ALL có một nhánh KHÔNG THỎA thì KHÔNG THỎA; chỉ để CHƯA XÁC MINH khi chưa đủ căn cứ kết luận |
| Xác nhận TIN310 trước, để TIN311 chờ hoặc cho hai người cùng lấy suất cuối | Kiểm tra chỗ tách rời xác nhận gói làm sai đồng đăng ký và vượt sức chứa | Cấp và xác nhận đủ cả gói nhất quán; không đủ thì không tạo nửa gói, chờ theo chính sách, kiểm tra lại khi chuyển từ chờ |

## Bài thực hành

### Đề bài

Tiếp tục dùng CNTT-K2027-v1, HV-2027.1 và quy tắc TIN310 đã nêu. Các kết quả “đạt” dưới đây đều chính thức và còn hiệu lực, trừ khi nói khác. Mỗi trường hợp độc lập; không cộng hồ sơ giữa các người học.

| Người học | Dữ kiện |
|---|---|
| An | Đạt TIN201 và TIN202; chưa đạt TIN311; yêu cầu gói TIN310-N01 + TIN311-T01, cả hai còn chỗ và không trùng lịch |
| Bình | Đạt TIN201 và TOA201; đang học THK201, chưa có kết quả; chưa đạt TIN202 |
| Chi | Đạt TIN201; có quyết định công nhận chính thức tương đương TIN202 trong CNTT-K2027-v1; chưa đạt TIN311 |
| Dũng | Đạt TIN202, TOA201 và THK201; TIN201 không đạt, đang chờ phúc khảo |
| Hà | Đạt TIN201, TOA201 và THK201; TIN311 chỉ nằm trong danh sách chờ, không có chỗ để xác nhận gói |
| Lan | Đạt TIN201 và TIN202; đã đạt TIN311; lớp TIN310 muốn chọn trùng lịch với một lớp đã xác nhận; chính sách không cho phép trùng lịch này |

Mỗi bài dưới đây độc lập, chỉ dùng người học được chỉ định và dữ kiện bổ sung trong bài đó.

### Bài 1 — Đánh giá hai nhánh điều kiện

Dùng hồ sơ **An và Bình** ở bảng trên. Các kiểm tra thời hạn, tải và quyền đăng ký của An đều đạt, dữ liệu không đổi khi cấp chỗ. Lập bảng cho mỗi người gồm kết quả P(TIN310), đường chứng minh hoặc phần còn thiếu, và khả năng xác nhận đăng ký theo dữ kiện đã có. Viết một thông báo hành động được cho Bình, không nhầm “đang học THK201” với “đã đạt”.

### Bài 2 — Công nhận tín chỉ và phúc khảo

Dùng hồ sơ **Chi và Dũng** ở bảng trên. Sau lần kiểm tra ban đầu, Dũng có quyết định phúc khảo chính thức còn hiệu lực sửa kết quả TIN201 thành đạt, nhưng thời điểm đó đã qua hạn đăng ký thông thường; chưa cung cấp quyết định cho đăng ký bổ sung. Lập bảng ba dòng: Chi ban đầu, Dũng trước quyết định, Dũng sau quyết định. Với mỗi dòng, ghi kết quả tiên quyết, bằng chứng được dùng và các điều kiện còn phải xác minh trước khi xác nhận lớp; chỉ rõ việc gì không được tự suy đoán.

### Bài 3 — Từ danh sách chờ đến cấp gói

Dùng hồ sơ **Hà** ở bảng trên; Hà chưa đạt TIN311, đang chờ gói TIN310-N01 + TIN311-T01 theo chính sách chờ gói của đợt. Ban đầu TIN311-T01 không còn chỗ. Sau đó Hà tới lượt, mỗi lớp có 1 chỗ nhưng một lớp khác Hà vừa đăng ký đã tạo trùng lịch với TIN311-T01; HV-2027.1 không cho phép trùng lịch này. Viết hai kết quả ở hai thời điểm, nêu có lần đăng ký nào được xác nhận không và lập danh sách dữ liệu cần kiểm tra lại. Không tự đặt quy tắc xóa Hà khỏi danh sách chờ nếu đề chưa cung cấp quy tắc đó.

### Bài 4 — Thiết kế nghiệm thu quyết định cuối

Dùng hồ sơ **Lan** ở bảng trên. Lan có thể đổi sang TIN310-N02 không trùng lịch, đúng kỳ/đợt, còn 1 chỗ; mọi kiểm tra tải, thời hạn và quyền đăng ký đều đạt. Lan đã đạt TIN311 nên không phải chọn thêm lớp thực hành. Có một người khác cũng đủ điều kiện đồng thời xin suất cuối của N02; không có chỗ tạm và không bật chờ. Viết ít nhất bốn tiêu chí Given–When–Then bao phủ từ chối N01, xét N02, tranh suất cuối và dấu vết quyết định; phân biệt “đủ điều kiện” với “đã xác nhận”.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** An THỎA qua TIN201 + TIN202 và có thể xác nhận cả gói vì dữ kiện cho biết cả kiểm tra học vụ và cấp chỗ đều đạt. Bình KHÔNG THỎA: đã đạt TIN201, TOA201 nhưng cần đạt TIN202 hoặc có thêm kết quả đạt THK201. Không kết luận về lớp của Bình khi còn thiếu tiên quyết và chưa có dữ kiện lớp. Thông báo: “Bạn cần kết quả đạt chính thức TIN202 hoặc THK201 theo CNTT-K2027-v1, HV-2027.1; THK201 đang học chưa được tính đạt.”
2. **Bài 2:** Chi THỎA qua TIN201 + TIN202 được công nhận chính thức, nhưng còn thiếu lớp được chọn, lịch, tải/quyền/thời hạn đăng ký, sức chứa và cách đáp ứng TIN311. Dũng trước quyết định KHÔNG THỎA vì TIN201 bắt buộc chưa đạt; có đơn phúc khảo không thay thế kết quả. Sau quyết định, Dũng THỎA qua TIN201 + TIN202 khi kết quả mới đã hiệu lực; việc cả TOA201 và THK201 cũng đạt không làm mất yêu cầu TIN201 trước đó. Chưa được xác nhận lớp vì phải có căn cứ cho đăng ký bổ sung sau hạn, cùng kiểm tra TIN311, lịch, tải, quyền và chỗ; không tự coi quyết định sửa điểm là quyết định mở lại đợt.
3. **Bài 3:** Ban đầu Hà THỎA tiên quyết qua TIN201 + TOA201 + THK201, nhưng gói CHƯA XÁC NHẬN vì thiếu chỗ thực hành; danh sách chờ không thỏa đồng đăng ký. Khi tới lượt, tiên quyết vẫn THỎA nếu bằng chứng không đổi, song gói chưa thể xác nhận do trùng lịch; không xác nhận riêng TIN310-N01. Cần xét lại chương trình/chính sách và chuyển tiếp, hiệu lực kết quả/công nhận, cặp lớp/kỳ, lịch hiện tại, tải/quyền/thời hạn đăng ký, đủ chỗ cả gói và thứ tự/thời hạn xử lý chờ. Việc tiếp tục chờ, bỏ qua lượt hay yêu cầu đổi lớp phải theo chính sách của đợt, chưa đủ dữ kiện để tự xóa mục chờ.
4. **Bài 4:** Một bộ tiêu chí phù hợp gồm: (a) Given Lan thỏa tiên quyết nhưng N01 trùng lịch bị cấm, When xin N01, Then không tạo lần đăng ký, báo TRÙNG LỊCH thay vì THIẾU TIÊN QUYẾT. (b) Given N02 không trùng và các kiểm tra khác đạt, When đánh giá Lan, Then ghi đủ điều kiện chọn N02 và miễn nhu cầu ghép lớp TIN311 nhờ kết quả đạt trước, chưa hứa đã cấp chỗ. (c) Given N02 còn 1 chỗ và hai yêu cầu hợp lệ cùng tranh, When xác nhận, Then tối đa một lần đăng ký được xác nhận, số chỗ không âm; yêu cầu còn lại trả HẾT CHỖ, không tự thêm vào chờ. (d) Given quyết định thành công hoặc từ chối, When lưu kết quả, Then ghi người học, lớp/kỳ/đợt, thời điểm, CNTT-K2027-v1, HV-2027.1, mã quy tắc, bằng chứng và lý do. Cách tách này ngăn thông báo sai nguyên nhân và cho phép tra soát kết quả tranh chỗ.

</details>

### Ca biên bổ sung

- TIN201 và TIN202 đã đạt nhưng dữ liệu THK201 đang lỗi đồng bộ: nhánh 1 đủ bằng chứng nên tiên quyết vẫn thỏa.
- TIN201 đã đạt; TIN202 chưa đạt; TOA201 đã đạt; nguồn kết quả THK201 không truy cập được: chưa thể xác minh toàn bộ biểu thức.
- TIN201 không đạt; dữ liệu THK201 đang thiếu: biểu thức ALL vẫn không thỏa do thiếu TIN201. Không cần chờ THK201 để biết người học chưa đủ điều kiện tại thời điểm đó.
- TIN201 có kết quả đạt còn hiệu lực từ lần học trước, lần học lại mới đang diễn ra: theo giả định HV-2027.1, lần đang học không tự xóa kết quả đạt cũ.
- Hai yêu cầu tranh một gói chỗ cuối: tối đa một gói được xác nhận; yêu cầu còn lại nhận trạng thái hết chỗ/chờ theo chính sách, không được tạo nửa gói.

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng các mũi tên tiên quyết trên đồ thị phẳng để suy ra đầy đủ một biểu thức có AND/OR lồng nhau?
2. “Đạt ít nhất hai học phần” có luôn tương đương “đạt ít nhất sáu tín chỉ” không? Cần chốt thêm quy tắc đếm nào?
3. Người đã có kết quả TIN201 hợp lệ có bị loại kết quả chỉ vì thiếu dữ liệu lịch sử TIN101 không? Vì sao?
4. ALL có một nhánh KHÔNG THỎA và một nhánh CHƯA XÁC MINH thì kết luận gì? ANY có một nhánh THỎA và một nhánh CHƯA XÁC MINH thì sao?
5. Vì sao chu trình “A cần đạt B trước, B cần đạt A trước” khác gói đồng đăng ký A–B và khác chuỗi có nhánh OR thoát vòng?
6. Nếu một kết quả công nhận được tham chiếu tới hai yêu cầu, có được tự cộng đôi tín chỉ không? Dữ kiện nào quyết định cách sử dụng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đồ thị phẳng chỉ cho biết các học phần có liên hệ, không cho biết cần tất cả hay chỉ một nhánh, cũng không giữ dấu ngoặc. Cần cây ALL/ANY hoặc biểu thức nhóm để quyết định đúng.
2. Không. Hai học phần 2 + 3 tín chỉ đạt ngưỡng số học phần nhưng mới có 5 tín chỉ. Phải chốt thành viên nhóm, phiên bản số tín chỉ, cách xử lý tương đương và phân bổ một nguồn tín chỉ vào các nhóm.
3. Không tự loại. Kết quả đã được xác nhận là bằng chứng có hiệu lực; việc dò chuỗi lịch sử không tự tạo thẩm quyền thu hồi. Chỉ kiểm tra bổ sung hoặc thay đổi hiệu lực khi có căn cứ chính sách/quyết định đúng phạm vi.
4. ALL là KHÔNG THỎA vì một yêu cầu bắt buộc đã sai, dù nhánh kia chưa xác minh. ANY là THỎA vì đã có một nhánh đủ bằng chứng; không bắt người học chờ một nhánh không cần dùng.
5. Vòng “đạt trước” bắt buộc có thể khiến người mới không có điểm bắt đầu. Gói đồng đăng ký được phép hoàn thành cùng lúc; với OR có nhánh thoát vòng, vẫn có đường hoàn thành. Phải giữ loại quan hệ và toán tử nhóm, không kết luận chỉ từ một cạnh quay lại.
6. Không tự cộng đôi. Cần quyết định công nhận và quy định phân bổ tín chỉ của chương trình để biết được thỏa đồng thời hay chỉ chọn một đích. Tham chiếu nhiều lần không tạo thêm tín chỉ mới.

</details>

## Các câu hỏi phải chốt với bộ phận học vụ

Khi phân tích chuỗi điều kiện thực tế, cần lấy câu trả lời cụ thể thay vì chỉ thu thập danh sách mã học phần:

1. Quy tắc này áp dụng cho cơ sở, chương trình, khóa và đợt nào? Ai có thẩm quyền phê duyệt phiên bản?
2. “A, B hoặc C” chính xác là A VÀ (B HOẶC C), hay (A VÀ B) HOẶC C?
3. “Đạt” được lấy từ kết quả học phần nào khi có học lại, nhiều lần thi hoặc quyết định hủy?
4. Đồng đăng ký nghĩa là cùng kỳ, cùng đợt hay phải xác nhận trong cùng một gói? Trường hợp đã đạt trước xử lý ra sao?
5. Điểm đang chờ công bố, phúc khảo và công nhận đang xử lý có trạng thái riêng gì? Có cơ chế giữ chỗ có điều kiện không?
6. Học phần thay thế hoặc tín chỉ ngoài trường thỏa đích danh điều kiện nào, có hạn chế số lần/nhóm được tính không?
7. Nhóm điều kiện đếm học phần hay tín chỉ, theo phiên bản tín chỉ nào?
8. Quy tắc thay đổi giữa đợt được đóng băng hay đánh giá lại? Điều khoản chuyển tiếp giải quyết trường hợp nào?
9. Khi một lớp trong gói hết chỗ, bị hủy hoặc bị rút, các lần đăng ký còn lại được xử lý thế nào?
10. Khi chuyển từ danh sách chờ sang xác nhận, phải kiểm tra lại những điều kiện nào và theo thứ tự ưu tiên nào?

## Checklist nghiệm thu

- [ ] Mỗi quy tắc ghi cơ sở đào tạo, chương trình/khóa, phiên bản chính sách, phạm vi đợt và căn cứ hiệu lực/chuyển tiếp có thể tra cứu.
- [ ] Mỗi cụm AND/OR có nhóm rõ ràng; bảng kiểm có ca thiếu học phần bắt buộc và ca đạt qua từng nhánh OR.
- [ ] Không có nhóm điều kiện rỗng hoặc mã không xác định; đã phân loại chu trình đạt trước, đồng đăng ký và nhánh OR thoát vòng.
- [ ] Điều kiện đạt trước dùng học phần/kết quả; lịch và sức chứa dùng đúng lớp học phần trong kỳ/đợt, không tráo mã đối tượng.
- [ ] Bằng chứng phân biệt lần đăng ký, lần thi, kết quả học phần chính thức và hiệu lực sau học lại/phúc khảo; không dùng điểm nháp để cho đạt.
- [ ] Quyết định công nhận ghi đích theo chương trình; thử ca chỉ công nhận tín chỉ tự chọn và ca không được tính trùng tín chỉ.
- [ ] Kết quả THỎA/KHÔNG THỎA/CHƯA XÁC MINH được kiểm chứng đúng ở cả ALL và ANY, không biến lỗi nguồn dữ liệu thành kết quả trượt.
- [ ] Có ca đủ tiên quyết nhưng trùng lịch; lý do trả về đúng nguyên nhân, không yêu cầu học lại nền tảng một cách sai lệch.
- [ ] Thử hai yêu cầu tranh suất cuối và thiếu chỗ một lớp trong gói; không vượt sức chứa, không xác nhận nửa gói.
- [ ] Trạng thái chờ không được tính là đồng đăng ký; có bước xét lại bằng chứng, lịch, tải, chỗ và quyền khi chuyển từ chờ.
- [ ] Kiểm tra khi rút/hủy một lớp của gói hoặc thay đổi bản áp dụng; không giữ trạng thái vi phạm nếu thiếu ngoại lệ hợp lệ.
- [ ] Nhật ký giữ thời điểm, quy tắc, đường chứng minh và bằng chứng của quyết định; thông báo chỉ lộ hồ sơ mà người học được phép xem.

## Tổng kết

Chuỗi điều kiện phải được mô tả thành các nhóm có ngữ nghĩa rõ, gắn với chương trình và chính sách cụ thể, rồi đánh giá bằng kết quả học tập có hiệu lực. Cây điều kiện trả lời “đủ nền tảng chưa”; kiểm tra lớp, lịch và chỗ trả lời “có thể ghi danh vào lớp này không”. Giữ hai lớp quyết định này tách biệt nhưng nhất quán là nền tảng để xử lý đúng học lại, phúc khảo, công nhận tín chỉ, đồng đăng ký và danh sách chờ.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung tổ chức đăng ký học tập, đánh giá kết quả và công nhận/chuyển đổi tín chỉ; đối chiếu văn bản áp dụng cùng quy chế cụ thể của cơ sở, không suy từ đó ra biểu thức TIN310 giả định. Tra cứu theo số hiệu tại [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/).
2. **European Commission — ECTS Users’ Guide 2015.** Tra phần mô tả chương trình/học phần, điều kiện đầu vào và công nhận tín chỉ để kiểm tra tính đầy đủ của danh mục và quyết định ánh xạ; đây không phải chính sách học vụ mặc định của trường tại Việt Nam. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **Massachusetts Institute of Technology — MIT Course Catalog, phần Subjects và giải thích Prerequisites/Corequisites.** Tra cách một cơ sở công bố các nhóm tiên quyết và học đồng thời để tham khảo cách diễn đạt có nhóm; không áp điều kiện hay thẩm quyền của MIT cho Trường Minh Hòa. Nguồn chính thức: [MIT Course Catalog](https://catalog.mit.edu/).

