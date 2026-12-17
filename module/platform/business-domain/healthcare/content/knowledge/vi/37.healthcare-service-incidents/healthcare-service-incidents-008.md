# Ưu tiên xử lý công việc tồn theo cam kết phục vụ do đơn vị quy định

> **Trọng tâm bài học:** Giải thích thứ tự rà soát hình thức của các thẻ học liệu bằng điều kiện tham gia và khóa so sánh QL-01 đã cho. **Nguyên tắc cốt lõi:** Chỉ xếp thẻ đủ điều kiện, giữ riêng thẻ chưa xếp cùng lý do và gắn mọi kết quả với đúng ảnh chụp, tick tương đối và phiên bản quy ước.

## Mục tiêu học tập

1. Tách thẻ đủ điều kiện xếp thứ tự khỏi thẻ đang thiếu dữ liệu hoặc chờ liên kết học liệu.
2. Tính và giải thích thứ tự từ cùng một ảnh chụp dữ liệu và cùng một phiên bản quy ước.
3. Chỉ ra vì sao một thay đổi dữ liệu có thể tạo ra bảng thứ tự mới mà vẫn giữ được bảng cũ để đối chiếu.
4. Kiểm chứng bảng trả lời bằng tập mã duy nhất, số lượng từng nhóm và tiêu chí phân định giữa hai thẻ liền nhau.
5. Phát hiện dữ kiện mâu thuẫn và viết nhận xét yêu cầu giảng viên làm rõ mà không tự sửa dữ liệu nguồn.

## 1. Phạm vi và cách hiểu bài học

Trong chương **Sự cố vận hành**, bài này chỉ luyện cách giải thích thứ tự của **một hàng đợi rà soát giấy tờ hành chính giả lập do giảng viên cung cấp**. Đầu ra là bảng thứ tự các thẻ bài tập, lý do xếp hạng và danh sách thẻ chưa đủ điều kiện xếp. Không có thao tác trên hệ thống của cơ sở y tế.

Toàn bộ thẻ trong bài liên quan đến bố cục, số trang, tiêu đề và hình thức của tài liệu lớp học. Các tài liệu này không được dùng để tiếp nhận, phục vụ hay ra quyết định đối với người bệnh. Mã thẻ, trạng thái và quy tắc đều được tạo riêng cho bài tập.

> **Giới hạn bắt buộc:** “Cam kết phục vụ” trong bài là tên gọi của một quy ước sắp thẻ trong lớp, không phải cam kết hay quy trình của một đơn vị thực tế. `tick` chỉ là số thứ tự tương đối do giảng viên gán, không quy đổi thành phút, giờ, ngày hoặc thời hạn thực. Bài không hướng dẫn phân loại người bệnh, ưu tiên y khoa, tiếp cận dịch vụ, xử lý sự cố thực tế hoặc ứng phó an ninh mạng.

Trong phạm vi module BUSINESS_DOMAIN_HEALTHCARE, cần giữ đúng ranh giới đối tượng:

| Đối tượng | Có phải một thẻ trong hàng đợi bài này không? |
|---|---|
| Hồ sơ người bệnh | Không; bài không thu thập hay xử lý hồ sơ người bệnh |
| Lịch hẹn | Không; thứ tự thẻ không thay đổi lịch hẹn nào |
| Lượt khám | Không; không có hàng đợi khám trong mô hình |
| Chỉ định dịch vụ | Không; không xếp hay thay đổi chỉ định |
| Kết quả chuyên môn | Không; không đánh giá hoặc điều chỉnh kết quả |
| Thẻ rà soát hình thức tài liệu hành chính của lớp | Có; đây là đối tượng duy nhất được xếp thứ tự |

Các nội dung về thu tiền, hoàn tiền, bảo hiểm, trách nhiệm viện phí, chẩn đoán và điều trị không nằm trong dữ liệu hay quyết định của bài. Kiến thức BA nền tảng đã được trình bày trong BUSINESS_ANALYSIS; ở đây chỉ thực hành đọc một quy ước đã cho và áp dụng nhất quán trên bộ thẻ hữu hạn.

## 2. Đừng đồng nhất “có trong danh sách tồn” với “được xếp ngay”

Một danh sách có bảy thẻ không có nghĩa cả bảy thẻ đều được đưa vào bảng thứ tự. Trong bài tập, “tồn” chỉ có nghĩa thẻ chưa kết thúc lượt rà soát hình thức. Một thẻ có thể đang thiếu mốc do giảng viên gán hoặc phải chờ một trang học liệu tham chiếu.

Ta tách hai câu hỏi:

- **Điều kiện tham gia:** thẻ có đủ dữ liệu và liên kết cần thiết để được xếp không?
- **Vị trí tương đối:** trong nhóm đã đủ điều kiện, thẻ đứng trước hay sau thẻ nào theo quy ước?

Thứ tự không tự làm mất đi điều kiện còn thiếu. Nếu QT-004 đang chờ một trang học liệu thì việc thẻ ấy có mốc nhỏ hơn không biến nó thành thẻ sẵn sàng. Ngược lại, đưa QT-004 ra ngoài bảng thứ tự không được làm QT-004 biến mất khỏi danh sách tồn.

### 2.1. Các trạng thái dùng trong lớp

| Trạng thái | Ý nghĩa trong bộ thẻ giả lập | Cách thể hiện trên đầu ra |
|---|---|---|
| `SAN_SANG` | Đủ trường bắt buộc; không còn liên kết học liệu phải chờ | Được xếp thứ tự |
| `CHO_LIEN_KET` | Đủ trường bắt buộc nhưng giảng viên ghi còn chờ một thẻ tham chiếu | Danh sách riêng, kèm mã liên kết |
| `THIEU_DU_LIEU` | Thiếu ít nhất một trường bắt buộc | Danh sách riêng, nêu đúng trường thiếu |
| `DA_RA_SOAT` | Đã kết thúc lượt rà soát hình thức trong mô phỏng | Ngoài tập tồn, nhưng vẫn giữ bản ghi đối chiếu |

