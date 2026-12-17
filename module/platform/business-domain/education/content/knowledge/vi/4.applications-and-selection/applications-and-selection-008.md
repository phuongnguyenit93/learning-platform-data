# Hợp nhất kết quả từ nhiều phương thức xét tuyển

> **Trọng tâm bài học:** Hợp nhất kết quả tuyển sinh phải nối đúng định danh, điều kiện hợp lệ, quy đổi, nguyện vọng và chỉ tiêu để tạo một quyết định giải thích được. **Nguyên tắc cốt lõi:** Chỉ phân bổ trên ảnh chụp dữ liệu và chính sách đã chốt cho đúng cơ sở, khóa, đợt xét; một người có nhiều kết quả nguồn không tự được giữ nhiều chỗ trong cùng phạm vi loại trừ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kết quả của từng phương thức với quyết định tuyển chọn hợp nhất.
2. Xác định đơn vị hợp nhất và bộ chính sách áp dụng.
3. Đặc tả việc xử lý trùng thí sinh, nguyện vọng, chỉ tiêu và danh sách chờ.
4. Kiểm chứng một kết quả hợp nhất bằng số liệu, dấu vết quyết định và các bất biến nghiệp vụ.

## 1. Bài toán cần giải quyết

Một thí sinh có thể nộp kết quả thi, học bạ và hồ sơ theo một phương thức khác trong cùng đợt tuyển sinh. Mỗi phương thức có tiêu chí, điều kiện hợp lệ, thang điểm và thời điểm chốt riêng. Hợp nhất kết quả không phải là ghép các bảng Excel, lấy điểm cao nhất rồi gửi thông báo.

Đầu ra cần trả lời đồng thời:

- Đây có đúng là cùng một thí sinh hay không?
- Với từng nguyện vọng, thí sinh đủ điều kiện theo phương thức nào?
- Các kết quả đó được so sánh hoặc phân bổ chỉ tiêu theo quy tắc nào?
- Nếu đủ điều kiện ở nhiều ngành, thí sinh được giữ kết quả nào?
- Sau khi loại kết quả trùng, chỗ trống được chuyển cho ai?
- Kết quả đang là dự kiến, đã công bố, đã xác nhận hay đã nhập học?
- Có thể giải thích lại quyết định bằng đúng dữ liệu và chính sách đã dùng không?

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, bài này tập trung vào nghiệp vụ hợp nhất kết quả tuyển sinh. Không trình bày lại kỹ thuật BA cơ bản. Các tên cơ sở, mốc thời gian, bảng quy đổi và chỉ tiêu trong ví dụ đều là dữ liệu học tập giả định, không phải quy định tuyển sinh hiện hành của một trường.

## 2. Phân biệt đúng đối tượng trước khi hợp nhất

| Đối tượng | Ý nghĩa nghiệp vụ | Không được nhầm với |
|---|---|---|
| Thí sinh | Cá nhân tham gia tuyển sinh, có mã định danh đã đối chiếu | Một dòng hồ sơ hoặc một lượt nộp |
| Hồ sơ theo phương thức | Bộ minh chứng thí sinh dùng cho một phương thức, một đợt và phạm vi xét tuyển | Kết quả tuyển chọn cuối cùng |
| Kết quả xét theo phương thức | Kết quả đã tính và kiểm tra điều kiện theo chính sách của phương thức | Một chỗ đã được giữ cho thí sinh |
| Nguyện vọng | Lựa chọn ngành/chương trình/cơ sở/hình thức đào tạo cùng thứ tự ưu tiên của thí sinh | Thứ hạng của thí sinh trong danh sách ngành |
| Đơn vị xét tuyển | Đối tượng nhận chỉ tiêu, chẳng hạn một chương trình tại một cơ sở và hình thức đào tạo cụ thể | Tên ngành viết ngắn trên giao diện |
| Phương án hợp nhất | Bộ quy tắc kết hợp các kết quả, ưu tiên nguyện vọng và phân bổ chỗ | Một công thức quy đổi điểm đơn lẻ |
| Lần chạy hợp nhất | Một lần xử lý trên ảnh chụp dữ liệu và phiên bản chính sách xác định | Kết quả mới nhất không có lịch sử |
| Quyết định tuyển chọn | Kết luận có thẩm quyền đối với thí sinh và đơn vị xét tuyển | Trạng thái nhập học |
| Xác nhận nhập học | Hành động xác nhận theo quy trình của cơ sở và đợt tuyển sinh | Đạt điều kiện sơ bộ |
| Hồ sơ sinh viên | Hồ sơ được hình thành trong quy trình nhập học | Mọi hồ sơ dự tuyển có điểm đạt |

Một người nộp hai phương thức phải có hai kết quả có nguồn gốc riêng, nhưng không vì vậy được tính thành hai người khi phân bổ cùng một loại chỉ tiêu.

Ngược lại, hai chương trình có tên giống nhau tại hai cơ sở có thể là hai đơn vị xét tuyển độc lập. Không gom chúng chỉ bằng tên ngành. Khóa của đơn vị xét tuyển phải đủ để xác định nơi đào tạo, bậc học, chương trình, hình thức và đợt nhận người học theo cấu hình của cơ sở.

### Ranh giới với học vụ sau tuyển sinh

Kết quả tuyển sinh nên chỉ rõ khóa dự kiến và chương trình được tiếp nhận. Khi nhập học, hồ sơ phải liên kết tới **chương trình áp dụng cho khóa** theo quyết định của cơ sở, không tự động dùng bản chương trình mới nhất.

Cần giữ riêng:

- **Học phần:** thành phần kiến thức trong chương trình.
- **Lớp học phần:** một lần tổ chức giảng dạy học phần.
- **Kỳ học:** khoảng thời gian tổ chức học tập.
- **Lần đăng ký:** một lần sinh viên đăng ký học phần/lớp học phần.
- **Lần thi:** một lần đánh giá, có thể có kết quả và quy trình phúc khảo riêng.

Được tuyển vào chương trình không đồng nghĩa đã đăng ký học phần, được bỏ điều kiện tiên quyết hay đã được công nhận tín chỉ. Với hồ sơ chuyển trường hoặc liên thông, quyết định công nhận tín chỉ phải theo chương trình áp dụng cho khóa và phiên bản chính sách tương ứng. Không biến điểm tuyển sinh thành điểm học phần hoặc tự ghi một lần thi đạt.

## 3. Đóng khung chính sách trước khi tính kết quả

Không có một cách hợp nhất đúng cho mọi cơ sở đào tạo. BA phải xác định rõ trường đang dùng mô hình nào và ai có quyền phê duyệt.

Một bộ chính sách hợp nhất tối thiểu cần chứa:

| Nhóm | Nội dung phải chốt |
|---|---|
| Phạm vi | Cơ sở đào tạo, bậc học, khóa tuyển, đợt xét, đơn vị xét tuyển |
| Phiên bản | Mã chính sách, phiên bản, thời gian hiệu lực, quyết định phê duyệt |
| Đầu vào | Phương thức được tham gia; nguồn điểm; điều kiện minh chứng và hạn chốt |
| Điều kiện | Ngưỡng từng phương thức, tiêu chí bắt buộc, cách xử lý hồ sơ thiếu |
| Khả năng so sánh | Bảng quy đổi hoặc nguyên tắc giữ các danh sách độc lập |
| Chỉ tiêu | Tổng chỉ tiêu, chỉ tiêu từng nhóm nếu có, phần dành riêng và cơ chế chuyển |
| Nguyện vọng | Thứ tự ưu tiên, phạm vi áp dụng, thời điểm khóa và quyền sửa |
| Nhiều kết quả | Chọn kết quả đại diện như thế nào; tiêu chí phụ khi cùng mức |
| Đồng hạng | Tiêu chí phụ theo thứ tự; cơ chế xử lý khi vẫn bằng nhau |
| Chốt kết quả | Người phê duyệt, trạng thái được công bố, quy tắc xác nhận và hết hạn |
| Thay đổi | Rút hồ sơ, phúc tra dữ liệu, điều chỉnh điểm, xét bổ sung, tái hợp nhất |
| Phối hợp ngoài hệ thống | Cần đối soát với nguồn nào, khi nào kết quả mới được coi là hoàn tất |

