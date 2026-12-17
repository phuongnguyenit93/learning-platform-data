# Thử nghiệm rollout theo giai đoạn, theo dõi lỗi và thực hành rollback artifact cùng cấu hình khi vượt ngưỡng dừng

> **Trọng tâm bài học:** Đọc các bản ghi tĩnh để quyết định tăng giai đoạn, giữ hoặc dừng rollout theo ngưỡng số đã chốt. **Nguyên tắc cốt lõi:** Chỉ công nhận rollback khi có bằng chứng khớp cả artifact lẫn cấu hình hiệu lực và đạt đủ tiêu chí phục hồi, không dùng số liệu gộp để che lỗi của nhóm mới.

## Mục tiêu học tập

Sau bài học, người học cần:

- Phân biệt bản đóng gói, cấu hình hiệu lực và cặp phát hành đã được chấp nhận.
- Đọc số liệu riêng của nhóm mới và nhóm đối chứng qua từng giai đoạn.
- Tính đúng tỷ lệ lỗi và chênh lệch **điểm phần trăm**.
- Chọn `TIẾP_TỤC`, `GIỮ`, `DỪNG_ROLLBACK` hoặc `BỊ_CHẶN` theo quy tắc có trước.
- Chứng minh đã khôi phục **cả artifact lẫn cấu hình**, không chỉ thay nhãn phiên bản.

## Phạm vi bài học

Hiện đại hóa dự án Python không kết thúc ở việc thay thư viện, tổ chức lại mã hay tạo được gói cài đặt. Người phụ trách phát hành còn phải trả lời được: bản nào đang được đánh giá, tín hiệu nào buộc dừng, và trạng thái nào đủ an toàn để quay về?

Bài này là **diễn tập trên giấy, ngoại tuyến** cho ứng dụng Python hư cấu do nhóm học tập sở hữu. Mọi tỷ lệ phân bổ, yêu cầu, lỗi, bản phát hành và thời gian bên dưới đều là bản ghi tĩnh được tạo cho bài học. “Chuyển”, “dừng”, “rollback” chỉ có nghĩa là chọn trạng thái kế tiếp trong phiếu diễn tập. Không có triển khai, dịch vụ đang chạy, địa chỉ truy cập, tài khoản, công cụ cần chạy, kiểm thử thực thi hay thay đổi hạ tầng. Không cần tạo lưu lượng, gửi yêu cầu hoặc khảo sát một hệ thống nào.

Kiến thức đầu vào: hiểu ứng dụng Python có phụ thuộc và môi trường chạy; đọc được bảng số liệu; biết phần trăm và ý nghĩa sơ bộ của phân vị p95. Không đòi hỏi kinh nghiệm vận hành cụm máy chủ.

## 1. Mô hình tư duy: đánh giá một trạng thái phát hành

### 1.1. Canary khác với “cập nhật lần lượt”