`DA_RA_SOAT` không có nghĩa tài liệu được duyệt, được xuất bản hoặc được đưa vào sử dụng thực tế. Đây chỉ là trạng thái của một lượt bài tập.

### 2.2. Không tự điền thay phần giảng viên chưa cung cấp

Nếu một thẻ thiếu `moc_ra_soat`, người học ghi nhận trường thiếu và đặt thẻ vào nhóm `THIEU_DU_LIEU`. Không lấy `tick_nhan` thay thế, không mặc định mốc bằng 0, không tự suy ra từ tên giấy tờ.

Nếu dữ liệu ghi `SAN_SANG` nhưng đồng thời có ghi chú “còn chờ QT-003”, hai phần dữ liệu đang mâu thuẫn. Đầu ra phải đánh dấu mâu thuẫn để giảng viên làm rõ, không âm thầm chọn một phần làm đúng. Bài không đặt ra cách xử lý các tình huống ngoài lớp học.

## 3. Quy ước lớp học QL-01

### 3.1. Điều kiện của mô hình

Giảng viên cung cấp quy ước **QL-01, phiên bản 1** với các điều kiện sau:

- Có một bộ thẻ hữu hạn tại mỗi ảnh chụp dữ liệu.
- Mỗi thẻ có mã duy nhất dạng `QT-001`, `QT-002`… với phần số có cùng độ dài.
- `tick_nhan` và `moc_ra_soat` là số nguyên không âm được cung cấp sẵn.
- `tick_hien_tai` là số nguyên không âm của ảnh chụp đang xét; `tick_nhan` không được lớn hơn số này.
- `moc_ra_soat` không nhỏ hơn `tick_nhan` trong bộ đề hợp lệ này.
- Không có trọng số tiền tệ, độ nghiêm trọng, đặc điểm người bệnh hoặc tiêu chí chuyên môn.
- Đầu ra chỉ là thứ tự rà soát hình thức của các thẻ `SAN_SANG`.

Các điều kiện này là giả định của bài tập, không phải chuẩn áp dụng cho cơ sở y tế. Khi có đầu vào vi phạm điều kiện, người học nêu lỗi dữ liệu thay vì tự sửa quy ước.

### 3.2. Các trường tối thiểu của một thẻ

| Trường | Nội dung | Ví dụ giả lập |
|---|---|---|
| `ma_the` | Định danh thẻ bài tập, không phải định danh người bệnh | `QT-003` |
| `noi_dung` | Việc rà soát hình thức được giao | Kiểm tra hai phông chữ trên bìa tài liệu lớp |
| `tick_nhan` | Vị trí tương đối khi thẻ được đưa vào bộ đề | `1` |
| `moc_ra_soat` | Mốc tương đối giảng viên dùng để sắp thẻ | `10` |
| `trang_thai` | Một trong các trạng thái đã định nghĩa | `SAN_SANG` |
| `cho_the` | Mã thẻ học liệu cần chờ; để trống nếu không có | Trống |

Ảnh chụp dữ liệu còn có hai trường dùng chung: `ma_anh_chup` và `tick_hien_tai`. Phiên bản quy ước được ghi ở đầu bảng kết quả, không chép thành một quy tắc mới trên từng thẻ.

### 3.3. Chia nhóm theo mốc tương đối

Chỉ xét thẻ đã vượt qua bước kiểm tra điều kiện:

| Mã nhóm | Điều kiện | Cách đọc trong lớp |
|---|---|---|
| `M0` | `moc_ra_soat < tick_hien_tai` | Mốc nằm trước tick của ảnh chụp |
| `M1` | `moc_ra_soat = tick_hien_tai` | Mốc trùng tick của ảnh chụp |
| `M2` | `moc_ra_soat > tick_hien_tai` | Mốc nằm sau tick của ảnh chụp |

`M0` được xếp trước `M1`, rồi đến `M2`. Các tên nhóm chỉ mô tả quan hệ số học. Không diễn giải `M0` thành vi phạm cam kết thực tế hay dấu hiệu rủi ro đối với người bệnh.

### 3.4. So sánh các thẻ trong cùng nhóm

Trong mỗi nhóm, dùng lần lượt:

1. `moc_ra_soat` nhỏ hơn đứng trước.
2. Nếu mốc bằng nhau, `tick_nhan` nhỏ hơn đứng trước.
3. Nếu cả hai giá trị bằng nhau, mã thẻ tăng dần quyết định vị trí.

Vì mã có cùng cấu trúc và phần số được đệm đủ chữ số, `QT-002` đứng trước `QT-007`. Nếu mã trùng nhau, đó là lỗi đầu vào, không phải tình huống để áp dụng tiêu chí cuối.

Có thể biểu diễn khóa so sánh như sau:

```text
khoa(the) = (thu_tu_nhom, moc_ra_soat, tick_nhan, ma_the)

thu_tu_nhom: M0 = 0; M1 = 1; M2 = 2
So sánh từ trái sang phải; thành phần khác nhau đầu tiên quyết định.
```

Đây là một bộ tiêu chí theo thứ tự, không phải công thức cộng điểm. Không tự cộng các mốc lại với nhau, không biến chúng thành điểm chất lượng và không dùng chúng để đưa ra kết luận về con người hay đơn vị.

Trong mô hình này, mốc nhỏ hơn được đặt trước cả khi chỉ sắp toàn bộ theo `moc_ra_soat`. Việc giữ ba nhóm giúp người học giải thích kết quả bằng lời. Không cần thêm một công thức khác để tạo ra thứ tự khác với quy ước.

## 4. Sản phẩm mẫu: bộ thẻ do giảng viên cung cấp

Xét ảnh chụp **LOP-A/v1**, với `tick_hien_tai = 12`, áp dụng **QL-01/v1**. Đây là một bộ đề độc lập, không ghép với dữ liệu từ bài khác.