**Hiệu lực theo thời gian không thay thế phạm vi áp dụng.** Chính sách đang có hiệu lực hôm nay chưa chắc được áp dụng cho đợt tuyển đã chốt trước đó. Nếu quyết định sửa đổi được phép áp dụng hồi tố, cần lưu căn cứ và phạm vi hồi tố, không suy ra từ ngày cập nhật tệp.

Ví dụ mã tham chiếu trong một lần chạy:

```text
coSoDaoTao          = CS_MINH_HOA
khoaTuyen           = K27
dotXet              = D1
chinhSachHopNhat     = HN-K27-D1/v1
boQuyTacPhuongThuc   = {M1/v2, M2/v1}
bangQuyDoi          = QD-K27/v1
anhChupHoSo         = HS-D1/S03
anhChupChiTieu       = CT-D1/S02
lanChay             = RUN-D1-003
```

Các mã trên là một bộ tham chiếu nhất quán. Không ghép điểm từ ảnh chụp cũ với nguyện vọng hoặc chỉ tiêu mới mà vẫn gọi đó là chạy lại cùng kết quả.

## 4. Những mô hình hợp nhất thường cần phân biệt

### 4.1. Chung danh sách cạnh tranh sau quy đổi

Các kết quả đủ điều kiện được đưa về một đại lượng có thể so sánh theo chính sách đã duyệt. Mỗi thí sinh có kết quả đại diện cho từng đơn vị xét tuyển, rồi tham gia một danh sách cạnh tranh chung.

Điểm cần làm rõ:

- Quy đổi phụ thuộc phương thức, chương trình, tổ hợp hay nhóm đối tượng nào?
- Điểm ưu tiên được xử lý ở bước nào?
- So sánh bằng giá trị chính xác hay giá trị đã làm tròn?
- Lấy kết quả đại diện theo mức quy đổi cao nhất, hay có thứ tự phương thức khác?
- Nếu cùng mức quy đổi, phương thức được ghi nhận trên quyết định được chọn thế nào?

**Cùng thang 30 không có nghĩa là cùng ý nghĩa.** Cũng không thể mặc định chia điểm cho điểm tối đa rồi coi các phần trăm là tương đương. BA phải lấy quy tắc được cơ sở phê duyệt, không tự thiết kế quy đổi để thuận tiện triển khai.

### 4.2. Các nhóm chỉ tiêu riêng theo phương thức

Đây là mô hình cần nhận diện khi phân tích một bối cảnh hoặc dữ liệu lịch sử có quy định cho phép; không phải khuyến nghị áp dụng cho mọi đợt tuyển hiện tại. Trước khi cấu hình, phải đối chiếu văn bản và chính sách đúng năm, phạm vi đào tạo; nếu chúng không cho phép chỉ tiêu riêng theo phương thức thì không được kích hoạt mô hình này.

Mỗi phương thức hoặc nhóm phương thức có số chỗ riêng. Các danh sách có thể dùng thang điểm riêng, không cần so điểm trực tiếp giữa các nhóm.

Nhưng vẫn phải hợp nhất để giải quyết một người xuất hiện ở nhiều danh sách:

- Thí sinh giữ chỗ ở nhóm nào?
- Kết quả bị loại do trùng giải phóng chỗ cho ai trong đúng nhóm?
- Có được chuyển chỗ chưa dùng từ nhóm này sang nhóm khác không?
- Nếu được chuyển, điều kiện, thời điểm và người phê duyệt là gì?
- Việc chuyển chỉ tiêu làm thay đổi danh sách chờ nào?

Ví dụ một chương trình có 3 chỗ, gồm 2 chỗ M1 và 1 chỗ M2. Hai danh sách đầu vào:

```text
M1: A, B, C
M2: A, D
```

Nếu A được giữ kết quả M1 theo chính sách, chỗ M2 của A phải được xét tiếp cho D. Chỉ xóa dòng A trùng ở M2 mà không xét bù làm thiếu một chỗ. Ngược lại, không được tự lấy C vào chỗ M2 nếu chưa có quy tắc chuyển chỉ tiêu.

Các con số ở ví dụ này là một ca độc lập, không cộng với ví dụ ở phần 7.

### 4.3. Mô hình kết hợp và nhóm ưu tiên riêng

Có thể có chỉ tiêu dành riêng, điều kiện tuyển thẳng, vòng sơ tuyển hoặc nhóm phương thức chỉ được hợp nhất ở một thời điểm nhất định.

Không coi mọi kết quả tuyển thẳng là một điểm số cực lớn. Cần biểu diễn đúng loại quyền lợi và nơi trừ chỉ tiêu theo chính sách của cơ sở. Một nhóm dành riêng có thể có cơ chế hoàn trả chỗ chưa dùng, nhưng việc hoàn trả không được tự suy ra.

Ba mô hình trên có thể xuất hiện trong cùng cơ sở, ở các chương trình hoặc đợt khác nhau. Cấu hình và dữ liệu kiểm thử phải tách rõ chúng.

## 5. Chuỗi xử lý và các điểm phải khóa

```mermaid
flowchart TD
    A["Chốt hồ sơ và nguyện vọng"] --> B["Đối chiếu định danh"]
    B --> C["Kiểm tra điều kiện từng phương thức"]
    C --> D["Chốt kết quả và nguồn minh chứng"]
    D --> E["Tạo ảnh chụp dữ liệu và chính sách"]
    E --> F["Hợp nhất và phân bổ dự kiến"]
    F --> G["Kiểm tra trùng người và chỉ tiêu"]
    G --> H["Phê duyệt kết quả"]
    H --> I["Công bố và nhận xác nhận"]
    I --> J["Đối soát, xử lý chỗ trống theo chính sách"]
```

### 5.1. Đối chiếu định danh

Khóa ghép là mã thí sinh nội bộ đã liên kết với nguồn định danh được xác minh. Không tự ghép theo họ tên hoặc số điện thoại.

Nếu phát hiện hai hồ sơ có dấu hiệu cùng người:

1. Gắn cờ cần đối chiếu.
2. Giữ cả nguồn hồ sơ và nguồn kết quả.
3. Người có thẩm quyền xác nhận liên kết hoặc tách biệt.
4. Chạy lại phần bị ảnh hưởng bằng dữ liệu đã chốt.

Không xóa một kết quả chỉ vì dữ liệu cá nhân giống nhau. Đồng thời, chưa được xác minh không có nghĩa là được bỏ qua nguy cơ tính hai chỗ.

### 5.2. Kiểm tra điều kiện trước khi chọn kết quả đại diện

Một điểm quy đổi cao có thể đến từ hồ sơ không đủ điều kiện. Kết quả đó không được dùng để thay thế một kết quả hợp lệ thấp hơn.

Đối với mỗi bộ:

```text
(thí sinh, đơn vị xét tuyển, đợt xét, phương thức, phiên bản quy tắc)
```

cần biết tối thiểu:

- Đã đủ minh chứng bắt buộc chưa?
- Điểm đã chốt và nguồn điểm được xác thực chưa?
- Đạt ngưỡng và điều kiện riêng của đơn vị xét tuyển chưa?
- Kết quả đang hợp lệ, chờ xác minh, bị loại hay đã bị thay thế?
- Nếu có nhiều chứng chỉ hoặc lượt thi đầu vào, cơ sở cho dùng kết quả nào?

Không mặc định lần thi đầu vào mới nhất hoặc điểm cao nhất luôn được chấp nhận. Đó là một quy tắc cần được xác định cho từng phương thức.

### 5.3. Khóa dữ liệu dùng cho lần chạy

Ảnh chụp phải bao gồm nguyện vọng, kết quả hợp lệ, quy tắc, chỉ tiêu và các chỗ đã khóa nếu có.

Trong thời gian chạy:

- Dữ liệu đến muộn được đưa vào hàng chờ xử lý của lần sau.
- Không đọc trực tiếp một bảng điểm đang bị sửa.
- Thay đổi chỉ tiêu phải tạo phiên bản được duyệt.
- Nếu có kết quả từ hệ thống bên ngoài, lưu mã đợt đối soát và trạng thái xác nhận của nguồn đó.

Một lần chạy nội bộ không được tự coi là kết quả chung cuộc nếu quy trình của cơ sở còn yêu cầu đối soát ở cấp khác.

## 6. Hợp nhất theo nguyện vọng, không chỉ khử trùng dòng

Giả sử cơ sở chọn mô hình chung danh sách cạnh tranh. Một cách đặc tả có thể là:

1. Tạo danh sách kết quả đủ điều kiện cho từng thí sinh và từng đơn vị xét tuyển.
2. Chọn kết quả đại diện theo quy tắc đã duyệt; giữ liên kết tới mọi kết quả nguồn.
3. Xếp hạng thí sinh trong từng đơn vị xét tuyển bằng một bộ tiêu chí có thứ tự đầy đủ.
4. Phân bổ theo thứ tự nguyện vọng của thí sinh và thứ hạng của từng đơn vị.
5. Lặp xét bù đến khi không còn thay đổi.
6. Kiểm tra giới hạn chỉ tiêu, tính duy nhất của chỗ giữ và các trạng thái loại trừ.
7. Sinh kết quả dự kiến kèm lý do trước khi trình duyệt.

Thứ tự nguyện vọng thể hiện thí sinh thích lựa chọn nào hơn. Thứ hạng tuyển chọn thể hiện một đơn vị ưu tiên thí sinh nào hơn. Không được trộn hai thứ tự này thành một trường “ưu tiên” mơ hồ.

Một phương án phân bổ có thể cho thí sinh đề xuất vào nguyện vọng cao nhất chưa bị từ chối; mỗi đơn vị tạm giữ các thí sinh có thứ hạng tốt nhất trong số đã đề xuất và từ chối phần vượt chỉ tiêu. Người bị từ chối chuyển sang nguyện vọng tiếp theo. Những chỗ tạm giữ vẫn có thể thay đổi ở vòng sau.

**Đây không phải thuật toán mặc định cho mọi trường.** Nó chỉ phù hợp khi chính sách cho phép cách phân bổ đó, thứ hạng đã xác định và các ràng buộc được mô hình hóa tương ứng. Khi có hạn mức chéo, nhóm dành riêng hoặc cam kết đã khóa, không được bỏ qua chúng để dùng một thuật toán đơn giản hơn.

## 7. Sản phẩm mẫu: hai phương thức, hai chương trình

### 7.1. Chính sách giả định của cơ sở Minh Họa

Phạm vi: cơ sở **CS_MINH_HOA**, khóa **K27**, đợt **D1**, chính sách **HN-K27-D1/v1**.

- Chương trình A có **3 chỗ**, chương trình B có **2 chỗ**.
- Dùng một danh sách cạnh tranh chung cho mỗi chương trình, không có hạn mức riêng M1/M2.
- M1 là kết quả thi đầu vào; M2 là kết quả học bạ.
- Cả bảy thí sinh đã được đối chiếu định danh và đủ điều kiện đối với các nguyện vọng đã nộp.
- Chỉ dùng các kết quả có trong ảnh chụp đã chốt. Dấu “—” nghĩa là không có kết quả tham gia, không phải điểm 0.
- Điểm hợp nhất là giá trị theo bảng QD-K27/v1; ví dụ này không có điểm ưu tiên đối tượng hoặc khu vực.
- Với từng chương trình, lấy điểm hợp nhất cao hơn trong các kết quả hợp lệ. Nếu hai phương thức cho cùng điểm, ghi nhận M1 trước M2 theo quy tắc của ví dụ, không giữ hai chỗ.
- Xếp hạng theo điểm hợp nhất giảm dần, rồi điểm tiêu chí phụ giảm dần. Nếu cả hai vẫn bằng nhau, ví dụ yêu cầu dừng nhóm đồng hạng để xử lý theo quyết định được duyệt; không dùng thứ tự nhập dữ liệu.
- Phân bổ bằng cơ chế thí sinh đề xuất theo nguyện vọng như phần 6.
- Các kết quả đang xét là **dự kiến trước xác nhận**. Chưa có chỗ đã khóa hoặc trường hợp bảo lưu.
- Danh sách chờ chỉ giữ những lựa chọn thí sinh còn có thể nhận theo nguyện vọng và chính sách này.

Chính sách này cố ý đơn giản để kiểm chứng số liệu. Không suy rộng sang một quy định tuyển sinh thực tế.

### 7.2. Dữ liệu phương thức và quy đổi

Đây là toàn bộ các cặp giá trị cần dùng trong ví dụ, trích từ bảng quy đổi giả định:

| Phương thức | Điểm nguồn | Điểm hợp nhất |
|---|---:|---:|
| M1 | 26,4 | 92 |
| M1 | 25,8 | 90 |
| M1 | 25,2 | 88 |
| M1 | 24,6 | 86 |
| M1 | 24,0 | 84 |
| M1 | 23,4 | 82 |
| M2 | 29,0 | 94 |
| M2 | 28,5 | 92 |
| M2 | 28,0 | 90 |
| M2 | 27,5 | 88 |
| M2 | 27,0 | 86 |
| M2 | 26,5 | 84 |

Không nội suy những giá trị ngoài bảng này. Trong hệ thống thực, bảng hoặc công thức đầy đủ phải là đầu vào có phiên bản. Với ca minh họa, điều kiện hai chương trình cho phép dùng cùng bộ điểm hợp nhất và cùng tiêu chí phụ; không mặc định điều này đúng với các chương trình khác.

| Thí sinh | Điểm nguồn M1 | Điểm nguồn M2 | Tiêu chí phụ | Thứ tự nguyện vọng |
|---|---:|---:|---:|---|
| TS01 | 26,4 | 28,0 | 9,0 | A → B |
| TS02 | 25,2 | 29,0 | 8,0 | A |
| TS03 | 25,8 | — | 8,5 | B → A |
| TS04 | 24,6 | 28,5 | 8,8 | A → B |
| TS05 | 24,0 | 27,5 | 7,8 | B → A |
| TS06 | 25,8 | 27,0 | 8,0 | A → B |
| TS07 | 23,4 | 26,5 | 7,5 | A → B |

### 7.3. Tạo kết quả đại diện