Canary là đánh giá một thay đổi trong phạm vi nhỏ trước khi mở rộng. Nhóm nhận thay đổi là nhóm mới; nhóm vẫn dùng bản ổn định là đối chứng. Cập nhật lần lượt chỉ mô tả cách thay phiên bản theo đợt, chưa đảm bảo có phép so sánh hay điều kiện dừng. Tài liệu SRE của Google nhấn mạnh việc tách số liệu hai nhóm và lưu ý rằng cả hai có thể cùng bị ảnh hưởng bởi tài nguyên dùng chung. Vì vậy, cần cả giới hạn tuyệt đối lẫn so sánh đối chứng. [Nguồn: Google SRE, Canarying Releases](https://sre.google/workbook/canarying-releases/).

Trong diễn tập, tỷ lệ 5% là tỷ lệ **yêu cầu hợp lệ được phân vào nhóm mới**, không phải 5% số máy hay 5% số tài khoản. Đây là phân bổ đã cho trong dữ liệu, không phải yêu cầu thực hiện phân luồng.

### 1.2. Đơn vị rollback là một cặp có định danh

Ta dùng ký hiệu:

```text
Bản phát hành B = (artifact A, cấu hình hiệu lực C)
Điều kiện kèm theo = hợp đồng dữ liệu, môi trường chạy, cách đọc kết quả
```

- **Artifact**: vật phẩm đã được định danh cố định, kèm thông tin đủ để biết mã, phụ thuộc và môi trường nào tạo nên nó.
- **Cấu hình hiệu lực**: toàn bộ thiết lập ứng dụng thực sự sử dụng, sau khi tính các giá trị mặc định và nguồn ghi đè. Nó không đồng nghĩa với một tệp cấu hình đã được lưu.
- **Cặp được chấp nhận**: artifact và cấu hình đã có hồ sơ tương thích cùng nhau.

Một wheel là định dạng phân phối gói Python; riêng tên wheel không mô tả toàn bộ môi trường chạy ứng dụng. Hồ sơ của bài học vì thế ghi thêm tập phụ thuộc và ảnh chụp môi trường. [Nguồn: PyPA, Wheel distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/).

Quay về commit cũ nhưng cài lại phụ thuộc từ trạng thái mới không nhất thiết tạo ra artifact cũ. Tương tự, đổi artifact nhưng để nguyên biến môi trường mới chưa phải quay về cặp ổn định.

## 2. Hồ sơ ứng dụng và hai cặp phát hành hư cấu

Ứng dụng **DanhMucSach** cung cấp API chỉ đọc để xem danh mục sách nội bộ. Một tiến trình Python phục vụ yêu cầu theo mô hình ASGI. Dữ liệu bài tập là ảnh chụp danh mục, không chứa thông tin cá nhân. Trong phiên diễn tập không có tác vụ nền, không có thao tác ghi, không thay đổi lược đồ và không thay đổi dịch vụ phụ thuộc.

Đợt hiện đại hóa thay thư viện đọc danh mục và cách phân tích phản hồi, đồng thời thay nhóm thiết lập liên quan. Đây là một thay đổi ghép cặp; bảng số liệu không đủ để tách riêng tác động của mã với cấu hình.

### 2.1. Sổ phát hành đã cho

| Thành phần | Cặp ổn định `B017` | Cặp ứng viên `B018` |
|---|---|---|
| Artifact | `A017` | `A018` |
| Gói ứng dụng trong hồ sơ | `danhmucsach-2.3.2-py3-none-any.whl` | `danhmucsach-2.4.0-py3-none-any.whl` |
| Ảnh chụp tập phụ thuộc | `L017` | `L018` |
| Ảnh chụp môi trường Python | `PY312-TRAINING-R1` | `PY312-TRAINING-R1` |
| Cấu hình hiệu lực | `C017` | `C018` |
| Phiên bản hợp đồng cấu hình | `catalog-config-1` | `catalog-config-2` |
| Thời hạn đọc danh mục phụ thuộc | 1.200 ms | 350 ms |
| Số lần thử lại tối đa | 1 | 0 |
| Chế độ phân tích | `legacy` | `strict` |
| Hợp đồng dữ liệu đọc | `D7` | `D7` |
| Biên bản tương thích | Đã có cho `A017+C017+D7` | Đã có cho `A018+C018+D7` |

Các tên `A017`, `L017`, `PY312-TRAINING-R1` là mã tra cứu **trong hồ sơ hư cấu**, không phải hash mật mã hay bằng chứng đã kiểm tra tệp thật. Hai tên wheel chỉ minh họa thông tin gói được ghi trong sổ, không phải tệp được cung cấp để cài đặt.

### 2.2. Ma trận được phép chọn trong diễn tập

| Artifact | Cấu hình | Kết luận từ hồ sơ |
|---|---|---|
| `A017` | `C017` | Cặp ổn định, có thể chọn làm đích rollback trên `D7` |
| `A018` | `C018` | Cặp ứng viên đang được đánh giá |
| `A017` | `C018` | Chưa được chấp nhận; hợp đồng cấu hình không khớp |
| `A018` | `C017` | Chưa được chấp nhận; không dùng làm cách chữa tạm |

Không suy luận “cấu hình cũ chắc dùng được cho mã mới”. Không tự gán nhãn ổn định cho một tổ hợp chưa có hồ sơ.

### 2.3. Vì sao hồ sơ dữ liệu quan trọng?

Giả định rõ của tình huống này là `D7` còn nguyên và cả hai cặp đọc được nó. Vì không có thao tác ghi, rollback ứng dụng không phải khôi phục dữ liệu. Điều kiện ấy làm bài tập có đích quay về xác định.

Nếu một tình huống khác đã xóa cột, thay ý nghĩa dữ liệu hoặc tạo dữ liệu mà bản cũ không đọc được, không được áp dụng máy móc quyết định ở đây. Hãy đánh dấu `BỊ_CHẶN` cho phương án quay về cặp cũ nếu thiếu bằng chứng tương thích. Rollback artifact không tự đảo ngược giao dịch, thông điệp đã phát hay tác dụng phụ bên ngoài.

## 3. Hợp đồng quan sát: đếm điều gì và tách theo đâu?

### 3.1. Đơn vị quan sát của bài tập

Mỗi hàng số liệu bao phủ một cửa sổ **5 phút giả lập đã đóng**, không chồng lấn. Cửa sổ ở ranh giới thay giai đoạn hoặc đổi cặp được loại khỏi đánh giá; các hàng được cung cấp đều nằm trọn trong trạng thái tương ứng.

Một yêu cầu hợp lệ ở đây là một lần gọi API danh mục theo hợp đồng của bài. Kết quả cuối cùng được ghi đúng một lần:

- `N`: tổng yêu cầu hợp lệ đã được ghi nhận kết quả cuối cùng.
- `E`: số yêu cầu trong `N` kết thúc thất bại, gồm lỗi máy chủ, hết thời hạn hoặc lỗi nội bộ khiến không hoàn thành câu trả lời.
- `Q`: số phản hồi thành công về giao thức nhưng sai nội dung danh mục so với ảnh chụp kỳ vọng.
- `P95`: thời gian p95, tính bằng mili giây trên toàn bộ `N`, gồm cả yêu cầu thất bại.

Các nhóm trong `E` không chồng lấn; nếu một yêu cầu có nhiều exception, chỉ phân loại theo nguyên nhân kết thúc đã quy ước. `Q` là tín hiệu đúng/sai riêng, không được che đi bằng tỷ lệ mã phản hồi thành công.

Trong bảng chính, nguồn dữ liệu tĩnh xác nhận đã ghi nhận đầy đủ kết quả, không còn yêu cầu treo. Nếu thiếu kết quả cuối cùng, mẫu số không còn đủ tin cậy và phải áp dụng quy tắc `GIỮ`, không tự xem phần thiếu là thành công.

### 3.2. Nhãn tối thiểu để giải thích kết quả

| Nhãn/thuộc tính | Mục đích trong hồ sơ |
|---|---|
| `window_id`, `stage_id` | Không trộn hai cửa sổ hoặc hai giai đoạn |
| `cohort` | Phân biệt `candidate`, `control`, `restored` |
| `release_pair`, `artifact_id`, `config_id` | Biết cặp được khai báo và các thành phần hiệu lực |
| `route_class` | Tách hai nhóm chức năng `list` và `detail` |
| `outcome`, `error_class` | Đếm kết quả cuối cùng và nhóm lỗi |
| `duration_ms` | Phân tích độ trễ bằng cùng một đơn vị |

Nhãn hiệu lực phải phản ánh **tiến trình đã xử lý yêu cầu**, không chỉ phản ánh trạng thái dự định trong sổ. Cùng nhãn `B017` nhưng artifact thực tế là `A018` là một sai lệch cần dừng, không phải lỗi trang trí trên biểu đồ.

Hai nhóm có cùng tỷ trọng `list/detail = 70/30` trong mọi cửa sổ chính. Ảnh chụp danh mục, miền dữ liệu và quy tắc tính độ trễ giống nhau. Đây là giả định để so sánh có ý nghĩa trong bài, không phải bằng chứng rằng mẫu nhỏ đã đại diện cho mọi hành vi có thể có.

### 3.3. Log hỗ trợ điều tra, không thay mẫu số của tỷ lệ lỗi

Trong Python, `logging` hỗ trợ thuộc tính ngữ cảnh qua `extra`; tên thuộc tính bổ sung không được trùng thuộc tính có sẵn của `LogRecord`. `Logger.exception()` ghi kèm thông tin exception và dành cho nhánh đang xử lý exception. Gắn handler ở nhiều cấp trong cây logger còn có thể làm một bản ghi xuất hiện nhiều lần. Vì vậy, số dòng ERROR không tự động bằng số yêu cầu lỗi. [Nguồn: Python 3.12, logging](https://docs.python.org/3.12/library/logging.html).

Ví dụ **bản ghi tĩnh đã lược bỏ chi tiết nhạy cảm**, không phải mã cần chạy:

```text
window_id=W4
cohort=candidate
release_pair=B018
artifact_id=A018
config_id=C018
route_class=detail
event=request_finished
outcome=failed
error_class=CatalogReadTimeout
duration_ms=351
request_ref=fictional-0042
```

`request_ref` chỉ phục vụ liên kết các bản ghi hư cấu; không dùng nó làm nhãn tổng hợp có số lượng giá trị tăng theo từng yêu cầu. Hồ sơ không chứa token, chuỗi kết nối, nội dung người dùng hay stack trace thật. Một ví dụ lỗi chỉ giúp hình thành giả thuyết, không chứng minh đó là toàn bộ nguyên nhân.

## 4. Công thức và những phép so sánh dễ nhầm

Với mỗi cửa sổ có số liệu hợp lệ:

```text
e_mới (%)       = 100 × E_mới / N_mới
e_đối_chứng (%) = 100 × E_đối_chứng / N_đối_chứng
Δe (điểm %)     = e_mới − e_đối_chứng
r95             = P95_mới / P95_đối_chứng
```

Ví dụ: 6 lỗi trên 1.000 yêu cầu là `0,6%`. Đối chứng `0,4%` thì chênh lệch bằng `0,2 điểm phần trăm`, không phải `0,2% tương đối`. Mức tăng tương đối là `(0,6−0,4)/0,4 = 50%`, một đại lượng khác và không được dùng thay `Δe` trong bài.

Các quy tắc tính:

1. Nếu `N = 0`, tỷ lệ lỗi là **không xác định**, không phải 0%.
2. Không lấy trung bình không trọng số của các tỷ lệ có mẫu số khác nhau. Khi cần gộp, cộng lỗi rồi chia tổng yêu cầu.
3. Không gộp nhóm mới với đối chứng để quyết định sức khỏe của riêng nhóm mới.
4. Không cộng hay lấy trung bình các p95 để tạo p95 chung. Bảng đã cung cấp p95 từ phân bố gộp của đúng nhóm và cửa sổ; không suy ngược được p95 chung chỉ từ các p95 thành phần. Tài liệu Prometheus cũng phân biệt phân bố có thể tổng hợp với các quantile đã tính sẵn không thể tổng hợp theo cách đó. [Nguồn: Prometheus, Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
5. Nếu p95 đối chứng bằng 0 hoặc thiếu, không tính tỷ số. Đánh dấu dữ liệu không hợp lệ và `GIỮ`.

## 5. Chốt ngưỡng trước khi đọc kết quả

**Toàn bộ con số ở phần này là chính sách riêng của tình huống học tập**, không phải ngưỡng tiêu chuẩn cho ứng dụng Python, quy định của ASGI hay khuyến nghị định lượng từ các nguồn tham khảo.

### 5.1. Điều kiện tiền kiểm trên hồ sơ

Chỉ mở phiếu giai đoạn đầu khi tất cả điều kiện sau có bằng chứng tĩnh:

- Cặp đích rollback là `B017 = A017+C017`; có biên bản đọc được `D7`.
- Hồ sơ phân biệt được artifact, cấu hình **hiệu lực**, tập phụ thuộc và môi trường chạy.
- Bảng số liệu có nhãn nhóm và quy tắc đếm thống nhất.
- Người điều phối, người tính số và người đối chiếu quyết định đã được phân vai trong buổi học. Có thể một người làm lần lượt ba vai trên giấy.
- Không có thay đổi dữ liệu hoặc tác vụ ghi đang chờ trong tình huống.

Thiếu điều kiện tiền kiểm thì `BỊ_CHẶN`; không dùng việc bắt đầu giai đoạn nhỏ để thay cho hồ sơ còn thiếu.

### 5.2. Bảng ngưỡng quyết định

| Mã | Điều kiện trên dữ liệu tĩnh | Kết quả |
|---|---|---|
| D1 | `Q ≥ 1` phản hồi sai nội dung, hoặc `M ≥ 1` yêu cầu mang cặp hiệu lực không được phép | `DỪNG_ROLLBACK` ngay khi bản ghi ấy được cung cấp, không chờ đủ mẫu |
| D2 | Cửa sổ đủ mẫu và `e_mới ≥ 1,5%` | `DỪNG_ROLLBACK` |
| D3 | Cửa sổ đủ mẫu và `Δe ≥ 0,75 điểm phần trăm` | `DỪNG_ROLLBACK` |
| D4 | Cửa sổ đủ mẫu và `P95_mới ≥ 450 ms` hoặc `r95 ≥ 1,5` | `DỪNG_ROLLBACK` |
| D5 | Trong giai đoạn có đối chứng: `e_đối_chứng ≥ 1,5%` hoặc `P95_đối_chứng ≥ 450 ms` | `DỪNG_ROLLBACK` để hủy lần mở rộng, đồng thời ghi “chưa quy nguyên nhân cho ứng viên” |
| H1 | `N_mới < 1.000` hoặc `N_đối_chứng < 1.000` trong cửa sổ cần đối chứng | `GIỮ` |
| H2 | Thiếu kết quả cuối cùng; nhãn bắt buộc không đầy đủ 100%; khoảng trống quan sát từ 60 giây trở lên; hoặc p95 không hợp lệ | `GIỮ` |
| H3 | Hai cửa sổ liên tiếp trong cùng giai đoạn đều `GIỮ` do H1/H2 | Hủy diễn tập rollout; chọn `DỪNG_ROLLBACK` nếu đích còn được xác nhận, nếu không thì `BỊ_CHẶN` |

`M` là số yêu cầu có cặp artifact/cấu hình hiệu lực nằm ngoài ma trận cho phép của giai đoạn. Một cặp hiệu lực đã xác định là sai thuộc D1; thiếu nhãn để xác định cặp thuộc H2. Không đánh đồng hai trường hợp.

“Đủ mẫu” trong D2–D5 nghĩa là hai nhóm đều có ít nhất 1.000 yêu cầu và số liệu cửa sổ đầy đủ, hợp lệ. D1 vẫn có ưu tiên khi mẫu nhỏ hoặc thiếu một phần số liệu. Khi dữ liệu không hợp lệ, không dùng các phép tính còn lại để cấp quyền mở rộng. D5 là lựa chọn bảo thủ của buổi diễn tập: ngừng thay đổi khi đối chứng cũng xấu, không kết luận rằng rollback sẽ chữa được nguyên nhân dùng chung.

Tất cả dấu `≥` đều bao gồm giá trị bằng ngưỡng. Tỷ lệ lỗi đúng `1,5%` đã là dừng; chưa cần lớn hơn. Không làm tròn trước khi so ngưỡng. Các cửa sổ chính đều đủ mẫu, đầy đủ nhãn, không có khoảng trống, `Q=0` và `M=0`, trừ khi đề của một ca độc lập nói khác.

### 5.3. Thứ tự ra quyết định

Sơ đồ sau là luồng xét **phiếu ngoại tuyến**, không phải quy trình thực thi hạ tầng. D1 được ưu tiên trước các cổng cần đủ mẫu; các bộ đếm đều lấy từ cửa sổ đã đóng.

```mermaid
flowchart TD
    A["Đọc hồ sơ và bản ghi tĩnh"] --> B{"Tiền kiểm đầy đủ?"}
    B -->|"Không"| C["BỊ_CHẶN"]
    B -->|"Có"| D{"Xác nhận Q hoặc M từ 1 trở lên?"}
    D -->|"Có: D1"| E["Dừng mở rộng trên phiếu"]
    D -->|"Không"| F{"Dữ liệu hợp lệ và đủ mẫu?"}
    F -->|"Không"| G["GIỮ; xóa chuỗi đạt"]
    G --> H{"Hai cửa sổ GIỮ liên tiếp?"}
    H -->|"Chưa"| I["Đọc cửa sổ tĩnh kế tiếp"]
    H -->|"Đủ: H3"| E
    F -->|"Có"| J{"Chạm cổng dừng áp dụng?"}
    J -->|"Có"| E
    J -->|"Không"| K["Ghi thêm một cửa sổ đạt"]
    K --> L{"Đủ chuỗi đạt của giai đoạn?"}
    L -->|"Chưa"| I
    L -->|"Đủ"| N["Chọn giai đoạn kế hoặc đóng S4"]
    E --> O{"Đích B017 còn được xác nhận?"}
    O -->|"Không"| C
    O -->|"Có"| P["Chọn A017+C017; xét hồ sơ phục hồi"]
    P --> R{"Hai cửa sổ phục hồi cùng đạt?"}
    R -->|"Có"| S["Xác nhận phục hồi trong diễn tập"]
    R -->|"Không"| T["Chưa xác nhận phục hồi"]
```

```text
Tiền kiểm thiếu                            → BỊ_CHẶN
D1 được xác nhận                           → DỪNG_ROLLBACK
Dữ liệu thiếu/mẫu chưa đủ                  → GIỮ, tăng số cửa sổ GIỮ liên tiếp
Hai cửa sổ GIỮ liên tiếp                   → hủy theo H3
Dữ liệu hợp lệ, chạm D2/D3/D4/D5            → DỪNG_ROLLBACK
Không điều kiện nào ở trên                 → một cửa sổ đạt
Đủ số cửa sổ đạt liên tiếp của giai đoạn    → TIẾP_TỤC sang giai đoạn kế
```

Một cửa sổ `GIỮ` làm số cửa sổ đạt liên tiếp trở về 0. Một cửa sổ đạt cũng xóa chuỗi `GIỮ` liên tiếp. Sau khi chọn `DỪNG_ROLLBACK`, không đọc một hàng “đẹp hơn” để tự đảo quyết định cho cùng lần phát hành. Chưa rõ nguyên nhân không phải lý do trì hoãn điều kiện dừng đã thống nhất.

## 6. Lộ trình rollout trên phiếu diễn tập

| Giai đoạn | Nhóm mới `B018` | Đối chứng `B017` | Điều kiện được chọn trạng thái tiếp theo |
|---|---:|---:|---|
| S0: tiền kiểm | 0% | 100% | Hồ sơ đủ, bản ghi nền cho thấy trạng thái ổn định |
| S1 | 5% | 95% | Hai cửa sổ 5 phút liên tiếp đạt mọi cổng áp dụng |
| S2 | 25% | 75% | Hai cửa sổ 5 phút liên tiếp đạt mọi cổng áp dụng |
| S3 | 50% | 50% | Hai cửa sổ 5 phút liên tiếp đạt mọi cổng áp dụng |
| S4 | 100% | Không còn | Ba cửa sổ 5 phút liên tiếp đạt cổng tuyệt đối và đúng cặp |

Ở S1–S3, mỗi nhóm cần ít nhất 1.000 yêu cầu **trong từng cửa sổ**, không cộng hai cửa sổ thiếu mẫu để giả thành hai cửa sổ đủ mẫu. Hai cửa sổ đạt là tối thiểu 10 phút giả lập, không phải bằng chứng đã thấy mọi loại lỗi.

Ở S4 không còn đối chứng đồng thời. D2 và phần tuyệt đối `P95_mới ≥ 450 ms` của D4 vẫn áp dụng; không tính D3, tỷ số `r95` hay D5. H1 đổi thành chỉ yêu cầu `N_mới ≥ 1.000`. D1, H2, H3 giữ nguyên. Điều kiện đóng rollout là ba cửa sổ đạt liên tiếp, tương đương tối thiểu 15 phút giả lập. Không gọi số liệu lịch sử trước rollout là “đối chứng đồng thời”.

Lộ trình là **cây quyết định**, không phải danh sách phải đi hết. Nếu S2 bị dừng thì S3 và S4 chưa diễn ra. Các phần trăm là kế hoạch phân bổ yêu cầu đã quy ước; mức quan sát tối thiểu mới quyết định một cửa sổ có thể dùng để xét tăng hay không.

## 7. Bộ dữ liệu chính và đề diễn tập

### 7.1. Ảnh chụp nền S0

| Bản ghi | Cặp | N | E | p95 | Q | M | Độ đầy đủ |
|---|---|---:|---:|---:|---:|---:|---|
| P0, 5 phút nền | `B017` | 20.000 | 80 | 260 ms | 0 | 0 | 100%, không khoảng trống |

P0 chỉ mô tả nền trước thay đổi: `80/20.000 = 0,4%`. Nó không thay thế các hàng đối chứng đồng thời trong W1–W4.

### 7.2. Các cửa sổ rollout đã đóng

Trong W1–W4, nhóm mới dùng đúng `A018+C018`, đối chứng dùng đúng `A017+C017`. Mỗi hàng có tổng 20.000 yêu cầu, tỷ lệ `list/detail` của mỗi nhóm là 70/30.

| Cửa sổ | Giai đoạn | N mới | E mới | p95 mới | N đối chứng | E đối chứng | p95 đối chứng |
|---|---|---:|---:|---:|---:|---:|---:|
| W1 | S1, 5% | 1.000 | 5 | 300 ms | 19.000 | 76 | 260 ms |
| W2 | S1, 5% | 1.000 | 6 | 310 ms | 19.000 | 76 | 265 ms |
| W3 | S2, 25% | 5.000 | 40 | 350 ms | 15.000 | 60 | 270 ms |
| W4 | S2, 25% | 5.000 | 100 | 470 ms | 15.000 | 60 | 270 ms |

Mỗi cửa sổ W1–W4 có `Q=0`, `M=0`, độ đầy đủ 100%, khoảng trống quan sát 0 giây và không có yêu cầu chưa kết thúc. W1–W4 nối tiếp nhau; chỉ chuyển S1 sang S2 nếu hai cửa sổ S1 được phép đạt theo chính sách.

### 7.3. Thẻ phân loại lỗi W4

100 yêu cầu thất bại của nhóm mới đã được phân loại cuối cùng, không đếm trùng:

| Nhóm lỗi | Số yêu cầu |
|---|---:|
| `CatalogReadTimeout` | 70 |
| `CatalogParseError` | 20 |
| `UnhandledApplicationError` | 10 |
| Tổng E mới | 100 |

Thẻ này không nêu quan hệ nhân quả đã xác nhận. Nó cho phép viết giả thuyết điều tra: thời hạn đọc ngắn hơn có liên quan hay chế độ phân tích mới không chấp nhận một số phản hồi? Không biến giả thuyết đó thành lý do sửa ngay cấu hình trong cùng phiên đang dừng.

### 7.4. Việc cần làm trước khi xem lời giải

1. Tính `e_mới`, `e_đối_chứng`, `Δe` và `r95` cho W1–W4.
2. Ghi số cửa sổ đạt liên tiếp sau từng hàng. Hàng nào cho phép tăng giai đoạn? Hàng nào chỉ cho phép ở lại?
3. Chỉ rõ cửa sổ đầu tiên bắt buộc dừng, mã ngưỡng tương ứng và cặp đích rollback.
4. Tính tỷ lệ lỗi toàn dịch vụ ở W4. Giải thích vì sao con số đó có thể che tín hiệu nhóm mới.
5. Viết phiếu rollback trên giấy: trạng thái trước, trạng thái được chọn, hồ sơ cần xác nhận và điều kiện còn ngăn đóng sự cố.

Không tự thêm W5 ở tỷ lệ 50%. Các bản ghi W5–W6 dưới đây thuộc **nhánh phục hồi** nếu người học đã quyết định dừng đúng lúc.

## 8. Rollback đồng thời artifact và cấu hình: điều kiện nghiệm thu

### 8.1. Phiếu chuyển trạng thái, không phải lệnh vận hành

```text
Trước quyết định: 25% yêu cầu → A018+C018; 75% → A017+C017
Đích được chọn:  100% yêu cầu → A017+C017
Hợp đồng dữ liệu giữ nguyên: D7
Ứng viên B018: bị loại khỏi đường đi được chấp nhận trong phiếu
Trạng thái rollout: hủy, không chuyển tiếp S3/S4
```

Ý nghĩa “đồng thời” là **cùng một đích trạng thái được kiểm chứng cho cả cặp**. Nó không khẳng định mọi tiến trình có thể đổi hai thành phần trong cùng một thời điểm vật lý. Trong hồ sơ, khoảng chuyển tiếp không được tính là cửa sổ phục hồi hoàn chỉnh. Nếu còn cặp hỗn hợp hoặc chưa biết cấu hình hiệu lực, chưa thể công nhận đã khôi phục.

Một phiếu hoàn chỉnh cần có:

| Bằng chứng | Điều cần thấy trong hồ sơ hư cấu |
|---|---|
| Định danh artifact | Tất cả bản ghi phục hồi ghi `A017`, tập phụ thuộc `L017`, môi trường `PY312-TRAINING-R1` |
| Định danh cấu hình | Tất cả bản ghi phục hồi ghi `C017`, hợp đồng `catalog-config-1` |
| Cấu hình hiệu lực | Thời hạn 1.200 ms, thử lại tối đa 1, chế độ `legacy`; không còn ghi đè thuộc C018 |
| Tương thích dữ liệu | Vẫn là `D7`, có biên bản tương thích của cặp cũ |
| Phạm vi | Không còn yêu cầu được xử lý bởi `A018` hoặc `C018` trong cửa sổ phục hồi |
| Kết quả người dùng | Tỷ lệ lỗi, độ trễ và nội dung phục hồi theo tiêu chí bên dưới |

Ảnh chụp một trang “phiên bản 2.3.2” không thay thế được các dòng bằng chứng này. Đặc biệt, cấu hình chỉ được đọc khi tiến trình khởi tạo có thể khác với một tệp cấu hình vừa đổi tên. Trong bài, chỉ tin các trường hiệu lực được ghi trong thẻ phục hồi.

### 8.2. Tiêu chí đóng phục hồi của tình huống

Khôi phục được chấp nhận khi **hai cửa sổ phục hồi 5 phút liên tiếp**, nằm hoàn toàn sau chuyển trạng thái, cùng đạt:

- `N ≥ 1.000`, dữ liệu đầy đủ 100%, khoảng trống 0 giây.
- `100%` kết quả mang đúng `A017+C017`; `0` yêu cầu còn dùng `A018` hoặc `C018`.
- `Q=0`, `M=0`, không còn yêu cầu chưa kết thúc trong hồ sơ cửa sổ.
- Tỷ lệ lỗi `e ≤ 0,6%` và `p95 ≤ 320 ms`.
- Thẻ hiệu lực xác nhận môi trường, phụ thuộc, cấu hình và `D7` đúng đích.

Mốc phục hồi riêng này nghiêm hơn cổng dừng; “không còn vượt 1,5%” chưa đủ để gọi là trở lại nền. Dấu `≤` ở tiêu chí phục hồi chấp nhận bằng ngưỡng. Nếu thiếu một điều kiện, giữ trạng thái **chưa xác nhận phục hồi**. Không tự phục hồi dữ liệu, không nâng lại ứng viên và không tuyên bố nguyên nhân đã được sửa.

### 8.3. Bản ghi tĩnh của nhánh phục hồi

Thẻ hiệu lực `RC017` áp dụng cho toàn bộ W5–W6:

```text
artifact_id=A017; dependency_snapshot=L017
runtime_snapshot=PY312-TRAINING-R1
config_id=C017; config_contract=catalog-config-1
effective_read_timeout_ms=1200; effective_retry_max=1
effective_parser_mode=legacy
data_contract=D7
coverage=100%; observation_gap_seconds=0; unfinished_requests=0
Q=0; M=0; requests_with_A018_or_C018=0
```

| Cửa sổ | Nhóm | N | E | p95 | Tỷ lệ cặp `A017+C017` |
|---|---|---:|---:|---:|---:|
| W5 | `restored`, toàn bộ yêu cầu | 20.000 | 88 | 275 ms | 100% |
| W6 | `restored`, toàn bộ yêu cầu | 20.000 | 82 | 268 ms | 100% |

Ở đây không có đối chứng đồng thời nữa. So với tiêu chí phục hồi và ảnh chụp nền theo đúng vai trò của chúng; không tạo một cột đối chứng giả từ P0.

## 9. Sản phẩm mẫu: hồ sơ quyết định đầu-cuối

**Đầu vào:** sổ cặp B017/B018, hợp đồng D7, các ngưỡng D1–D5/H1–H3, bảng W1–W4 và thẻ RC017/W5–W6 ở trên. **Đầu ra:** bảng tính cổng, quyết định dừng và biên bản phục hồi hoàn chỉnh ở mục 9.4; tất cả chỉ là sản phẩm trên giấy.

<details>
<summary>Xem sản phẩm mẫu và đáp án đủ 5 yêu cầu ở mục 7.4</summary>

### 9.1. Kết quả tính các cổng

| Cửa sổ | e mới | e đối chứng | Δe, điểm phần trăm | r95, xấp xỉ | Quyết định |
|---|---:|---:|---:|---:|---|
| W1 | 0,5% | 0,4% | 0,1 | 1,154 | Đạt 1/2 cửa sổ S1; chưa tăng |
| W2 | 0,6% | 0,4% | 0,2 | 1,170 | Đạt 2/2 S1; được chọn S2 |
| W3 | 0,8% | 0,4% | 0,4 | 1,296 | Đạt 1/2 S2; chưa tăng |
| W4 | 2,0% | 0,4% | 1,6 | 1,741 | Dừng theo D2, D3, D4 |

Ví dụ W4:

```text
e_mới = 100 × 100 / 5.000 = 2,0%
e_đối_chứng = 100 × 60 / 15.000 = 0,4%
Δe = 2,0 − 0,4 = 1,6 điểm phần trăm
r95 = 470 / 270 ≈ 1,741
```

W4 vi phạm cả giới hạn lỗi tuyệt đối, chênh lệch lỗi, độ trễ tuyệt đối và tỷ số p95. Chỉ một cổng dừng hợp lệ đã đủ; không phải đợi tất cả cùng đỏ. Đối chứng vẫn dưới ngưỡng tuyệt đối, nên D5 không kích hoạt trong nhánh chính.

Sau W4, S2 không có hai cửa sổ đạt liên tiếp. S3 và S4 không diễn ra. Đích rollback là `B017`, tức `A017+C017`, không phải `A017+C018`.

### 9.2. Vì sao nhìn tỷ lệ lỗi toàn dịch vụ sẽ bỏ sót?

```text
E_toàn_dịch_vụ = 100 + 60 = 160
N_toàn_dịch_vụ = 5.000 + 15.000 = 20.000
e_toàn_dịch_vụ = 100 × 160 / 20.000 = 0,8%
```

`0,8%` vẫn thấp hơn ngưỡng tuyệt đối `1,5%`, trong khi nhóm mới đã lỗi `2,0%`. Đối chứng lớn làm loãng kết quả của nhóm mới. Trung bình đơn giản `(2,0% + 0,4%)/2 = 1,2%` cũng sai với tỷ trọng 25/75. Không dùng cả hai phép nhìn ấy để thay cổng riêng của ứng viên.

### 9.3. Kiểm chứng phục hồi

- W5: `100 × 88/20.000 = 0,44%`; `275 ms ≤ 320 ms`.
- W6: `100 × 82/20.000 = 0,41%`; `268 ms ≤ 320 ms`.
- Cả hai đều dưới hoặc bằng `0,6%`; thẻ RC017 đáp ứng các điều kiện còn lại.

Có thể đóng **nhánh phục hồi trong diễn tập** sau W6. Kết luận đúng là “đã trở lại cặp được chấp nhận và đạt tiêu chí phục hồi trong các bản ghi tĩnh”. Không phải “ứng viên đã được sửa”, “không còn lỗi tiềm ẩn” hay “một hệ thống thật đã phục hồi”.

### 9.4. Một mẫu biên bản hoàn chỉnh

```text
Phiên: DanhMucSach, tabletop ngoại tuyến
Lần đánh giá: B018 = A018+C018, dữ liệu D7
Điểm dừng: W4 tại S2, sau khi cửa sổ 5 phút đóng
Lý do: e=2,0% >=1,5%; Δe=1,6 điểm % >=0,75;
       p95=470 ms >=450 ms; r95≈1,741 >=1,5
Phạm vi lúc dừng: 25% yêu cầu ở nhóm mới
Quyết định: hủy rollout; chọn B017=A017+C017 làm đích phục hồi
Bằng chứng cặp: RC017, không còn A018/C018, dữ liệu vẫn D7
Bằng chứng kết quả: W5 0,44%/275 ms; W6 0,41%/268 ms
Kết quả: phục hồi được xác nhận trong diễn tập; không đánh giá S3/S4
Chưa xác nhận: nguyên nhân gốc; mức đại diện ngoài bộ dữ liệu đã cho
Việc sau diễn tập: ghi giả thuyết về timeout/parser cho lần phân tích riêng
```


### 9.5. Đối chiếu từng yêu cầu của đề diễn tập chính

1. **Yêu cầu 1:** Bảng 9.1 ghi đủ bốn đại lượng của W1–W4; dùng mẫu số từng nhóm vì mỗi nhóm có quy mô khác nhau.
2. **Yêu cầu 2:** Chuỗi đạt sau W1 là 1 ở S1; sau W2 là 2 và được chọn S2; sau W3 là 1 ở S2; W4 bị dừng, không có chuỗi đạt để tăng tiếp. Không mang chuỗi của S1 sang S2.
3. **Yêu cầu 3:** W4 là cửa sổ đầu tiên bắt buộc dừng theo D2, D3 và D4. Đích B017 là cả A017+C017, vì hai cặp chéo chưa được chấp nhận.
4. **Yêu cầu 4:** Tỷ lệ toàn dịch vụ là 0,8% như mục 9.2; đối chứng chiếm 75% làm loãng tỷ lệ 2,0% của ứng viên. Vì thế không thay cổng nhóm mới bằng số gộp.
5. **Yêu cầu 5:** Biên bản 9.4 chốt trạng thái trước, đích và bằng chứng RC017/W5–W6. Sau W5 vẫn chưa được đóng vì mới có một cửa sổ phục hồi; sau W6 mới đủ hai cửa sổ, không có nghĩa đã sửa nguyên nhân gốc.

### 9.6. Phân tích lựa chọn thiết kế và nhánh ngoại lệ

- **Tách định danh cặp khỏi tên gói:** Ghi A, C, L và môi trường giúp phân biệt “cùng tên phiên bản” với trạng thái thực sự tương thích. Chỉ tên wheel không chứng minh cấu hình hiệu lực đã quay về.
- **Tách đo lường theo nhóm và cửa sổ:** Cổng tuyệt đối bảo vệ mức chất lượng, còn chênh lệch với đối chứng cho biết ứng viên khác nền ra sao. Chuỗi cửa sổ ngăn một hàng thuận lợi duy nhất cấp quyền tăng giai đoạn.
- **Tách dừng khỏi nghiệm thu phục hồi:** W4 buộc dừng khi chạm bất kỳ cổng nào; RC017 và hai cửa sổ W5–W6 mới đủ đóng nhánh phục hồi. Thiết kế này không đồng nhất việc chọn đích với bằng chứng đã đạt đích.
- **Ngoại lệ tương thích:** Nếu hồ sơ D7 không còn xác nhận A017 đọc được dữ liệu, như ca F dưới đây, vẫn dừng mở rộng nhưng ghi phương án phục hồi `BỊ_CHẶN`. Không điền “thành công”, không tự bổ sung thao tác khôi phục dữ liệu hay thử một cặp chéo.

</details>

## Bài thực hành

Các thẻ quyết định độc lập sau giúp tránh học thuộc nhánh chính. Thứ tự đi từ đọc điều kiện cơ bản đến tổng hợp bằng chứng và xử lý phương án phục hồi bị chặn.

Những ca sau **độc lập**, không nối vào W1–W6 và không cộng dồn số liệu. Chỉ chọn quyết định trên giấy theo quy tắc của bài.

| Bài | Dữ kiện đủ để xét | Câu hỏi |
|---|---|---|
| 1 (A): mẫu nhỏ | S1; mới `N=300, E=0, p95=250 ms`; đối chứng `N=5.700, E=23, p95=245 ms`; nhãn đủ, Q=M=0, không khoảng trống | Có được tăng vì “không có lỗi” không? |
| 2 (B): đúng ranh giới | S2; mới `N=2.000, E=30, p95=300 ms`; đối chứng `N=6.000, E=24, p95=260 ms`; dữ liệu đủ, Q=M=0 | Tỷ lệ đúng 1,5% là đạt hay dừng? |
| 3 (C): hai nhóm cùng xấu | S3; mỗi nhóm `N=2.000, E=40, p95=480 ms`; dữ liệu đủ, Q=M=0 | Δe bằng 0 có làm tình huống an toàn không? |
| 4 (D): nhãn đẹp, cặp sai | S2; hồ sơ khai báo B017 nhưng có một bản ghi hiệu lực `A017+C018`; N toàn nhóm 500; chưa có thống kê độ trễ | Có cần chờ đủ 1.000 yêu cầu không? |
| 5 (E): quan sát mất dấu | S1; hai cửa sổ liên tiếp đều không biết cấu hình hiệu lực của 5% yêu cầu; mọi số đo nhìn thấy đều thấp, Q=0, không có bằng chứng M≥1; đích B017 vẫn được xác nhận | Có được xem 95% nhãn hợp lệ là đủ không? |
| 6 (F): quay về bị chặn | Như ca D, nhưng hồ sơ không còn bằng chứng A017 đọc được hợp đồng dữ liệu hiện tại; không có biên bản tương thích khác | Có được ghi “rollback thành công” không? |

**Sản phẩm cần nộp cho mỗi bài:** một dòng phiếu gồm quyết định, mã cổng, phép tính hoặc bằng chứng quyết định, đích cặp nếu chọn rollback và điều còn chưa thể kết luận. Không gộp dữ liệu hay bộ đếm giữa các bài.

<details>
<summary>Đáp án gợi ý 6 bài thực hành độc lập</summary>


1. **Bài 1 (A):** `GIỮ` theo H1. `0/300` không đủ mẫu theo chính sách. Nếu cửa sổ kế tiếp tiếp tục `GIỮ` thì dùng H3.
2. **Bài 2 (B):** `30/2.000 = 1,5%`, dừng theo D2; `Δe=1,5−0,4=1,1 điểm phần trăm` cũng chạm D3.
3. **Bài 3 (C):** Hai nhóm cùng lỗi `2,0%`, p95 `480 ms`. D2, phần tuyệt đối của D4 và D5 buộc dừng; không khẳng định ứng viên là nguyên nhân. Rollback có thể không giải quyết được lỗi dùng chung.
4. **Bài 4 (D):** D1 có ưu tiên dù mẫu nhỏ. Một cặp không được phép đã đủ dừng. Mục tiêu là cặp `A017+C017`, không chỉ sửa chữ B017.
5. **Bài 5 (E):** H2 rồi H3. Hai cửa sổ `GIỮ` liên tiếp làm hủy rollout và chọn cặp B017 theo điều kiện đã cho. Không có bằng chứng M≥1 nên không bịa một lỗi cặp; thiếu bằng chứng tốt cũng không phải bằng chứng an toàn.
6. **Bài 6 (F):** Dừng mở rộng vì D1, nhưng phương án quay về chưa đủ điều kiện, ghi `BỊ_CHẶN` cho phục hồi. Không giả định dữ liệu đã tự quay về và không ghi thành công khi thiếu tương thích.

</details>

## Lỗi thường gặp và cách sửa

Những lỗi tư duy sau cần được phát hiện trong biên bản; mỗi hàng đối chiếu biểu hiện sai, nguyên nhân hoặc hệ quả và cách sửa cụ thể.

| Cách ghi sai | Vì sao sai trong bài | Cách ghi đúng |
|---|---|---|
| “Đã cập nhật xong nên bản mới đạt” | Chưa có kết quả các cổng | Nêu cửa sổ, mẫu số, tỷ lệ và quyết định |
| “W3 xanh nên đi thẳng 50%” | S2 cần hai cửa sổ liên tiếp | Ở lại S2 sau W3 |
| “Mới tăng vài lỗi nên chờ thêm W5” | W4 đã chạm ngưỡng dừng | Hủy nhánh mở rộng ngay khi đọc W4 |
| “Lỗi tổng 0,8% là ổn” | Trộn hai nhóm che lỗi ứng viên | Xét `2,0%` của nhóm mới cùng `Δe` |
| “ERROR tăng 100 dòng tức có 100 yêu cầu lỗi” | Log có thể nhiều dòng, lặp hoặc bị lấy mẫu | Dùng E theo kết quả cuối cùng đã quy ước |
| “Quay về A017, giữ C018 cho tiện” | Tạo tổ hợp chưa được chấp nhận | Chọn và kiểm chứng đủ A017+C017 |
| “Đổi file cấu hình là mọi tiến trình đã dùng C017” | File dự định chưa chắc là thiết lập hiệu lực | Dựa vào thẻ hiệu lực của nhóm phục hồi |
| “Đã thấy lỗi timeout nên chắc C018 là thủ phạm” | Chưa tách tác động mã và cấu hình | Ghi giả thuyết, không tuyên bố nguyên nhân gốc |
| “Mã phản hồi thành công nên bỏ Q” | Có thể trả sai danh mục | D1 áp dụng khi Q≥1 |
| “W5 dưới ngưỡng dừng là đóng được” | Thiếu cửa sổ phục hồi thứ hai và tiêu chí riêng | Đợi đủ W5–W6 và RC017 trên phiếu |

## 10. Liên hệ phạm vi ứng dụng Python

Hạt nhân của bài là định danh trạng thái và ra quyết định có bằng chứng; số đo cụ thể phụ thuộc loại ứng dụng.

- **Dịch vụ WSGI/ASGI:** cần phân biệt phiên bản của từng tiến trình/nhóm yêu cầu. Một tiến trình còn giữ cấu hình cũ và một tiến trình đã dùng cấu hình mới có thể mang cùng tên ứng dụng nhưng không cùng cặp hiệu lực. Trong bài, hợp đồng quan sát đã loại sự mơ hồ này bằng định danh cặp trên bản ghi.
- **Công cụ dòng lệnh:** đơn vị có thể là một lần thực hiện công việc, không phải HTTP request. Không được bê nguyên mã trạng thái HTTP hay phân bổ yêu cầu của bảng này sang một bài CLI khác.
- **Tác vụ nền:** cần biết phiên bản của công việc đã nhận, định dạng thông điệp và tác dụng phụ đã hoàn tất. Một cửa sổ ngắn hơn thời lượng công việc có thể chưa nhìn thấy thất bại cuối cùng. Tình huống DanhMucSach cố ý không có hàng đợi để không bỏ ngỏ trạng thái công việc đang chạy.
- **Ứng dụng có ghi cơ sở dữ liệu:** phải xác nhận bản cũ còn đọc/ghi được dữ liệu mới trước khi chọn nó làm đích. Tên “rollback” không cho phép suy diễn rằng dữ liệu đã trở về thời điểm trước phát hành.

Đây là các giới hạn để đọc kết quả thận trọng, không phải yêu cầu tạo thêm môi trường, thực hiện migration hay diễn tập trên dịch vụ thật.

## Câu hỏi tự kiểm tra

1. Vì sao tên wheel và nhãn B017 chưa đủ chứng minh đã trở lại cặp được chấp nhận?
2. Chênh lệch điểm phần trăm khác mức tăng tương đối ở đâu khi lỗi tăng từ 0,4% lên 0,6%?
3. Vì sao tỷ số p95 gần 1 không đủ chứng minh hai nhóm đang khỏe?
4. Thiếu nhãn cấu hình hiệu lực khác với đã xác nhận một cặp không được phép như thế nào?
5. Vì sao S4 không được dùng ảnh chụp P0 làm đối chứng đồng thời?
6. Sau rollback, vì sao “đã phục hồi” và “đã xác nhận nguyên nhân gốc” là hai kết luận khác nhau?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Wheel chỉ định danh gói, còn B017 có thể là nhãn dự định. Cần đối chiếu artifact, cấu hình hiệu lực, phụ thuộc, môi trường và tương thích D7; nếu không có thể bỏ sót cặp chéo A017+C018.
2. Chênh lệch là `0,6 − 0,4 = 0,2 điểm phần trăm`, còn tăng tương đối là `0,2/0,4 = 50%`. Cổng D3 dùng đại lượng thứ nhất, nên không thay thế bằng con số 50%.
3. Tỷ số có thể bằng 1 khi cả hai p95 đều cao, chẳng hạn 480/480. Vì vậy còn phải xét giới hạn tuyệt đối và D5; so sánh tương đối không thay tiêu chuẩn chất lượng.
4. Thiếu nhãn là chưa biết cặp, dẫn tới GIỮ theo H2 rồi xét H3; cặp đã xác định sai là bằng chứng M≥1, dẫn tới D1 dù mẫu nhỏ. Phân biệt này tránh vừa bịa lỗi vừa bỏ qua lỗi đã có bằng chứng.
5. P0 thuộc thời điểm trước thay đổi, không quan sát đồng thời điều kiện của S4. Khi không còn đối chứng, chỉ áp dụng các cổng tuyệt đối và điều kiện đúng cặp của S4, không tính D3, r95 hay D5.
6. RC017 và W5–W6 chứng minh trạng thái đích cùng kết quả đạt tiêu chí trong dữ liệu tĩnh. Chúng không tách tác động mã với cấu hình hay chứng minh timeout/parser là nguyên nhân, nên không kết luận ứng viên đã được sửa.

</details>

## Checklist nghiệm thu

- [ ] Phiếu chỉ dùng hồ sơ hư cấu và bản ghi tĩnh; không yêu cầu thao tác trên dịch vụ hay hạ tầng.
- [ ] Sổ ghi đủ A017+C017, A018+C018, tập phụ thuộc, môi trường và hợp đồng D7.
- [ ] Đích B017 có bằng chứng tương thích dữ liệu; thiếu bằng chứng thì phương án phục hồi ghi BỊ_CHẶN.
- [ ] Mỗi cửa sổ tách nhóm và giai đoạn, có kết quả cuối cùng, nhãn hiệu lực, N, E, Q, M và p95 hợp lệ.
- [ ] Phép tính tỷ lệ lỗi dùng đúng mẫu số; Δe dùng điểm phần trăm, không làm tròn trước khi so ngưỡng.
- [ ] D1 được xét dù mẫu nhỏ; dữ liệu thiếu áp dụng H1/H2 và hai cửa sổ GIỮ liên tiếp áp dụng H3.
- [ ] S1–S3 chỉ tăng sau hai cửa sổ đạt liên tiếp trong chính giai đoạn đó; không chuyển chuỗi đạt từ giai đoạn trước.
- [ ] Biên bản chọn dừng ở W4 theo D2/D3/D4, không ghi S3 hoặc S4 đã diễn ra trong nhánh chính.
- [ ] Khi xét S4 trong lý thuyết, không tính đối chứng giả và yêu cầu ba cửa sổ đạt các cổng áp dụng.
- [ ] Hồ sơ phục hồi xác nhận toàn bộ A017+C017, không còn A018/C018, đúng cấu hình hiệu lực và D7.
- [ ] Chỉ đóng nhánh phục hồi sau cả W5–W6 đạt e≤0,6%, p95≤320 ms cùng các điều kiện RC017.
- [ ] Kết luận tách phục hồi khỏi xác định nguyên nhân gốc và không khẳng định gì về một hệ thống thật.

## Kết luận

Một quyết định rollout có thể kiểm tra lại phải gắn với **cặp artifact/cấu hình, cửa sổ quan sát, mẫu số, ngưỡng và đích phục hồi**. Với bộ dữ liệu này: W1–W2 cho phép sang 25%; W3 chưa đủ để tăng tiếp; W4 bắt buộc dừng; W5–W6 cùng RC017 xác nhận trở lại `A017+C017` trong diễn tập.

Điều quan trọng không phải hoàn thành đủ bốn tỷ lệ kế hoạch, mà là giữ đúng quyền dừng khi bằng chứng thay đổi. Không có thao tác trên hệ thống thật nào được thực hiện hoặc cần thực hiện để hoàn thành bài học này.

## Tài liệu tham khảo

1. [Google SRE Workbook: Canarying Releases](https://sre.google/workbook/canarying-releases/)
   - Tra cứu nguyên lý so sánh nhóm canary/đối chứng, đánh giá tín hiệu và giới hạn khi có phụ thuộc dùng chung; không lấy ngưỡng số hư cấu của bài làm chuẩn vận hành.
2. [PyPA: Binary distribution format (wheel)](https://packaging.python.org/en/latest/specifications/binary-distribution-format/)
   - Tra cứu cấu trúc và ý nghĩa của wheel để phân biệt vật phẩm phân phối với hồ sơ môi trường và cấu hình hiệu lực của cả ứng dụng.
3. [Python 3.12: logging](https://docs.python.org/3.12/library/logging.html)
   - Tra cứu LogRecord, extra, Logger.exception và truyền bản ghi tới handler; hỗ trợ giải thích vì sao đếm dòng log không đồng nhất với đếm yêu cầu lỗi.
4. [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
   - Tra cứu cách biểu diễn phân bố và giới hạn tổng hợp quantile để không cộng hoặc lấy trung bình các p95 thành phần.