| Mã thẻ | Nội dung rà soát hình thức của tài liệu lớp | `tick_nhan` | `moc_ra_soat` | Trạng thái | Liên kết còn chờ |
|---|---|---:|---:|---|---|
| QT-001 | Kiểm tra tiêu đề trên bản mẫu áp phích hành chính giả lập | 4 | 10 | `SAN_SANG` | Không |
| QT-002 | Kiểm tra lề trang của tập phiếu bài tập trống | 2 | 12 | `SAN_SANG` | Không |
| QT-003 | Kiểm tra hai phông chữ trên bìa tài liệu lớp | 1 | 10 | `SAN_SANG` | Không |
| QT-004 | Đối chiếu chân trang của phụ lục với trang mẫu trong QT-003 | 3 | 11 | `CHO_LIEN_KET` | QT-003 |
| QT-005 | Kiểm tra số thứ tự trong mục lục của sổ tay giả lập | 5 | Chưa được cung cấp | `THIEU_DU_LIEU` | Không |
| QT-006 | Kiểm tra số thứ tự các mục của tài liệu tự học hành chính | 6 | 14 | `SAN_SANG` | Không |
| QT-007 | Kiểm tra nhãn trang bị lặp trong phiếu đóng vai của lớp | 2 | 12 | `SAN_SANG` | Không |

Giảng viên xác định rằng liên kết QT-004 chỉ được gỡ khi đã cung cấp trang mẫu sau lượt rà soát QT-003. Người học không được tự coi liên kết đã gỡ chỉ vì QT-003 đứng đầu bảng.

Tất cả giấy tờ trong bảng đều là học liệu không chứa nội dung người bệnh. Không thay các thẻ này bằng yêu cầu thực tế để suy ra quyết định vận hành.

### 4.1. Bước một: đối chiếu điều kiện tham gia

Kết quả phân tập:

- **Đủ điều kiện:** QT-001, QT-002, QT-003, QT-006, QT-007.
- **Chờ liên kết học liệu:** QT-004, chờ QT-003.
- **Thiếu dữ liệu:** QT-005, thiếu `moc_ra_soat`.

Số thẻ tồn được bảo toàn: `7 = 5 + 1 + 1`. Không có thẻ `DA_RA_SOAT` trong ảnh chụp v1. Hai thẻ chưa được xếp vẫn phải hiển thị ở phần riêng của kết quả.

### 4.2. Bước hai: lập khóa so sánh

| Mã thẻ đủ điều kiện | Nhóm tại tick 12 | Khóa so sánh |
|---|---|---|
| QT-001 | M0 | `(0, 10, 4, QT-001)` |
| QT-002 | M1 | `(1, 12, 2, QT-002)` |
| QT-003 | M0 | `(0, 10, 1, QT-003)` |
| QT-006 | M2 | `(2, 14, 6, QT-006)` |
| QT-007 | M1 | `(1, 12, 2, QT-007)` |

Không lập khóa cho QT-004 và QT-005. Gán cho các thẻ này một thứ hạng rất lớn vẫn làm sai ý nghĩa: chúng chưa đủ điều kiện tham gia, không phải thẻ đủ điều kiện nhưng ít được ưu tiên hơn.

### 4.3. Bước ba: công bố bảng thứ tự và lý do

**Bảng thứ tự LOP-A/v1, QL-01/v1, tick 12:**

| Vị trí | Mã thẻ | Giải thích |
|---:|---|---|
| 1 | QT-003 | Nhóm M0; cùng mốc 10 với QT-001 nhưng tick nhận 1 nhỏ hơn 4 |
| 2 | QT-001 | Nhóm M0; đứng sau QT-003 và trước các thẻ nhóm M1 |
| 3 | QT-002 | Nhóm M1; cùng mốc và tick nhận với QT-007, mã thẻ nhỏ hơn |
| 4 | QT-007 | Nhóm M1; đứng sau QT-002 theo tiêu chí mã |
| 5 | QT-006 | Nhóm M2; là thẻ duy nhất của nhóm này |

Kèm bảng trên phải có:

| Thẻ chưa xếp | Lý do cụ thể | Dữ kiện cần được giảng viên cung cấp hoặc xác nhận |
|---|---|---|
| QT-004 | Còn chờ trang mẫu từ QT-003 | Xác nhận liên kết học liệu đã được gỡ |
| QT-005 | Thiếu `moc_ra_soat` | Giá trị mốc rà soát của chính QT-005 |

Một bảng chỉ ghi “QT-003 trước QT-001” là chưa đủ để đối chiếu. Kết quả cần ghi rõ ảnh chụp, tick và phiên bản quy ước, vì cùng một thẻ có thể được xếp khác khi đầu vào đã thay đổi.

### 4.4. Các điểm phân tích thiết kế của sản phẩm mẫu

1. **Tách điều kiện khỏi thứ tự:** QT-004 có mốc 11 nhưng chưa được lập khóa; nếu trộn hai bước, một giá trị số sẽ che mất liên kết học liệu còn chờ. QT-005 cũng không nhận giá trị mặc định để lọt vào bảng.
2. **Dùng khóa có thứ tự thay vì tổng điểm:** QT-003 đứng trước QT-001 do `tick_nhan`; QT-002 đứng trước QT-007 do mã thẻ. Ghi thành phần phân định giúp người học khác kiểm tra từng cặp mà không phải đoán lý do.
3. **Bảo toàn cả số lượng lẫn danh tính:** Hai bảng đầu ra phải chứa đúng bảy mã khác nhau. Tổng `7 = 5 + 1 + 1` chỉ đạt khi không có mã bị lặp hay bị bỏ sót.
4. **Gắn dữ kiện với phiên bản:** Nhãn LOP-A/v1, QL-01/v1 và tick 12 xác định bộ đầu vào dùng để tính. Giữ chúng cùng kết quả giúp đối chiếu với nhánh mới mà không sửa ngược lý do cũ.