| Thí sinh | Hợp nhất từ M1 | Hợp nhất từ M2 | Kết quả đại diện | Lý do |
|---|---:|---:|---|---|
| TS01 | 92 | 90 | 92, nguồn M1 | Cao hơn trong các kết quả hợp lệ |
| TS02 | 88 | 94 | 94, nguồn M2 | Cao hơn trong các kết quả hợp lệ |
| TS03 | 90 | — | 90, nguồn M1 | Chỉ có M1 |
| TS04 | 86 | 92 | 92, nguồn M2 | Cao hơn trong các kết quả hợp lệ |
| TS05 | 84 | 88 | 88, nguồn M2 | Cao hơn trong các kết quả hợp lệ |
| TS06 | 90 | 86 | 90, nguồn M1 | Cao hơn trong các kết quả hợp lệ |
| TS07 | 82 | 84 | 84, nguồn M2 | Cao hơn trong các kết quả hợp lệ |

Thứ hạng theo điểm và tiêu chí phụ là:

```text
TS02 > TS01 > TS04 > TS03 > TS06 > TS05 > TS07
```

Hai điểm bằng nhau được giải thích rõ:

- TS01 và TS04 cùng 92; TS01 đứng trước vì tiêu chí phụ 9,0 > 8,8.
- TS03 và TS06 cùng 90; TS03 đứng trước vì tiêu chí phụ 8,5 > 8,0.

Thứ hạng này không có nghĩa TS02 được xét vào B: TS02 không nộp nguyện vọng B.

### 7.4. Các vòng phân bổ

| Vòng | Đề xuất mới | A tạm giữ, tối đa 3 | B tạm giữ, tối đa 2 | Người bị từ chối trong vòng |
|---|---|---|---|---|
| 1 | TS01, TS02, TS04, TS06, TS07 vào A; TS03, TS05 vào B | TS02, TS01, TS04 | TS03, TS05 | A từ chối TS06, TS07 |
| 2 | TS06, TS07 vào B | TS02, TS01, TS04 | TS03, TS06 | B từ chối TS05, TS07 |
| 3 | TS05 vào A; TS07 hết nguyện vọng | TS02, TS01, TS04 | TS03, TS06 | A từ chối TS05 |

Kết quả dự kiến:

| Thí sinh | Kết quả | Giải thích |
|---|---|---|
| TS01 | A | Thuộc 3 người được A giữ |
| TS02 | A | Đứng đầu A theo điểm hợp nhất |
| TS03 | B | B là nguyện vọng 1 và còn trong 2 người được giữ |
| TS04 | A | Thuộc 3 người được A giữ |
| TS05 | Chưa có chỗ | Không còn trong chỉ tiêu B; không vào được A |
| TS06 | B | B là nguyện vọng 2; được giữ sau khi bị A từ chối |
| TS07 | Chưa có chỗ | Không vào được A hoặc B |

Kiểm tra số học:

```text
A: 3 người / 3 chỗ
B: 2 người / 2 chỗ
Tổng số người giữ chỗ: 5
Tổng số chỗ được sử dụng: 5
Số thí sinh chưa có chỗ: 2
Không thí sinh nào giữ hai chỗ.
```

Không gọi đây là “5 sinh viên đã nhập học”. Đây là năm kết quả phân bổ dự kiến, còn phải qua các bước phê duyệt, công bố và xác nhận theo quy trình đã định.

### 7.5. Danh sách chờ phải xét cả kết quả đang giữ

Theo chính sách ví dụ:

| Chương trình | Danh sách chờ còn phù hợp | Vì sao |
|---|---|---|
| A | TS06 → TS05 → TS07 | TS06 thích A hơn B đang giữ; TS05 và TS07 chưa có chỗ |
| B | TS05 → TS07 | Hai người chưa có chỗ và có nguyện vọng B |

TS03 không nằm trong danh sách chờ A vì đang giữ B là nguyện vọng cao hơn. TS01 và TS04 không chờ B vì đã giữ A là nguyện vọng cao hơn. TS02 không có nguyện vọng B.

Danh sách chờ vì vậy không phải “tất cả người không nằm trong danh sách trúng tuyển của ngành”.

### 7.6. Chỗ trống có thể tạo thành chuỗi điều chuyển

Xét ca độc lập sau kết quả trên: **trước xác nhận**, TS04 rút toàn bộ hồ sơ và chính sách cho phép xét bù theo cùng danh sách chờ.

1. A có một chỗ trống.
2. TS06 đứng đầu danh sách chờ A, được chuyển dự kiến từ B sang A.
3. Việc chuyển thành công giải phóng một chỗ ở B.
4. TS05 đứng đầu danh sách chờ B, được đưa vào B.

Kết quả mới:

```text
A = {TS02, TS01, TS06}
B = {TS03, TS05}
TS04 = đã rút
TS07 = chưa có chỗ
```

Tổng vẫn là 5 người giữ 5 chỗ. Không cộng TS04 vào tổng vì đã rút.

Nếu B đã được TS06 xác nhận và chính sách không cho điều chuyển tự động, không được áp dụng chuỗi này nguyên xi. Phải kiểm tra quyền nâng nguyện vọng, sự đồng ý cần thiết, trạng thái khóa và thời hạn trả lời. Thay đổi điều kiện đó tạo thành một ca nghiệp vụ khác.

### 7.7. Đặc tả đầu ra và lý do thiết kế

Bộ sản phẩm của ca này gồm chính sách 7.1, dữ liệu và kết quả đại diện 7.2–7.3, nhật ký vòng 7.4, kết quả từng người, đối soát 5 chỗ và danh sách chờ 7.5. Nhánh rút hồ sơ 7.6 là một ca xét bù độc lập, không sửa ngầm kết quả ban đầu. Có thể dùng bộ tiêu chí nghiệm thu sau để kiểm chứng toàn bộ chuỗi:

| Mã | Given — dữ kiện đã chốt | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| AC-01 | CS_MINH_HOA, K27, D1, HN-K27-D1/v1; bảy thí sinh ở 7.2 | Chạy hợp nhất lần đầu | A = {TS02, TS01, TS04}; B = {TS03, TS06}; TS05, TS07 chưa có chỗ; tất cả ở trạng thái dự kiến |
| AC-02 | TS02 có M1 hợp lệ = 88 và M2 hợp lệ = 94 sau quy đổi | Tạo kết quả đại diện | Chọn 94 từ M2; vẫn truy được cả hai kết quả nguồn; chỉ tính một người |
| AC-03 | Kết quả AC-01 và quyền chờ theo 7.1 | Lập danh sách chờ | A: TS06 → TS05 → TS07; B: TS05 → TS07; không thêm TS03 vào chờ A |
| AC-04 | AC-01; TS04 rút trước xác nhận; được phép xét bù | Chốt chuỗi điều chuyển thành công | A = {TS02, TS01, TS06}; B = {TS03, TS05}; TS04 đã rút; TS07 chưa có chỗ; tổng vẫn 5 |
| AC-05 | Như AC-04 nhưng chưa cấp thành công A cho TS06 | Thao tác cấp A thất bại và phục hồi xong | TS06 vẫn giữ B; A còn chỗ trống; TS05 chưa được cấp B; không công bố chuỗi là thành công |
| AC-06 | Một yêu cầu xét bù đã chốt thành công | Gửi lại cùng mã yêu cầu và cùng ngữ cảnh | Trả lại kết quả đã có, không phát sinh chỗ, quyết định hoặc thông báo trùng |

Ba lựa chọn thiết kế cần giải thích được:

1. **Giữ kết quả nguồn, chọn một đại diện:** bảo toàn minh chứng khi M2 bị phúc tra; nếu chỉ lưu 94, không thể biết có được dùng M1 = 88 hay phải loại hồ sơ.
2. **Giữ chỗ dự kiến theo vòng và xét bù:** TS05 có thể được B giữ ở vòng 1 nhưng bị TS06 thay ở vòng 2. Vì vậy chưa phát thông báo trúng tuyển chính thức ngay ở vòng đầu.
3. **Khóa phiên bản và kiểm tra bất biến trước phê duyệt:** cùng dữ liệu phải tái hiện được AC-01; dữ liệu mới tạo lần chạy mới với báo cáo tác động, không ghi đè quyết định cũ.