### 4.5. Tiêu chí nghiệm thu và nhánh ngoại lệ

Các tiêu chí sau chỉ nghiệm thu **bảng trả lời của bài tập**, không xác nhận chất lượng hay quyền sử dụng các tài liệu được nêu trên thẻ.

| Mã | Given — dữ kiện đã cho | When — thao tác trên bài tập | Then — kết quả phải có |
|---|---|---|---|
| AC-01 | LOP-A/v1, QL-01/v1, tick 12 | Lập bảng thứ tự | Đúng chuỗi QT-003, QT-001, QT-002, QT-007, QT-006 và lý do từng vị trí |
| AC-02 | QT-004 còn chờ QT-003 | Xét điều kiện tham gia | QT-004 chỉ ở bảng chưa xếp, kèm lý do chờ trang mẫu; không có khóa hay thứ hạng |
| AC-03 | QT-005 thiếu `moc_ra_soat` | Đối chiếu trường bắt buộc | Ghi đúng trường thiếu, không điền 0 hay lấy `tick_nhan` thay thế |
| AC-04 | QT-002 và QT-007 bằng mốc, bằng tick nhận | So sánh hai thẻ | QT-002 đứng trước QT-007 theo mã, không theo vị trí dòng ban đầu |
| AC-05 | Cả bảy mã của đề còn trong phạm vi đối chiếu | Kiểm tra hai bảng đầu ra | Tập mã khớp đầu vào, mỗi mã đúng một lần và tổng là `5 + 1 + 1 = 7` |
| AC-06 | Một bản đề độc lập ghi QT-004 `SAN_SANG` nhưng vẫn còn chờ QT-003 | Rà soát tính nhất quán | Ghi riêng lỗi mâu thuẫn, không lập khóa cho QT-004 và không tự chọn dữ kiện để sửa đề |

AC-06 là nhánh ngoại lệ của bước kiểm tra dữ liệu. Bảng chứa một thẻ mâu thuẫn không được mô tả là bảng thứ tự hoàn chỉnh cho mọi thẻ; chỉ các thẻ có dữ kiện hợp lệ mới được xếp. Nhận xét gửi giảng viên trong bài làm có thể là: “QT-004 đồng thời có nhãn sẵn sàng và ghi chú còn chờ; đề cần xác nhận điều kiện liên kết trước khi tính vị trí.” Đây là nội dung mô phỏng trên giấy, không yêu cầu liên hệ hay thao tác bên ngoài lớp học.

## 5. Quy trình tạo một bảng thứ tự có thể giải thích

```mermaid
flowchart TD
    A[Nhận ảnh chụp bộ thẻ của lớp] --> B[Đọc phiên bản quy ước và tick tương đối]
    B --> C{Dữ liệu từng thẻ có hợp lệ?}
    C -->|Không| D[Ghi thẻ thiếu hoặc mâu thuẫn dữ liệu]
    C -->|Có| E{Còn liên kết học liệu phải chờ?}
    E -->|Có| F[Ghi danh sách chờ và mã liên kết]
    E -->|Không| G{Đã kết thúc lượt rà soát?}
    G -->|Có| H[Giữ bản ghi ngoài tập tồn]
    G -->|Không| I[Lập nhóm M0 M1 M2 và khóa so sánh]
    I --> J[Sắp các thẻ sẵn sàng]
    D --> K[Đối chiếu tổng số và mã thẻ]
    F --> K
    H --> K
    J --> K
    K --> L[Lưu bảng kết quả theo ảnh chụp]
```

Ở bước kiểm tra dữ liệu, phải xét cả quan hệ giữa trường trạng thái và ghi chú liên kết. Một nhãn `SAN_SANG` đơn lẻ không phủ định được ghi chú chờ đang có trong cùng ảnh chụp.

Các câu hỏi kiểm tra đầu ra:

1. Mỗi mã thẻ của đầu vào có xuất hiện đúng một lần ở một nhóm đầu ra không?
2. Bảng thứ tự có chứa đúng các thẻ đủ điều kiện chưa kết thúc lượt rà soát không?
3. Mọi cặp đứng cạnh nhau có tuân theo khóa so sánh không?
4. Thẻ ngoài bảng thứ tự có lý do cụ thể, thay vì nhãn chung chung như “chưa xử lý”, không?
5. Bảng có chỉ ra đúng quy ước và ảnh chụp đã dùng không?

Việc đối chiếu số lượng là cần thiết nhưng chưa đủ. Nếu bảng vừa bỏ QT-005 vừa lặp QT-001, tổng số dòng có thể vẫn bằng bảy. Cần đối chiếu cả tập mã duy nhất và số lượng.

## 6. Khi có thay đổi: tạo kết quả mới, không sửa ngược dữ kiện cũ

### 6.1. Gỡ liên kết học liệu không đồng nghĩa thay mốc

Sau bảng LOP-A/v1, giảng viên đưa ra một thay đổi mô phỏng:

- QT-003 chuyển sang `DA_RA_SOAT`.
- Trang mẫu đã được cung cấp; liên kết chờ của QT-004 được gỡ và QT-004 chuyển sang `SAN_SANG`.
- Những trường khác không thay đổi.
- `tick_hien_tai` vẫn là 12.

Tạo ảnh chụp **LOP-A/v2**, vẫn dùng **QL-01/v1**. Bản mới là do nội dung bộ thẻ thay đổi, không phải vì đã trôi qua một khoảng thời gian thực.

Thứ tự mới là:

```text
QT-001 → QT-004 → QT-002 → QT-007 → QT-006
```

Giải thích:

- QT-003 đã ra khỏi tập tồn nên không còn ở bảng thứ tự mới.
- QT-004 đủ điều kiện tham gia và có mốc 11; thẻ đứng sau QT-001 có mốc 10, trước các thẻ có mốc 12.
- Không đổi mốc của QT-004 từ 11 thành 12 chỉ vì liên kết được gỡ tại ảnh chụp này.
- QT-005 vẫn thiếu mốc, không được tự đưa vào bảng mới.