Ngoại lệ AC-05 phải có dấu vết lỗi và kết quả phục hồi. Khi chỗ cuối bị hai tác vụ tranh đồng thời, kết quả chốt phải tuân thủ 10.1; không lấy việc đã gửi thông báo làm bằng chứng rằng chỗ đã được cấp hợp lệ.

## 8. Trạng thái và dấu vết cần đủ để giải thích kết quả

Không dùng một cột “đậu/rớt” cho mọi công đoạn.

### 8.1. Trạng thái theo từng phương thức

Một mô hình trạng thái tham khảo:

```text
CHỜ_XÁC_MINH
    → ĐỦ_ĐIỀU_KIỆN
    → ĐÃ_CHỐT

CHỜ_XÁC_MINH → KHÔNG_ĐỦ_ĐIỀU_KIỆN
ĐÃ_CHỐT → BỊ_THAY_THẾ_BỞI_PHIÊN_BẢN_MỚI
```

Kết quả không đủ điều kiện cần mã lý do, không chỉ ghi chú tự do. Kết quả bị thay thế vẫn được giữ để giải thích một lần chạy cũ.

### 8.2. Trạng thái quyết định hợp nhất

Cần phân biệt ít nhất:

- Dự kiến được giữ chỗ.
- Chờ xử lý ngoại lệ hoặc đồng hạng.
- Đã phê duyệt.
- Đã công bố.
- Đang chờ xác nhận.
- Đã xác nhận.
- Hết hạn xác nhận.
- Đã rút hoặc quyết định đã bị thay thế.

Danh sách chờ là quan hệ giữa thí sinh và từng lựa chọn, có thứ hạng và điều kiện tham gia riêng. Một thí sinh có thể đang giữ B nhưng chờ A trong chính sách cho phép. Vì vậy, không nên ép “chờ” thành một trạng thái duy nhất thay cho toàn bộ hồ sơ.

### 8.3. Dữ liệu giải thích tối thiểu

Mỗi kết quả cần truy được:

```text
thí sinh và đơn vị xét tuyển
nguyện vọng cùng ảnh chụp đã dùng
kết quả phương thức nguồn và trạng thái hợp lệ
điểm trước/sau quy đổi, quy tắc làm tròn và tiêu chí phụ
chính sách, bảng quy đổi và chỉ tiêu có phiên bản
lần chạy và thời điểm chốt
lý do giữ, từ chối, chờ hoặc loại
quyết định phê duyệt và người có thẩm quyền
thông báo, hạn xác nhận và phản hồi liên quan
quyết định trước đó nếu kết quả được thay thế
```

Với TS06 trong ví dụ, lời giải thích phải thể hiện được: đạt 90 từ M1, A không còn chỗ theo thứ hạng, được xét B là nguyện vọng tiếp theo và được B giữ. Chỉ ghi “trúng tuyển B” chưa đủ để giải quyết khiếu nại về A.

Thông tin thí sinh được xem và thông tin hội đồng xét tuyển được xem phải có phạm vi khác nhau. Không cần công khai toàn bộ hồ sơ cá nhân của người xếp trên để giải thích quy tắc và vị trí của người hỏi.

## Lỗi thường gặp và cách sửa

| Tình huống | Biểu hiện sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| Hai phương thức đều đạt | Giữ hai chỗ rồi chỉ khử trùng ở báo cáo cuối | Đếm dòng thay cho người, làm thiếu chỗ cho người kế tiếp | Hợp nhất trên định danh đã xác minh, giải phóng chỗ và xét bù đúng nhóm |
| Điểm cao nhưng minh chứng không hợp lệ | Chọn điểm cao nhất trước khi kiểm tra điều kiện | Điểm không đủ điều kiện làm người không hợp lệ chiếm chỉ tiêu | Loại kết quả không đủ điều kiện trước khi chọn đại diện; TS02 chỉ dùng M1 nếu M2 bị loại |
| Cùng thang điểm | So trực tiếp điểm học bạ với điểm thi | Cùng đơn vị hiển thị nhưng không cùng ý nghĩa, gây xếp hạng sai | Dùng mô hình và bảng quy đổi đã phê duyệt, lưu cả điểm nguồn và điểm quy đổi |
| Điểm ưu tiên | Cộng ở nguồn rồi cộng thêm khi hợp nhất | Cộng lặp làm tăng điểm và thay đổi người nhận chỗ | Lưu rõ điểm thành phần và công đoạn áp dụng, kiểm thử tổng chỉ cộng một lần |
| Cùng mức hiển thị | Xếp theo tên hoặc thứ tự dòng | Tiêu chí ngầm khiến đổi thứ tự nhập là đổi kết quả | Dùng độ chính xác, quy tắc làm tròn và tiêu chí phụ đã duyệt; chặn nhóm vẫn đồng hạng |
| Chứng chỉ đến sau hạn | Chèn vào danh sách đang chốt | Hai người trong cùng lần chạy có thể bị xét trên thời điểm dữ liệu khác nhau | Ghi nhận đến muộn và xử lý đúng đợt/ngoại lệ được duyệt, không thay ảnh chụp cũ |
| Thí sinh đổi nguyện vọng | Ghi đè dữ liệu đang dùng | Không tái hiện được kết quả cũ hoặc giải thích vì sao giữ lựa chọn thấp | Lưu phiên bản, kiểm tra hạn sửa và chọn đúng ảnh chụp nguyện vọng |
| Phương thức chưa chốt | Coi điểm tạm là chính thức | Quyết định có thể dựa trên điểm sau đó bị thu hồi | Đánh dấu tạm; chỉ phân bổ nếu chính sách cho phép, ghi rõ điều kiện và bước chốt còn thiếu |
| Thay đổi kết quả sau phúc tra | Sửa một dòng điểm nhưng giữ mọi quyết định | Thứ hạng, chỗ giữ và danh sách chờ không còn nhất quán | Lập báo cáo tác động trước khi tái hợp nhất, phê duyệt quyết định thay thế nếu cần |
| Chỉ tiêu mới | Dùng số mới cho một phần danh sách cũ | Tổng và hạn mức nhóm thuộc hai phiên bản khác nhau | Tạo phiên bản chỉ tiêu, xác định phạm vi chạy lại và phê duyệt |
| Hết hạn xác nhận | Cấp chỗ cho người chờ mà chưa thu hồi chỗ cũ | Cùng chỗ có hai người giữ hoặc trạng thái thu hồi không có căn cứ | Chuyển trạng thái và giải phóng chỗ theo quyết định hợp lệ rồi mới xét bù |
| Nguồn bên ngoài phản hồi chậm | Tuyên bố cuối cùng ngay sau lần chạy nội bộ | Công bố trước khi đối soát xong có thể mâu thuẫn kết quả được chốt | Giữ trạng thái chờ đối soát, lưu mã đợt và chỉ chuyển trạng thái khi đủ điều kiện |

### Phân biệt phúc tra tuyển sinh với phúc khảo học phần

Một yêu cầu điều chỉnh điểm thi đầu vào hoặc minh chứng tuyển sinh phải liên kết đúng hồ sơ, nguồn kết quả và quy trình tuyển sinh. Nó không phải yêu cầu phúc khảo một lần thi của học phần sau nhập học.

Nếu kết quả đầu vào thay đổi, hệ thống tạo phiên bản kết quả mới và đánh giá ảnh hưởng lên quyết định tuyển chọn. Không sửa ngầm dữ liệu cũ, không tự hủy một quyết định đã công bố khi chưa có thẩm quyền và quy trình xử lý tương ứng.

Tương tự, một người đã từng học không tự được miễn mọi học phần sau khi trúng tuyển. Học lại, lần đăng ký mới, lần thi và công nhận tín chỉ thuộc các nghiệp vụ học vụ riêng, được xét theo chương trình của khóa và chính sách cơ sở áp dụng.

## 10. Tranh suất cuối, chạy lại và thông báo

### 10.1. Hai tác vụ cùng thấy một chỗ trống

Một đợt xét bù tự động và một cán bộ xử lý thủ công có thể cùng nhìn thấy “còn 1 chỗ”.

Yêu cầu nghiệp vụ:

- Một chỗ chỉ được cấp cho tối đa một thí sinh trong cùng phạm vi chỉ tiêu.
- Cả hai thao tác phải kiểm tra lại phiên bản chỉ tiêu và trạng thái chỗ khi chốt.
- Tác vụ đến sau phải nhận kết quả rõ ràng: chỗ không còn khả dụng hoặc cần xét lại.
- Không được báo thành công cho cả hai rồi giải quyết bằng cách tăng chỉ tiêu ngoài thẩm quyền.

Việc giữ chỗ tạm có thời hạn chỉ được dùng nếu chính sách định nghĩa rõ nó có trừ vào số chỗ khả dụng hay không và khi nào được giải phóng.

### 10.2. Điều chuyển A/B cần tránh mất hoặc nhân đôi chỗ

Trong chuỗi TS06 chuyển B sang A:

- Không giải phóng B trước khi việc nhận A được bảo đảm theo quy trình.
- Không coi TS06 là hai người hoặc hai chỗ cuối cùng.
- Nếu bước cấp A thất bại, phải giữ được trạng thái hợp lệ trước đó hoặc đưa về một trạng thái xử lý ngoại lệ rõ ràng.
- Chỉ phát thông báo phản ánh quyết định đã chốt; thông báo dự kiến phải ghi rõ tính dự kiến.

BA cần mô tả kết quả thành công, thất bại và phục hồi. Không chỉ mô tả đường đi thuận lợi trên giao diện.

### 10.3. Chạy lại không tạo thêm quyết định hoặc gửi lặp

Với cùng ảnh chụp dữ liệu, chính sách và chỉ tiêu, kết quả phải tái hiện được. Nếu chưa có quy tắc giải đồng hạng, lần chạy phải dừng ở đúng ngoại lệ đó, không bốc thăm ngầm hoặc phụ thuộc thứ tự đọc.

Một yêu cầu xử lý bị gửi lại không được tạo thêm chỗ, thêm thư thông báo hoặc thêm lượt xác nhận. Khi có dữ liệu mới, phải phân biệt:

- **Thử lại cùng thao tác:** không làm phát sinh tác dụng trùng.
- **Lần chạy mới:** có ảnh chụp hoặc chính sách mới, có báo cáo chênh lệch.
- **Quyết định thay thế:** có phê duyệt và tham chiếu quyết định trước.

Không dùng “chạy lại cho tới khi ra đủ chỉ tiêu” làm quy tắc nghiệp vụ.

## 11. Bộ bất biến dùng để kiểm chứng

Các bất biến sau áp dụng cho mô hình ví dụ; nếu cơ sở có mô hình khác, phải điều chỉnh và ghi rõ phạm vi:

1. Trong cùng đợt và cùng phạm vi loại trừ, mỗi thí sinh giữ tối đa một kết quả phân bổ.
2. Số chỗ đang được giữ hoặc đã khóa theo chính sách không vượt chỉ tiêu được duyệt.
3. Mỗi kết quả đại diện đều truy được ít nhất một kết quả phương thức đủ điều kiện.
4. Mỗi người được phân bổ đều có nguyện vọng phù hợp trong ảnh chụp áp dụng.
5. Không có trường hợp được giữ ở nguyện vọng thấp trong khi một nguyện vọng cao hơn còn khả dụng và người đó đáp ứng đầy đủ điều kiện phân bổ.
6. Một người rời danh sách không tự làm biến mất dấu vết về lý do và kết quả trước.
7. Chỉ tiêu không được dùng đồng thời cho nhiều nhóm trừ khi chính sách mô tả rõ cách tính dùng chung.
8. Kết quả đã công bố không bị thay đổi chỉ vì người xem mở màn hình sau khi dữ liệu nguồn được cập nhật.
9. Cùng đầu vào đã khóa phải cho cùng kết quả hoặc cùng ngoại lệ chưa xử lý.
10. Tổng chỗ và số người phải đối chiếu bằng định danh, không bằng số dòng kết quả phương thức.

Ở mô hình có nhóm chỉ tiêu riêng, bất biến tổng chỉ tiêu chưa đủ. Cần kiểm tra cả từng nhóm, phần chuyển chỉ tiêu và phần đã phê duyệt chuyển.

## 12. Các ca kiểm thử nghiệp vụ trọng yếu

| Mã | Dữ kiện kiểm thử | Kết quả cần chứng minh |
|---|---|---|
| HN-01 | TS02 có M1 = 88, M2 = 94; cả hai hợp lệ | Chọn M2 = 94, vẫn giữ cả hai kết quả nguồn |
| HN-02 | TS02 M2 = 94 nhưng không đủ minh chứng bắt buộc; M1 hợp lệ | Không chọn M2; dùng M1 nếu vẫn đủ điều kiện theo chính sách |
| HN-03 | TS01 và TS04 cùng 92, tiêu chí phụ khác nhau | TS01 xếp trên TS04, không phụ thuộc thứ tự nhập |
| HN-04 | Hai thí sinh bằng cả điểm lẫn mọi tiêu chí đã cấu hình | Chặn quyết định của nhóm đồng hạng để xử lý theo thẩm quyền, không tự dùng mã hồ sơ |
| HN-05 | Bộ dữ liệu bảy thí sinh ở phần 7 | A giữ TS02, TS01, TS04; B giữ TS03, TS06; tổng 5 |
| HN-06 | TS03 đang giữ B là nguyện vọng 1 | Không đưa TS03 vào danh sách chờ A là nguyện vọng 2 |
| HN-07 | TS04 rút trước xác nhận trong điều kiện phần 7.6 | A nhận TS06, B nhận TS05; không vượt 5 chỗ |
| HN-08 | Hai tác vụ cùng cấp chỗ cuối | Chỉ một tác vụ được chốt thành công |
| HN-09 | Cùng yêu cầu xét bù được gửi lại | Không tạo thêm quyết định, chỗ hoặc thông báo trùng |
| HN-10 | Điểm mới đến sau lúc tạo ảnh chụp | Lần chạy cũ giữ nguyên; dữ liệu mới chờ xử lý theo chính sách |
| HN-11 | Điều chỉnh điểm làm đổi thứ hạng sau công bố | Có báo cáo tác động và quyết định có thẩm quyền trước khi thay kết quả |
| HN-12 | Hai hồ sơ cùng họ tên, chưa xác minh định danh | Không tự gộp hoặc tự xóa một kết quả |
| HN-13 | Chỗ trống thuộc M2 trong mô hình hạn mức riêng | Xét bù M2 hoặc chuyển theo quyết định hợp lệ, không dùng tùy ý |
| HN-14 | Thí sinh đã xác nhận lựa chọn thấp hơn và bị khóa | Không tự nâng nguyện vọng nếu chính sách chưa cho phép |
| HN-15 | Chương trình đào tạo có phiên bản mới sau đợt tuyển | Không tự đổi chương trình áp dụng cho khóa hoặc quyền công nhận tín chỉ |