Đối chiếu cả bảy thẻ trong v2: năm thẻ được xếp, một thẻ thiếu dữ liệu và một thẻ đã kết thúc lượt rà soát. Bảng LOP-A/v1 vẫn được giữ để giải thích vì sao trước đó QT-004 chưa có vị trí.

### 6.2. Tick thay đổi không tự xác nhận thẻ đã được rà soát

Xét **một nhánh độc lập từ LOP-A/v1**, không nối tiếp tình huống v2 ở trên. Giảng viên chỉ đổi `tick_hien_tai` từ 12 sang 13, giữ nguyên toàn bộ dữ liệu thẻ.

Khi ấy QT-002 và QT-007 từ nhóm M1 sang M0; chúng vẫn giữ mốc 12. Thứ tự của năm thẻ đủ điều kiện vẫn là:

```text
QT-003 → QT-001 → QT-002 → QT-007 → QT-006
```

Nhóm có thể đổi trong khi thứ tự tổng thể không đổi. QT-004 vẫn đang chờ và QT-005 vẫn thiếu mốc. Không suy ra một thẻ đã được rà soát chỉ vì tick lớn hơn.

### 6.3. Quy ước mới và dữ liệu mới là hai loại thay đổi khác nhau

| Loại thay đổi trong lớp | Thành phần cần đổi trên đầu ra | Thành phần không tự đổi |
|---|---|---|
| Giảng viên bổ sung mốc còn thiếu | Phiên bản ảnh chụp bộ thẻ và bảng thứ tự được tính lại | Phiên bản quy ước, nếu tiêu chí sắp không đổi |
| Giảng viên xác nhận gỡ liên kết | Trạng thái, liên kết và phiên bản ảnh chụp | Mốc của thẻ, trừ khi có dữ kiện riêng về mốc |
| Giảng viên thay tiêu chí sắp thẻ | Phiên bản quy ước và bảng kết quả mới | Lịch sử bảng đã tạo theo quy ước cũ |

Người học không tự thêm một ngoại lệ mang tên “ưu tiên đặc biệt”. Nếu bộ đề cần ngoại lệ nhưng chưa cho cách áp dụng, ghi nhận câu hỏi còn mở cho giảng viên. Không đưa ra cách ưu tiên thực tế thay thế.

## 7. Bản ghi giải thích và quyền thao tác trong mô phỏng

Để một người học khác có thể tính lại, bản ghi kết quả chỉ cần chứa:

```text
Ảnh chụp: LOP-A/v1
Quy ước: QL-01/v1
Tick hiện tại: 12 (đơn vị tương đối của bài tập)
Thẻ tồn: 7
Được xếp: 5
Chờ liên kết học liệu: 1
Thiếu dữ liệu: 1
Thứ tự: QT-003, QT-001, QT-002, QT-007, QT-006
Tiêu chí phân định cuối của QT-002 và QT-007: mã thẻ
```

Không cần bổ sung tên thật, thông tin tài khoản, nội dung khám chữa bệnh hay dữ liệu tài chính vào bản ghi. Mã thẻ chỉ định danh học liệu giả lập.

Trong lớp, giảng viên cung cấp và điều chỉnh bộ đề; người học đọc ảnh chụp, tính thứ tự và ghi lý do. Việc người học được sửa bảng trả lời không đồng nghĩa được đổi dữ liệu nguồn của đề. Vai trò này chỉ có ý nghĩa trong bài tập, không mô tả quyền trên một phần mềm hay hệ thống y tế thực tế.

Ví dụ nhận xét có thể đối chiếu được:

> “Theo LOP-A/v1 và QL-01/v1, QT-004 chưa được xếp vì đang chờ QT-003. Mốc 11 không thay thế điều kiện phải có trang mẫu.”

Ví dụ nhận xét chưa đủ căn cứ:

> “QT-004 không quan trọng.”

Câu thứ hai gán thêm ý nghĩa mà quy ước không cung cấp. Bảng chỉ mô tả điều kiện tham gia và vị trí của thẻ bài tập, không đánh giá giá trị công việc hay mức độ an toàn.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không đúng với QL-01/v1 | Cách sửa trong bài tập |
|---|---|---|
| Xếp QT-004 ngay vì mốc 11 đứng trước mốc 12 | Bỏ qua điều kiện đang chờ liên kết học liệu, làm bảng chứa thẻ chưa đủ điều kiện | Giữ thẻ ở danh sách chờ cho đến khi có ảnh chụp xác nhận gỡ liên kết |
| Điền 0 cho mốc còn thiếu của QT-005 | Tự tạo dữ kiện làm thẻ lên đầu bảng | Nêu rõ thiếu `moc_ra_soat`, không lập khóa |
| Để QT-007 trước QT-002 tùy ý | Bỏ tiêu chí mã khi mốc và tick nhận đều bằng nhau, khiến cùng dữ liệu có nhiều câu trả lời | So sánh mã chuẩn hóa theo quy ước đã cho: QT-002 trước QT-007 |
| Chỉ xuất năm thẻ có thứ tự | Làm hai thẻ còn lại biến mất khỏi kết quả đối chiếu | Xuất thêm nhóm chờ và nhóm thiếu dữ liệu |
| Đổi mốc QT-004 khi thẻ được gỡ liên kết | Trộn thay đổi điều kiện với thay đổi dữ liệu mốc, tạo vị trí không còn dựa trên đề | Chỉ sửa đúng trường giảng viên đã thay đổi; giữ mốc 11 khi đề không đổi mốc |
| Ghi đè bảng v1 bằng kết quả v2 | Không còn giải thích được khác biệt giữa hai bảng | Giữ kết quả riêng cho từng ảnh chụp |
| Cộng mốc và tick nhận thành tổng điểm | Đổi sang một quy tắc chưa được cung cấp, có thể đảo kết quả QL-01/v1 | Giữ khóa so sánh và thứ tự tiêu chí nguyên vẹn, không cộng các thành phần |
| Dùng nội dung thẻ để suy đoán mức khẩn cấp | Đưa tiêu chí ngoài mô hình vào kết quả | Chỉ dùng dữ kiện và tiêu chí QL-01/v1 |
| Nói tick 12 tương ứng một giờ hoặc ngày cụ thể | Tự tạo phép quy đổi không có trong đề | Giữ tick là số thứ tự tương đối của lớp |

## 8. Cách đọc kết quả mà không suy diễn quá mức

Từ LOP-A/v1, có thể khẳng định:

- Năm thẻ đủ điều kiện được xếp theo thứ tự đã nêu.
- Hai thẻ của nhóm M0, hai thẻ của nhóm M1 và một thẻ của nhóm M2 nằm trong bảng thứ tự.
- Một thẻ chờ liên kết học liệu và một thẻ thiếu dữ liệu vẫn thuộc tập tồn.
- Cùng dữ liệu hợp lệ và cùng quy ước phải cho cùng kết quả.

Không thể dùng bảng đó để kết luận:

- Một cơ sở y tế đang đáp ứng hoặc vi phạm cam kết thực tế.
- Một người bệnh hoặc một dịch vụ y tế nên được thực hiện trước đối tượng khác.
- Tài liệu có nội dung đúng, an toàn hoặc đã được cho phép sử dụng chỉ vì thẻ đã được rà soát hình thức.
- Việc đứng đầu bảng bảo đảm một thời điểm hoàn thành.
- Quy ước này bảo đảm mọi thẻ sẽ được xử lý trong một dòng thẻ phát sinh không giới hạn.

QL-01/v1 chỉ xác định thứ tự trên từng ảnh chụp hữu hạn. Bài không mô hình hóa nhân sự, năng lực thực hiện hay dòng công việc thực tế; vì vậy không được dùng bảng để suy ra thời hạn, cam kết hoặc phương án vận hành.

## Bài thực hành

Các bài dưới đây độc lập, chỉ dùng bộ thẻ giả lập; không lấy kết quả bài trước làm đầu vào bài sau trừ khi được nêu rõ.

### Bài 1 (bài C của bộ đề). Tiêu chí nhận trước có luôn quyết định không?

Trong một bộ thẻ độc lập tại tick 20, cả hai thẻ đều `SAN_SANG`, không có liên kết chờ:

| Mã thẻ | `tick_nhan` | `moc_ra_soat` |
|---|---:|---:|
| QT-101 | 3 | 22 |
| QT-102 | 8 | 21 |

QT-101 là thẻ kiểm tra căn lề, QT-102 là thẻ kiểm tra số trang của hai học liệu giả lập. Theo QL-01/v1, thẻ nào đứng trước? Nêu thành phần đầu tiên khác nhau của hai khóa so sánh. Không thêm giả định về thời gian thực hay ý nghĩa y khoa của các thẻ.

### Bài 2 (bài A của bộ đề). Bổ sung mốc còn thiếu

Xuất phát từ LOP-A/v1. Giảng viên cung cấp `moc_ra_soat = 11` cho QT-005 và xác nhận thẻ chuyển thành `SAN_SANG`. Các trường khác và tick 12 giữ nguyên.

Yêu cầu:

1. Ghi nhóm và khóa so sánh của QT-005.
2. Viết lại bảng thứ tự và lý do vị trí của QT-005.
3. Đối chiếu đủ bảy mã thẻ giữa bảng thứ tự và phần chưa xếp.
4. Nêu thẻ nào vẫn chưa được xếp và vì sao.

### Bài 3 (bài B của bộ đề). Một đầu vào mâu thuẫn

Xuất phát từ LOP-A/v1. Bản đề mới ghi QT-004 là `SAN_SANG` nhưng giữ nguyên ghi chú “còn chờ trang mẫu QT-003”. Không có xác nhận gỡ liên kết.

Yêu cầu:

1. Chỉ ra hai dữ kiện đang mâu thuẫn.
2. Viết một nhận xét ngắn để giảng viên xác nhận dữ kiện đúng.
3. Giải thích vì sao không được tự đưa QT-004 vào thứ tự chỉ dựa vào nhãn trạng thái mới.

### Bài 4. Tổng hợp và đối chiếu hai bảng trả lời

Giảng viên cung cấp một bộ độc lập **LOP-D/v1**, tick 8, QL-01/v1. Mọi nội dung đều là rà soát hình thức học liệu; QT-206 chỉ đã kết thúc lượt rà soát, không có nghĩa tài liệu được phê duyệt.

| Mã thẻ | Nội dung của thẻ lớp học | `tick_nhan` | `moc_ra_soat` | Trạng thái | Liên kết chờ |
|---|---|---:|---:|---|---|
| QT-201 | Kiểm tra tiêu đề | 1 | 7 | `SAN_SANG` | Không |
| QT-202 | Đối chiếu mục lục | 2 | 8 | `SAN_SANG` | Không |
| QT-203 | Kiểm tra căn lề phụ lục theo trang mẫu | 3 | 7 | `CHO_LIEN_KET` | QT-201 |
| QT-204 | Kiểm tra số trang | 4 | 9 | `SAN_SANG` | Không |
| QT-205 | Kiểm tra đầu trang | 5 | 8 | `SAN_SANG` | Không |
| QT-206 | Đối chiếu phông chữ | 2 | 8 | `DA_RA_SOAT` | Không |

Một thay đổi mô phỏng tạo **LOP-D/v2**: giảng viên xác nhận QT-201 đã `DA_RA_SOAT`, trang mẫu đã có và QT-203 chuyển sang `SAN_SANG`, liên kết chờ được gỡ. Tick vẫn là 8; mọi mốc, tick nhận và các thẻ khác giữ nguyên.

Yêu cầu đầu ra:

1. Lập bảng thứ tự kèm khóa so sánh cho từng phiên bản.
2. Nêu đầy đủ các mã ngoài bảng thứ tự, tách chờ liên kết và đã rà soát; ghi cả số thẻ thiếu dữ liệu.
3. Đối chiếu đủ sáu mã, phân biệt tổng số bản ghi với số thẻ tồn trong từng phiên bản.
4. Viết hai câu giải thích vì sao vị trí đầu bảng thay đổi nhưng QL-01/v1 và mốc 7 của QT-203 không đổi. Giữ riêng hai bảng trả lời.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành sau khi tự giải</summary>

**Bài 1 (C).** Cả hai thẻ ở M2 vì mốc đều lớn hơn 20. Khóa QT-101 là `(2, 22, 3, QT-101)`, khóa QT-102 là `(2, 21, 8, QT-102)`. Thành phần khác nhau đầu tiên là `moc_ra_soat`: 21 nhỏ hơn 22, nên **QT-102 trước QT-101**. Tick nhận chỉ được xét khi mốc bằng nhau, vì vậy việc QT-101 được nhận trước không đổi kết quả.

**Bài 2 (A).** QT-005 có mốc 11 nhỏ hơn tick 12, thuộc M0 với khóa `(0, 11, 5, QT-005)`. Bảng thứ tự mới của nhánh này là:

| Vị trí | Mã thẻ | Lý do |
|---:|---|---|
| 1 | QT-003 | Mốc 10, tick nhận 1 |
| 2 | QT-001 | Cùng mốc 10, tick nhận 4 đứng sau 1 |
| 3 | QT-005 | Mốc 11: sau mốc 10, trước mốc 12 |
| 4 | QT-002 | Mốc 12, tick nhận 2; mã nhỏ hơn QT-007 |
| 5 | QT-007 | Cùng mốc và tick nhận với QT-002, đứng sau theo mã |
| 6 | QT-006 | Mốc 14, thuộc M2 |

QT-004 vẫn chưa được xếp vì còn chờ trang mẫu QT-003; không có xác nhận gỡ liên kết trong đề bài này. Bảy mã QT-001 đến QT-007 xuất hiện đúng một lần: sáu mã trong bảng, QT-004 trong phần chờ. Tổng bản ghi và tập tồn đều là 7, với `7 = 6 + 1 + 0` tương ứng được xếp, chờ và thiếu dữ liệu; không có thẻ đã rà soát. Nhánh này không phải LOP-A/v2 ở mục 6.1 vì QT-003 chưa đổi trạng thái.

**Bài 3 (B).** Hai dữ kiện mâu thuẫn là `trang_thai = SAN_SANG` và ghi chú “còn chờ trang mẫu QT-003”. Có thể ghi: “Đề đang ghi QT-004 sẵn sàng nhưng liên kết QT-003 vẫn còn chờ; xin giảng viên xác nhận liên kết đã gỡ hay trạng thái đang ghi sai.” Không lập khóa hay gán vị trí cho QT-004; ghi riêng lỗi mâu thuẫn và giữ nguyên dữ liệu nguồn. Chọn riêng nhãn trạng thái sẽ bỏ qua một điều kiện tham gia chưa được xác nhận, nên không có căn cứ để coi thẻ đủ điều kiện.

**Bài 4.** Cả hai bảng đều ghi QL-01/v1, tick 8 và đúng tên ảnh chụp. Khóa của các thẻ được xếp như sau:

| Vị trí | LOP-D/v1: mã và khóa | LOP-D/v2: mã và khóa |
|---:|---|---|
| 1 | QT-201 `(0, 7, 1, QT-201)` | QT-203 `(0, 7, 3, QT-203)` |
| 2 | QT-202 `(1, 8, 2, QT-202)` | QT-202 `(1, 8, 2, QT-202)` |
| 3 | QT-205 `(1, 8, 5, QT-205)` | QT-205 `(1, 8, 5, QT-205)` |
| 4 | QT-204 `(2, 9, 4, QT-204)` | QT-204 `(2, 9, 4, QT-204)` |

- **LOP-D/v1:** Chờ liên kết: QT-203 chờ QT-201; thiếu dữ liệu: 0; đã rà soát: QT-206. Tổng sáu bản ghi gồm `4 được xếp + 1 chờ + 0 thiếu + 1 đã rà soát`; tập tồn là năm thẻ vì không gồm QT-206.
- **LOP-D/v2:** Chờ liên kết: 0; thiếu dữ liệu: 0; đã rà soát: QT-201 và QT-206. Tổng sáu bản ghi gồm `4 được xếp + 0 chờ + 0 thiếu + 2 đã rà soát`; tập tồn là bốn thẻ.
- Trong mỗi phiên bản, bốn mã trong bảng cộng các mã ngoài bảng là đúng tập QT-201 đến QT-206, không trùng. Vì QT-201 rời tập tồn và QT-203 được xác nhận đủ điều kiện, đầu bảng đổi từ QT-201 sang QT-203. Quy tắc so sánh không đổi và đề không cấp mốc mới cho QT-203, nên giữ QL-01/v1 và mốc 7, đồng thời lưu hai kết quả riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thẻ còn trong tập tồn chưa chắc đã có vị trí trong bảng thứ tự?
2. Vì sao QL-01/v1 yêu cầu mã thẻ duy nhất và phần số có cùng độ dài?
3. Một kết quả có đúng bảy dòng đã đủ chứng minh không bỏ sót thẻ trong bộ bảy thẻ chưa? Cần kiểm tra thêm gì?
4. Nếu chỉ tăng tick của LOP-A/v1 từ 12 lên 13, có thể suy ra QT-004 đã hết chờ hoặc QT-002 đã được rà soát không? Vì sao?
5. Khác biệt nào giữa thay dữ liệu bộ thẻ và thay quy ước khiến kết quả cần ghi hai loại phiên bản riêng?
6. Vì sao đứng đầu bảng không phải là lời hứa hoàn tất tài liệu, còn `DA_RA_SOAT` không phải là xác nhận tài liệu được duyệt?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Tồn chỉ mô tả chưa kết thúc lượt rà soát.** Thẻ còn có thể thiếu trường hoặc chờ học liệu; điều kiện tham gia phải đạt trước khi tính vị trí.
2. **Mã duy nhất giúp đối chiếu và phân định cuối cùng; độ dài thống nhất giúp so sánh đúng theo quy ước đã cho.** Hai thẻ trùng mã là lỗi đầu vào, không phải trường hợp được giải quyết bằng một tiêu chí bổ sung tự đặt.
3. **Chưa đủ.** Một mã bị lặp có thể bù số dòng của một mã bị bỏ; phải kiểm tra mỗi mã xuất hiện đúng một lần và tập mã đầu ra bằng tập mã đầu vào, bên cạnh tổng từng nhóm.
4. **Không suy ra được.** Tick chỉ đổi quan hệ số học với mốc. Liên kết chờ và trạng thái chỉ đổi khi đề cấp dữ kiện tương ứng; QT-004 vẫn chờ và QT-002 vẫn `SAN_SANG`.
5. **Phiên bản ảnh chụp cho biết dữ liệu nào được dùng; phiên bản quy ước cho biết tiêu chí nào được áp dụng.** Bổ sung một mốc làm đổi ảnh chụp nhưng không tự đổi quy ước; thay tiêu chí cần phiên bản quy ước mới để giải thích khác biệt mà không ghi đè lịch sử.
6. **Mô hình chỉ xác định vị trí tương đối trong bộ thẻ hữu hạn và trạng thái của một lượt bài tập.** Nó không mô hình hóa năng lực thực hiện, thời điểm hoàn tất hay thẩm quyền phê duyệt nội dung, nên hai cách diễn giải ấy đều vượt quá dữ kiện.