Những ca này phải kiểm tra cả kết quả, lý do và dấu vết. Màn hình hiển thị đúng nhưng số chỗ nội bộ bị trừ hai lần vẫn là lỗi nghiệp vụ.

## Bài thực hành

Bốn bài độc lập dùng chính sách và bảng dữ liệu phần 7. Không cộng dồn thay đổi giữa các bài; các mã và số điểm dưới đây đều thuộc dữ liệu giả định CS_MINH_HOA/K27/D1.

1. **Chọn kết quả đại diện.** Đầu vào: TS02 có M1 nguồn 25,2, M2 nguồn 29,0; TS04 có M1 nguồn 24,6, M2 nguồn 28,5. Cả hai phương thức hợp lệ, dùng QD-K27/v1. Lập bảng gồm thí sinh, hai điểm quy đổi, kết quả được chọn, phương thức ghi nhận và số người được tính. Nêu hai thí sinh khác trong bảng 7.2 cũng nhận đại diện từ M2 nhưng có M1 hợp lệ.
2. **Loại một nguồn và phân bổ lại.** Đầu vào: toàn bộ bảy thí sinh phần 7; chỉ M2 của TS02 không hợp lệ trước lần chạy đầu. M1 của TS02 vẫn hợp lệ; mọi dữ kiện khác giữ nguyên, TS02 chỉ có nguyện vọng A. Xuất thứ hạng mới, bảng các vòng đề xuất, kết quả cuối A/B và người chưa có chỗ; giải thích vì sao không chuyển TS02 sang B.
3. **Phục hồi điều chuyển và tranh suất cuối.** Đầu vào độc lập: kết quả gốc 7.4; TS04 đã rút hợp lệ; được phép xét bù trước xác nhận. Thao tác chuyển TS06 từ B sang A bị lỗi trước khi chốt A, sau đó một cán bộ khác cũng yêu cầu cấp cùng chỗ cuối A. Xuất trạng thái an toàn ngay sau phục hồi, ba điều kiện kiểm tra khi thử lại và hai tiêu chí Given–When–Then cho trường hợp lỗi/chạy đồng thời. Không tự tăng chỉ tiêu hoặc cho người thứ hai bỏ qua thứ tự chờ.
4. **Đặc tả bản giải thích quyết định.** Đầu vào độc lập: kết quả gốc 7.4 và danh sách chờ 7.5. TS05 hỏi vì sao chưa có chỗ dù ở vòng đầu được B giữ. Soạn một bản giải thích ngắn gửi riêng TS05, một dòng dấu vết nội bộ có mã phiên bản và ba tiêu chí nghiệm thu về dữ liệu, quyền xem, thông báo. Bản gửi thí sinh không được lộ họ tên, minh chứng hoặc hồ sơ cá nhân của người xếp trên.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Bảng kết quả:

   | Thí sinh | M1 quy đổi | M2 quy đổi | Đại diện | Số người được tính |
   |---|---:|---:|---|---:|
   | TS02 | 88 | 94 | 94, M2 | 1 |
   | TS04 | 86 | 92 | 92, M2 | 1 |

   Mỗi người có hai kết quả nguồn nhưng chỉ một đại diện cho từng đơn vị xét tuyển theo chính sách. TS05 và TS07 cũng thỏa điều kiện vì M2 lần lượt là 88 và 84, cao hơn M1 là 84 và 82; không xóa các kết quả M1 hợp lệ.

2. TS02 còn M1 = 88. Thứ hạng mới là TS01, TS04, TS03, TS06, TS02, TS05, TS07; TS02 đứng trước TS05 nhờ tiêu chí phụ 8,0 > 7,8.

   | Vòng | Đề xuất | A giữ | B giữ | Từ chối |
   |---|---|---|---|---|
   | 1 | TS01, TS02, TS04, TS06, TS07 vào A; TS03, TS05 vào B | TS01, TS04, TS06 | TS03, TS05 | TS02, TS07 tại A |
   | 2 | TS07 vào B; TS02 hết nguyện vọng | TS01, TS04, TS06 | TS03, TS05 | TS07 tại B |

   Kết quả cuối A = {TS01, TS04, TS06}, B = {TS03, TS05}; TS02 và TS07 chưa có chỗ. TS02 không được tự chuyển B vì ảnh chụp nguyện vọng không có B. Loại M2 không đồng nghĩa loại toàn bộ hồ sơ của TS02.

3. Sau phục hồi: A = {TS02, TS01}, B = {TS03, TS06}; TS04 đã rút; TS05 và TS07 chưa có chỗ; A còn một chỗ hợp lệ, tổng giữ 4/5. Không được đưa TS04 trở lại chỉ để khôi phục tổng 5. Ba kiểm tra trước khi thử lại: (a) phiên bản chính sách, chỉ tiêu và trạng thái chỗ chưa bị thay; (b) TS06 còn giữ B và còn đủ quyền chờ A; (c) mã yêu cầu, dấu vết lỗi và thông báo không tạo tác dụng trùng.

   - Given TS06 giữ B và cấp A chưa chốt, When thao tác cấp A lỗi, Then giữ được B, A còn trống và chưa cấp B cho TS05, vì chuỗi chưa thành công.
   - Given hai tác vụ cùng xin chốt chỗ cuối A theo thứ tự chờ hợp lệ, When chúng chạy đồng thời, Then chỉ một tác vụ chốt được phiên bản chỗ; tác vụ còn lại nhận kết quả đã xử lý hoặc xung đột và đọc lại trạng thái. Không cấp chỗ cho ứng viên khác bỏ qua TS06; không gửi hai thông báo thành công.

4. Bản gửi riêng có thể viết: “Kết quả xét của bạn tại CS_MINH_HOA, khóa K27, đợt D1 đang ở mức dự kiến theo HN-K27-D1/v1. M1 được quy đổi 84; M2 được quy đổi 88 và là kết quả đại diện. Nguyện vọng của bạn là B rồi A. B có 2 chỗ và A có 3 chỗ. Việc B tạm giữ bạn ở vòng 1 chưa phải kết quả cuối; các đề xuất hợp lệ ở vòng sau khiến bạn không còn trong 2 vị trí được B giữ, đồng thời chưa vào được 3 vị trí ở A. Bạn hiện chờ thứ 1 tại B và thứ 2 tại A theo danh sách của lần chạy này; đó không phải cam kết sẽ được cấp chỗ.” Chỉ hiển thị vị trí chờ nếu chính sách quyền xem cho phép.

   Dấu vết nội bộ mẫu: `TS05 | CS_MINH_HOA/K27/D1 | HN-K27-D1/v1 | QD-K27/v1 | HS-D1/S03 | CT-D1/S02 | RUN-D1-003 | M2=88 | B→A | CHUA_CO_CHO | B:1,A:2 | NGOAI_PHAM_VI_CHI_TIEU`. Mã lý do cuối là mã minh họa cần được cơ sở chuẩn hóa; dấu vết này liên kết tiếp đến nguồn M1/M2 và nhật ký vòng ở 7.4.

   Ba tiêu chí nghiệm thu: (a) điểm, trạng thái và vị trí chờ khớp lần chạy tham chiếu, không lấy dữ liệu mới nhất đang sửa; (b) tài khoản TS05 chỉ xem hồ sơ và thông tin so sánh được phép, không nhận hồ sơ cá nhân của người khác; (c) thông báo ghi rõ dự kiến và không gọi việc được tạm giữ ở vòng 1 là quyết định trúng tuyển đã công bố. Các tiêu chí này vừa giải thích đủ lý do vừa giữ đúng phạm vi chia sẻ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao không thể ghép hai bảng M1 và M2 rồi chọn ba dòng đầu cho A?
2. Thứ tự nguyện vọng của thí sinh khác thứ hạng tuyển chọn của chương trình như thế nào?
3. Vì sao TS06 có thể chờ A dù đang giữ B, còn TS03 thì không?
4. Nếu hai người bằng toàn bộ tiêu chí đã duyệt, cán bộ có được tự dùng thời gian nộp hồ sơ để phân hạng không?
5. Tại sao chính sách đang có hiệu lực hôm nay không tự áp dụng cho mọi lần chạy trước đó?
6. Gửi lại cùng yêu cầu xét bù khác một lần chạy mới có điểm đầu vào đã sửa ở điểm nào?
7. Phúc tra điểm đầu vào và phúc khảo một lần thi học phần có thể dùng chung một quyết định điều chỉnh không?

<details>
<summary>Đáp án gợi ý cho 7 câu tự kiểm tra</summary>

1. Số dòng không bằng số người; cùng thí sinh có thể chiếm nhiều dòng, còn điểm hai nguồn chưa chắc so được trực tiếp. Cần kiểm tra điều kiện, quy đổi, nguyện vọng, chỉ tiêu và xét bù trước khi chọn người, không chỉ chọn dòng.
2. Nguyện vọng thể hiện thí sinh thích A hay B hơn; thứ hạng thể hiện một chương trình ưu tiên người nào khi cạnh tranh chỗ. Trộn hai thứ tự làm sai cả việc lựa chọn nơi giữ lẫn quyền xét người tiếp theo.
3. TS06 muốn A hơn B nên còn quyền nâng lên A theo chính sách ví dụ; TS03 đã giữ B là nguyện vọng cao hơn A. Danh sách chờ phải tôn trọng thứ tự lựa chọn và trạng thái đang giữ, không gồm mọi người ngoài danh sách của A.
4. Không tự bổ sung tiêu chí. Chỉ dùng thời gian nộp nếu đã được phê duyệt và đúng phạm vi; nếu chưa có quy tắc phải chuyển nhóm đồng hạng sang xử lý theo thẩm quyền để tránh thứ tự ngầm.
5. Hiệu lực và phạm vi đợt áp dụng là hai điều kiện khác nhau. Kết quả cũ phải tái hiện bằng đúng phiên bản đã dùng; muốn hồi tố cần căn cứ và quyết định xác định rõ đối tượng, không suy từ ngày cập nhật tệp.
6. Thử lại cùng yêu cầu trả về kết quả đã có mà không tạo tác dụng trùng. Điểm mới làm đổi ảnh chụp nên cần lần chạy mới, báo cáo chênh lệch và quy trình quyết định thay thế nếu ảnh hưởng kết quả đã chốt; không mượn mã yêu cầu cũ để ghi đè.
7. Không. Phúc tra đầu vào liên kết hồ sơ và nguồn điểm tuyển sinh; phúc khảo học phần liên kết lần thi, lần đăng ký và quy định học vụ tương ứng. Trúng tuyển không tự công nhận tín chỉ, miễn tiên quyết hoặc tạo một lần thi đạt trong chương trình áp dụng cho khóa.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định cơ sở, khóa, đợt, đơn vị xét tuyển và phạm vi tối đa một chỗ của mỗi người.
- [ ] Đã chốt phiên bản quy tắc từng phương thức, bảng quy đổi, chính sách hợp nhất và chỉ tiêu.
- [ ] Đã đối chiếu định danh; kết quả nghi trùng có quy trình xác minh, không gộp theo tên.
- [ ] Đã loại nguồn không đủ điều kiện trước khi chọn đại diện và vẫn giữ liên kết nguồn hợp lệ còn lại.
- [ ] Đã kiểm chứng bộ tiêu chí xếp hạng, độ chính xác và đường xử lý đồng hạng, không dùng thứ tự dòng.
- [ ] Đã đối chiếu nguyện vọng và kết quả giữ chỗ của từng người; tổng và từng nhóm chỉ tiêu đều không vượt mức được duyệt.
- [ ] Đã kiểm tra TS06 chờ A và TS03 không chờ A; danh sách chờ có thứ hạng, điều kiện và phiên bản.
- [ ] Đã kiểm thử rút hồ sơ, chuỗi xét bù, tranh chỗ cuối và phục hồi lỗi mà không mất hoặc nhân đôi chỗ.
- [ ] Đã thử lại cùng yêu cầu để chứng minh không tạo trùng chỗ, quyết định hoặc thông báo; lần chạy mới có báo cáo chênh lệch.
- [ ] Đã tách dự kiến, phê duyệt, công bố, xác nhận và nhập học; thông báo chỉ phản ánh trạng thái thực được phép công bố.
- [ ] Đã kiểm tra quyền xem bản giải thích; hồ sơ người khác không bị lộ và quyết định tuyển sinh không tự đổi chương trình theo khóa hoặc công nhận tín chỉ.

## Kết luận

Hợp nhất nhiều phương thức là bài toán **định danh, điều kiện, khả năng so sánh, nguyện vọng và quyền sử dụng chỉ tiêu**. Khử trùng hồ sơ chỉ là một bước nhỏ.

Một kết quả đáng tin cậy phải chỉ ra được: ai được xét, bằng nguồn nào, theo chính sách phiên bản nào, đang giữ chỗ ở đâu, vì sao không giữ lựa chọn khác và điều gì xảy ra khi chỗ trống hoặc kết quả đầu vào thay đổi. Việc tuyển được người học là điểm bắt đầu của nhập học, không thay thế các quy tắc chương trình theo khóa, đăng ký học phần, lần thi và công nhận tín chỉ về sau.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ đối chiếu quy định và cách công bố chính sách; không biến dữ liệu giả định của bài thành quy định của một cơ sở thật. Tài liệu năm 2025 chỉ dùng cho bối cảnh năm đó hoặc so sánh lịch sử; khi triển khai phải chọn văn bản, thông tin tuyển sinh và quyết định đúng phiên bản áp dụng.

1. **Bộ GDĐT — Thông tư 06/2026/TT-BGDĐT, Quy chế tuyển sinh các ngành đào tạo trình độ đại học và ngành Giáo dục Mầm non trình độ cao đẳng.** Tra phạm vi, nguyên tắc xét tuyển và xử lý nguyện vọng; đối chiếu trước khi lựa chọn mô hình hợp nhất. [Bản đăng tại Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=217071&pageid=27160&typegroupid=6).
2. **Bộ GDĐT — Công văn 2457/BGDĐT-GDĐH ngày 19/05/2025, Hướng dẫn tuyển sinh đại học, tuyển sinh cao đẳng năm 2025.** Tra hướng dẫn vận hành đợt tuyển và quy đổi tương đương trong bối cảnh năm 2025; không tự áp dụng lịch hoặc điều kiện này cho K27. [Cổng thông tin tuyển sinh của Bộ GDĐT](https://tuyensinh.moet.gov.vn/ts/van-ban/huong-dan-tuyen-sinh-dai-hoc-tuyen-sinh-cao-dang-nam-2025--aef42fe9-a823-4465-9b86-d05e8d4bd7dc).
3. **Đại học Bách khoa Hà Nội — Phương án quy đổi mức điểm chuẩn tuyển sinh đại học năm 2025.** Tra ví dụ chính thức về công bố quan hệ quy đổi giữa phương thức; chỉ tham khảo cho đúng cơ sở/năm, không thay bảng QD-K27/v1 giả định bằng bảng của trường khác. [Phương án trên cổng tuyển sinh ĐHBK Hà Nội](https://ts.hust.edu.vn/tin-tuc/phuong-an-quy-doi-muc-diem-chuan-tuyen-sinh-dai-hoc-nam-2025).