</details>

## Checklist trước khi xuất bản

Checklist này dùng trước khi nộp hoặc chia sẻ **bảng trả lời lớp học**, không phải quy trình xuất bản tài liệu của đơn vị thực tế.

- [ ] Xác nhận mọi thẻ chỉ rà soát bố cục, tiêu đề, số trang hoặc hình thức của học liệu giả lập; không thay bằng hồ sơ hay yêu cầu thực tế.
- [ ] Ghi đủ mã ảnh chụp, phiên bản QL-01 và tick tương đối ở mỗi bảng trả lời.
- [ ] Đối chiếu mã thẻ duy nhất, đúng định dạng và không tự chuẩn hóa bằng cách làm mất một mã khác.
- [ ] Kiểm tra trường số là số nguyên không âm; `tick_nhan ≤ tick_hien_tai` và `moc_ra_soat ≥ tick_nhan` khi mốc đã có.
- [ ] Ghi riêng thẻ thiếu trường hoặc mâu thuẫn trạng thái với liên kết; không lập khóa từ dữ liệu tự điền.
- [ ] Giữ thẻ còn chờ ngoài bảng thứ tự và nêu rõ mã liên kết; không tự gỡ chờ vì thẻ tham chiếu đứng đầu.
- [ ] Tính đúng M0–M2 và kiểm tra từng cặp liền nhau theo đầy đủ khóa, không cộng các thành phần thành điểm.
- [ ] Đối chiếu đủ mã giữa bảng thứ tự, phần chưa xếp và phần đã rà soát; tách số thẻ tồn khỏi tổng bản ghi.
- [ ] Lưu riêng kết quả từng ảnh chụp, chỉ thay các trường giảng viên đã xác nhận và không ghi đè lý do của bản cũ.
- [ ] Giữ tick là đơn vị tương đối; không diễn giải vị trí thẻ thành thời hạn, chất lượng nội dung, quyền phê duyệt hoặc quyết định phục vụ thực tế.

## 9. Kết luận

Một kết quả xếp thẻ có thể giải thích được cần gắn với **bộ dữ kiện đã chốt, điều kiện tham gia rõ ràng và thứ tự tiêu chí đã được cung cấp**. Thẻ chưa đủ điều kiện phải được theo dõi riêng; dữ kiện mới tạo ra kết quả mới thay vì sửa ngược lý do của bảng cũ.

Trong bài này, nguyên tắc đó chỉ được áp dụng cho hàng đợi rà soát hình thức giấy tờ hành chính giả lập của lớp. Không chuyển các mốc tick, nhóm M0–M2 hay thứ tự thẻ thành cam kết phục vụ, quy trình xử lý sự cố hoặc hướng dẫn ưu tiên trong cơ sở y tế thực tế.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu cách kiểm tra dữ liệu bảng, so sánh nhiều tiêu chí và nhận diện phiên bản. **QL-01 là quy ước riêng do giảng viên đặt cho bài tập**, không phải tiêu chuẩn do các nguồn này ban hành; các nguồn không cung cấp cam kết phục vụ hay cách ưu tiên trong cơ sở y tế cho bài này.

1. [W3C — Metadata Vocabulary for Tabular Data](https://www.w3.org/TR/tabular-metadata/). Tra cứu mục *Schemas* về `primaryKey` và *Inherited Properties* về `required`, `datatype` để đối chiếu ý nghĩa mã duy nhất, trường bắt buộc và kiểu dữ liệu của bộ thẻ; không cần triển khai định dạng metadata trong bài tập.
2. [Python Documentation — Sorting techniques](https://docs.python.org/3/howto/sorting.html). Tra cứu phần *Decorate-Sort-Undecorate* về so sánh tuple từ trái sang phải và tiêu chí phân định khi bằng nhau, tương ứng cách đọc khóa QL-01; không yêu cầu viết hoặc chạy mã.
3. [W3C — Data on the Web Best Practices](https://www.w3.org/TR/dwbp/). Tra cứu mục *Data Versioning*, nhất là Best Practice 7 và 8 về dấu hiệu phiên bản và lịch sử thay đổi, để giải thích vì sao cần giữ riêng bảng kết quả của từng ảnh chụp.
