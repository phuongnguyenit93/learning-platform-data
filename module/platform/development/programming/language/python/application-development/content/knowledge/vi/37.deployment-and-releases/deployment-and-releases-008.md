# Quay lui bản ứng dụng và xử lý dữ liệu đã thay đổi

> **Trọng tâm bài học:** Lập hồ sơ quyết định quay lui ứng dụng Python dựa trên khả năng đọc, ghi và xử lý tác vụ của bản cũ đối với trạng thái hiện tại. **Nguyên tắc cốt lõi:** Chỉ khuyến nghị một ứng viên khi có bằng chứng tương thích đúng phạm vi và yêu cầu bảo toàn dữ liệu hợp lệ; quay lui mã không đồng nghĩa quay lui dữ liệu hay đã được phép thực hiện.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quay lui bản ứng dụng, đảo thay đổi lược đồ, sửa dữ liệu và khôi phục từ bản sao lưu.
- Đánh giá tương thích đọc, ghi và tác vụ nền thay vì chỉ kiểm tra ứng dụng có khởi động được hay không.
- Chỉ ra dữ liệu hợp lệ sẽ bị mất nếu chọn một điểm dữ liệu cũ.
- Lập quyết định có bằng chứng, điều kiện dừng, người chịu trách nhiệm và tiêu chí kết thúc rõ ràng.

Trong chương **Triển khai và phát hành** của mô-đun `PYTHON_APPLICATION_DEVELOPMENT`, quay lui không chỉ là chọn một bản ứng dụng cũ. Một ứng dụng Python có thể đã ghi thêm dữ liệu, phát sinh tác vụ nền hoặc tạo thông điệp mà bản cũ không hiểu. Mã nguồn quay về quá khứ không làm những thay đổi đó tự biến mất.

Bài này hướng dẫn lập **hồ sơ quyết định quay lui ngoại tuyến**: xác định điều gì có thể quay lui, dữ liệu nào phải giữ, bằng chứng tương thích nào còn thiếu và khi nào cần xem xét một phương án khôi phục riêng. Toàn bộ mã bản phát hành, bảng dữ liệu, thời gian và báo cáo bên dưới đều là **giả lập**. Chúng là dữ kiện tĩnh để đọc và đối chiếu, không phải kết quả từ một hệ thống đang chạy.

> Phạm vi thực hành: chỉ đọc fixture và viết quyết định trên giấy hoặc trong tài liệu. Không triển khai ứng dụng, phục hồi cơ sở dữ liệu, chạy migration, sửa lịch sử migration, gọi API hay chạy chương trình. Các khối dữ liệu là mẫu hồ sơ, không phải cấu hình vận hành. Không cần máy chủ, thông tin đăng nhập hoặc dữ liệu thật.

## 1. Một bản phát hành không chỉ gồm mã Python

Hãy mô tả trạng thái cần đánh giá bằng bộ thành phần:

```text
Trạng thái ứng dụng = (A, E, C, S, D, J, X)
A: gói ứng dụng đã phát hành
E: phiên bản Python và tập phụ thuộc đã xác định
C: hợp đồng cấu hình và cờ tính năng
S: cấu trúc/lược đồ dữ liệu
D: các bản ghi hiện có và ý nghĩa của chúng
J: hợp đồng tác vụ nền, thông điệp đang chờ
X: các tác động đã xảy ra ngoài kho dữ liệu chính
```

Đây là mô hình suy luận, không phải biểu thức để thực thi. Với một công cụ dòng lệnh, `D` có thể là tệp đầu ra hoặc tệp trạng thái. Với dịch vụ web WSGI/ASGI, `D` có thể nằm trong cơ sở dữ liệu, còn `J` mô tả công việc do worker xử lý. Đổi máy chủ WSGI sang ASGI hoặc ngược lại không tự giải quyết hợp đồng dữ liệu.

Quay lui `A_mới` về `A_cũ` thường vẫn để lại `S_hiện_tại`, `D_hiện_tại` và `J_hiện_tại`. Vì vậy, câu hỏi đúng không phải “bản cũ từng chạy tốt chưa?” mà là:

> Bản ứng dụng cũ, với môi trường và cấu hình được xác định, có đọc và ghi an toàn lên trạng thái hiện tại, kể cả công việc đã xếp hàng, mà không đánh mất dữ liệu hợp lệ không?

Một nhãn như `stable` không định danh đủ chính xác ứng viên. Hồ sơ nên tham chiếu gói phát hành bất biến, định danh nội dung của gói, phiên bản Python, tập phụ thuộc và hợp đồng cấu hình đã đi cùng nó. Một mã commit đơn lẻ không chứng minh hai lần đóng gói sẽ cho cùng môi trường.

Trong bài, các mã như `PKG-A17`, `ENV-E3` chỉ là nhãn giả lập, không phải đường dẫn, địa chỉ dịch vụ hay checksum thật.

## 2. Bốn quyết định dễ bị nhầm lẫn

| Quyết định | Điều được thay đổi về mặt ý tưởng | Điều không được mặc nhiên giả định |
|---|---|---|
| Quay lui bản ứng dụng | Chọn lại gói ứng dụng cũ đã được nhận diện | Dữ liệu và hàng đợi tự trở về trạng thái trước phát hành |
| Đảo thay đổi lược đồ | Xem xét đưa cấu trúc dữ liệu về hợp đồng trước | Dữ liệu đã bị loại bỏ sẽ xuất hiện lại |
| Sửa tiến dữ liệu | Thiết kế một thay đổi mới để khắc phục dữ liệu sai có phạm vi rõ | Có thể đoán lại mọi giá trị gốc hoặc áp dụng lặp không gây hại |
| Khôi phục một điểm dữ liệu | Xem xét một trạng thái dữ liệu quá khứ làm ứng viên phục hồi | Các ghi hợp lệ sau điểm đó sẽ được giữ tự động |

“Sửa tiến” đối với mã ứng dụng nghĩa là tạo một bản sửa mới thay vì quay lại bản cũ. Đây có thể là lựa chọn ít rủi ro hơn khi dữ liệu đã chuyển sang hợp đồng mới. Tuy nhiên, bản sửa mới vẫn cần bằng chứng; không phải cứ mới hơn là an toàn hơn.

Cũng cần phân biệt **khả năng đảo theo công cụ** với **khả năng khôi phục thông tin**. Trong Django 5.2, `RunPython` không có `reverse_code` là thao tác không đảo được; ngay cả `RemoveField` có thể đảo về cấu trúc trong một số điều kiện thì dữ liệu đã mất vẫn không được khôi phục bằng việc đó. Đây là hai giới hạn khác nhau. [Tài liệu Django 5.2 về các thao tác migration](https://docs.djangoproject.com/en/5.2/ref/migration-operations/).

Suy luận thực hành: có một hàm đảo, hay có thể dựng lại một cột, chưa chứng minh có thể bảo toàn mọi cập nhật nghiệp vụ phát sinh sau đó. Bài này không cung cấp hoặc thực hiện thao tác đảo migration.

## 3. Các cổng bằng chứng trước khi chọn quay lui

Mỗi cổng được ghi `PASS`, `FAIL` hoặc `UNKNOWN`. Thiếu bằng chứng là `UNKNOWN`, không phải `PASS`.

Sơ đồ sau chỉ dẫn đường lập hồ sơ, không mô tả thao tác trên hệ thống:

```mermaid
flowchart TD
    A["Đóng phạm vi và triệu chứng"] --> B["Nhận diện gói, môi trường và cấu hình"]
    B --> C["Liệt kê dữ liệu và công việc phải giữ"]
    C --> D["Đối chiếu bằng chứng đọc, ghi và tác vụ"]
    D --> E{"Các cổng đều PASS trong phạm vi đã nêu?"}
    E -->|Có| F["So sánh ứng viên và hậu quả dữ liệu"]
    E -->|FAIL hoặc UNKNOWN| G["Ghi lý do loại hoặc bằng chứng còn thiếu"]
    F --> H["Lập khuyến nghị có điều kiện dừng"]
    G --> H
    H --> I["Rà soát hồ sơ và tách quyền thực thi"]
    I --> J["Kết thúc phân tích, chưa xác nhận phục hồi"]
```

### 3.1. Định danh ứng viên

Hồ sơ phải nêu rõ gói nào đang có lỗi, gói nào là ứng viên, môi trường Python/phụ thuộc tương ứng và hợp đồng cấu hình của từng gói. Nếu chỉ còn mã nguồn mà không có gói phát hành đã xác minh, phải ghi nhận khoảng trống đó. Không gọi một bản dựng lại chưa kiểm chứng là “chính bản cũ”.

### 3.2. Tương thích đọc và ý nghĩa dữ liệu

Cần xem xét cả hình dạng và ngữ nghĩa:

- Trường mà bản cũ cần còn tồn tại và có đúng kiểu/đơn vị không?
- Có giá trị trạng thái, định dạng thời gian hoặc giá trị rỗng mới mà bản cũ không hiểu không?
- Một trường vẫn là số nguyên nhưng đã đổi từ “số sản phẩm” sang “số kiện” có bị hiểu sai không?
- Tệp tải lên, dữ liệu tuần tự hóa, phiên làm việc và bộ nhớ đệm có hợp đồng phù hợp không?

Bỏ qua một trường bổ sung có thể là hành vi đọc được chấp nhận. Hiểu sai trạng thái rồi đưa ra kết luận nghiệp vụ sai thì không.

### 3.3. Tương thích ghi và bảo toàn dữ liệu

Ứng dụng đọc thành công vẫn có thể ghi đè mất thông tin. Hồ sơ cần bằng chứng rằng khi bản cũ cập nhật trường nó sở hữu, các trường mới không bị xóa hoặc đặt lại ngoài ý muốn. Đồng thời xem xét trường bắt buộc, giá trị mặc định, ràng buộc và các trường hợp ứng dụng cũ tạo bản ghi mới.

Ví dụ, thêm trường tùy chọn vào lược đồ chưa đủ để kết luận “tương thích ngược”. Nếu bản cũ thay thế toàn bộ một đối tượng đã tuần tự hóa thay vì chỉ cập nhật trường được cho phép, phần dữ liệu mà nó không biết có thể biến mất.

### 3.4. Tác vụ nền và thành phần cùng tồn tại

Cần phân biệt bản ứng dụng web, công cụ dòng lệnh, lịch tác vụ và worker. Bản web cũ có thể vẫn tạo thông điệp mà worker mới xử lý được, nhưng worker cũ chưa chắc hiểu thông điệp mới đang chờ.

Hồ sơ phải trả lời: hợp đồng nào đang nằm trong hàng đợi; thành phần nào đọc/ghi; có thể xuất hiện hai bản ứng dụng trong cùng một khoảng chuyển tiếp không; bằng chứng nào bao phủ các tổ hợp đó. Không coi “quay lui web” là đồng nghĩa với “quay lui mọi thành phần”. Không dùng việc loại bỏ thông điệp chưa hiểu làm cách chứng minh tương thích.

### 3.5. Dữ liệu, tác động ngoài hệ thống và trách nhiệm

Liệt kê những gì phải giữ: bản ghi mới, chỉnh sửa hợp lệ, định danh chống xử lý trùng, tệp đi kèm và dấu vết kiểm toán. Tác động đã gửi ra ngoài, chẳng hạn một thông báo đã đến người nhận, không bị thu hồi chỉ vì một bản ghi nội bộ đổi lại.

Nếu một ứng viên có thể làm mất dữ liệu, hồ sơ phải chỉ rõ tập bị ảnh hưởng và ai có quyền đánh giá hậu quả. Không coi mục tiêu giảm thời gian gián đoạn là sự chấp thuận ngầm cho việc mất dữ liệu.

## 4. Fixture chính: lỗi hiển thị nhưng dữ liệu mới vẫn hợp lệ

### 4.1. Phạm vi đóng của tình huống

Ứng dụng Python giả lập quản lý đơn nhận hàng. Mỗi đơn có số lượng nguyên dương, trạng thái `NEW` hoặc `CONFIRMED`. Không có thanh toán, gửi thư hoặc tích hợp bên ngoài trong fixture này. Đơn vị `quantity` luôn là **sản phẩm**. Mọi thời gian trong tình huống chính dùng cùng ngày giả lập và cùng múi giờ UTC.

| Mốc | Sự kiện trong đề bài |
|---|---|
| 09:40 | Bản chụp dữ liệu `B40`, lược đồ `S4`, có hai đơn |
| 09:45 | Bản `A18` thay `A17`; lược đồ `S5` có thêm trường tùy chọn `delivery_note` |
| 09:52 | Đơn `O301` được xác nhận hợp lệ |
| 09:54 | Đơn `O303` được tạo hợp lệ |
| 10:02 | Đơn `O304` được tạo hợp lệ |
| 10:06 | Phát hiện `A18` hiển thị sai nhãn trạng thái |

Đề bài xác định lỗi của `A18` nằm ở hiển thị; không có ghi sai trong tập fixture đã cung cấp. Đây là giả định đóng của bài tập, không phải quy tắc suy từ một màn hình lỗi sang tính đúng của cơ sở dữ liệu thật.

### 4.2. Hai trạng thái dữ liệu tĩnh

Bản chụp `B40` lúc 09:40, lược đồ `S4`:

| order_id | quantity | state | revision |
|---|---:|---|---:|
| O301 | 1 | NEW | 1 |
| O302 | 2 | NEW | 1 |

Tập `D06` được ghi nhận ở mốc 10:06, lược đồ `S5`:

| order_id | quantity | state | revision | delivery_note |
|---|---:|---|---:|---|
| O301 | 1 | CONFIRMED | 2 | rỗng |
| O302 | 2 | NEW | 1 | rỗng |
| O303 | 3 | NEW | 1 | Cửa phụ |
| O304 | 4 | NEW | 1 | rỗng |

`rỗng` trong bảng là ký hiệu mô tả, không phải chuỗi được lưu. Trường `revision` là số phiên bản bản ghi của fixture để nhận diện cập nhật, không phải phiên bản ứng dụng hay số thứ tự migration.

Những điều phải giữ nếu chỉ xem xét quay lui mã:

- Bốn định danh `O301`, `O302`, `O303`, `O304` vẫn có mặt.
- Tổng số lượng vẫn là `1 + 2 + 3 + 4 = 10` sản phẩm.
- `O301` vẫn là `CONFIRMED`, `revision = 2`.
- `O303` vẫn giữ ghi chú `Cửa phụ`.

### 4.3. Hồ sơ hợp đồng và bằng chứng được cấp sẵn

| Thành phần | Dữ kiện tĩnh |
|---|---|
| Ứng viên quay lui | `A17`, gói `PKG-A17`, môi trường `ENV-E3` |
| Bản có lỗi | `A18`, gói `PKG-A18`, cũng dùng `ENV-E3` |
| Cấu hình | Cả hai dùng hợp đồng `CFG-G7`; không có cờ tính năng đổi ý nghĩa trong đề |
| Lược đồ | `S5` vẫn giữ toàn bộ trường và ràng buộc mà `A17` cần; trường mới là tùy chọn |
| Giá trị dữ liệu | `D06` chỉ có hai trạng thái mà `A17` hiểu |
| Thông điệp | Chỉ có hợp đồng `JOB-J1`, cả hai bản cùng hiểu; không có công việc đang xử lý dở trong fixture |
| Tác động ngoài | Không có trong phạm vi đóng đã nêu |

Những mã `EV-*` sau là **báo cáo giả lập được đề bài cấp sẵn**, không phải yêu cầu người học chạy kiểm thử:

| Mã | Phạm vi báo cáo | Kết luận trong fixture |
|---|---|---|
| EV-READ | `A17 / ENV-E3 / CFG-G7 / S5 / D06` | Đọc đúng cả bốn đơn, đúng trạng thái và đơn vị |
| EV-WRITE | Cùng tổ hợp; mô tả một cập nhật được phép của `A17` trên bản dữ liệu giả lập | Không làm mất ghi chú của `O303`, không đặt lại trạng thái `O301`; bản ghi mới hợp lệ với `S5` |
| EV-JOB | Hợp đồng `JOB-J1` cho bên tạo và bên xử lý | Không có biến thể thông điệp chưa được hỗ trợ trong đề |
| EV-IDENTITY | Liên kết mã gói và môi trường của hồ sơ | `PKG-A17` gắn với `ENV-E3`, không dựa vào nhãn trỏ thay đổi được |

Nếu mang mô hình này sang hệ thống thật, các báo cáo phải có nguồn, phạm vi, thời điểm và người xác nhận thực tế. Không được dùng kết luận của fixture làm bằng chứng cho một ứng dụng khác.

## 5. Sản phẩm mẫu: đọc fixture để chọn phương án, không thực hiện phương án

### 5.1. Phương án: quay lui riêng bản ứng dụng, giữ dữ liệu hiện tại

Trong đề bài, `A17` tương thích đọc/ghi với `S5` và `D06`, hiểu `JOB-J1`, có hợp đồng cấu hình phù hợp. Do đó có thể ghi **khuyến nghị xem xét quay lui ứng dụng về A17, giữ nguyên S5 và D06**.

Đây không phải lời khẳng định rằng mọi thay đổi lược đồ cộng thêm đều an toàn. Kết luận dựa trên các hợp đồng và báo cáo cụ thể được cấp sẵn. Nó cũng chưa phải một lần quay lui đã hoàn thành: bài học chỉ tạo hồ sơ quyết định.

### 5.2. Phương án: dùng lại B40 để “mọi thứ khớp bản cũ”

So sánh `B40` và `D06` cho thấy ba sai khác nghiệp vụ cần bảo vệ:

| Loại khác biệt | Dữ liệu liên quan | Hậu quả nếu chỉ chọn lại B40 làm dữ liệu hiện hành |
|---|---|---|
| Ghi mới hợp lệ | O303, O304 | Thiếu hai đơn, tổng cộng 7 sản phẩm |
| Chỉnh sửa hợp lệ | O301 | Trạng thái xác nhận và revision mới không còn trong B40 |
| Thông tin bổ sung hợp lệ | Ghi chú của O303 | Không có trong B40 |

`B40` có 2 đơn và 3 sản phẩm; `D06` có 4 đơn và 10 sản phẩm. Chênh lệch tổng là một dấu hiệu, nhưng chưa mô tả đủ hậu quả: còn mất cả việc xác nhận một đơn đã tồn tại. Vì lỗi là hiển thị và đã có ứng viên tương thích dữ liệu hiện tại, quay dữ liệu về `B40` không có căn cứ trong tình huống này.

Nếu mục tiêu giả lập cho phép mất dữ liệu tối đa **5 phút** tính tới mốc phát hiện 10:06, điểm 09:40 lùi **26 phút**. Nó không đáp ứng mục tiêu đó, và các ghi hợp lệ bị bỏ lại đã được chỉ ra bằng định danh. Một bản sao lưu tồn tại không tự biến thành lựa chọn phục hồi được chấp nhận.

### 5.3. Mẫu hồ sơ quyết định đã điền

Khối sau chỉ là dữ liệu tài liệu, không phải cấu hình của công cụ triển khai:

```yaml
record_id: OFFLINE-ROLLBACK-01
mode: document_only
case: synthetic_main_case
observed_application: A18
candidate_application: A17
candidate_package: PKG-A17
candidate_environment: ENV-E3
configuration_contract: CFG-G7
schema_to_preserve: S5
data_to_preserve: D06
job_contract: JOB-J1
recommendation: consider_application_only_rollback
schema_reversal: not_proposed
data_restore: not_proposed
preservation_requirements:
  order_ids: [O301, O302, O303, O304]
  quantity_total: 10
  O301_state: CONFIRMED
  O301_revision: 2
  O303_delivery_note: Cửa phụ
evidence: [EV-READ, EV-WRITE, EV-JOB, EV-IDENTITY]
rejected_candidate: B40
rejection_reason: omits_valid_new_orders_and_existing_order_update
execution_authorization: none
execution_performed: false
closure: decision_record_only_not_recovery_complete
```

Phần văn bản đi cùng hồ sơ phải nêu:

- Người lập hồ sơ và người rà soát trong bài tập; không tự gán quyền vận hành.
- Các cổng tương thích đều `PASS` **trong phạm vi fixture**.
- Dừng và xem xét lại nếu có trạng thái mới, thông điệp khác `JOB-J1`, gói ứng viên không khớp hoặc xuất hiện bằng chứng ghi sai ngoài giả định của đề.
- Thời gian phục hồi mục tiêu chưa được chứng minh bằng hồ sơ này. Nếu yêu cầu giả lập là 25 phút tính từ 10:06 thì hạn mục tiêu là 10:31, nhưng phép tính đó không chứng minh một quy trình thực tế có thể hoàn thành trong 25 phút.

### 5.4. Phân tích thiết kế và nhánh ngoại lệ

Kịch bản đầu-cuối dùng đầu vào ở mục 4: phát hiện lỗi nhãn của A18 lúc 10:06, đối chiếu D06 với B40, đọc bốn báo cáo EV-* rồi tạo sản phẩm `OFFLINE-ROLLBACK-01` ở mục 5.3. Trong bài tập, vai trò **Người học** lập hồ sơ và vai trò **Người rà soát bài tập** đối chiếu; cả hai không được gán quyền vận hành. Kết quả bàn giao là hồ sơ khuyến nghị A17, danh mục dữ liệu phải giữ và lý do loại B40, không phải một ứng dụng đã được quay lui.

Ba lựa chọn thiết kế quan trọng của sản phẩm này là:

1. **Tách ứng viên mã khỏi ứng viên dữ liệu.** Các trường `candidate_application`, `schema_to_preserve` và `data_to_preserve` không gộp thành một nhãn “bản cũ”. Nhờ đó, khuyến nghị A17 không bị diễn giải thành đưa dữ liệu về B40 và bỏ các ghi hợp lệ.
2. **Gắn kết luận với từng cổng bằng chứng.** EV-READ, EV-WRITE, EV-JOB và EV-IDENTITY có vai trò khác nhau. Một báo cáo đọc thành công không thay thế báo cáo ghi bảo toàn, và một định danh gói rõ ràng không chứng minh hợp đồng thông điệp tương thích.
3. **Ghi bất biến theo bản ghi và ranh giới kết thúc.** Tổng 10 sản phẩm được ghi cùng bốn định danh, trạng thái/revision của O301 và ghi chú O303 để không che mất sai khác nghiệp vụ. `execution_performed: false` và `closure` ngăn nhầm đầu ra tài liệu với kết quả vận hành đã xác nhận.

**Nhánh ngoại lệ độc lập:** giả sử bộ hồ sơ được giao không còn EV-WRITE, còn các dữ kiện khác của ca chính giữ nguyên. Khi đó cổng ghi là `UNKNOWN`; trong bản quyết định của biến thể phải ghi “chưa đủ bằng chứng để chọn A17”, nêu thiếu báo cáo bảo toàn trạng thái/ghi chú và không chép nguyên khuyến nghị của mẫu. Đây chỉ là thay đổi kết luận trên giấy, không phải yêu cầu tạo kiểm thử hoặc chạy ứng viên. Ngay cả khi đủ bốn báo cáo như ca chính, kết luận vẫn chỉ có hiệu lực trong phạm vi fixture và phải được xem xét lại khi giả định thay đổi.

## 6. Biến thể độc lập: cấu trúc còn giống nhưng ý nghĩa đã đổi

Đây là ca `SEMANTIC-B`, **không cộng dồn vào D06**. Các dòng dưới mô tả toàn bộ dữ kiện cần cho quyết định của ca này:

| Mục | Dữ kiện được cấp |
|---|---|
| Bản hiện tại | A22 |
| Ứng viên cũ | A21 |
| Lược đồ hiện tại | S8; tên và kiểu trường mà A21 cần vẫn tồn tại |
| Dữ liệu | Một bản ghi B501 có trạng thái mới `ON_HOLD` hợp lệ |
| Hợp đồng đọc A21 | Chỉ hiểu `NEW` và `CONFIRMED`; trạng thái khác bị hiển thị thành `NEW` |
| Hợp đồng ghi A21 | Có thể ghi lại trạng thái vừa đọc; chưa có bằng chứng bảo toàn `ON_HOLD` |
| Hàng đợi | Có một thông điệp `JOB-J2`; worker của A21 chỉ hiểu `JOB-J1` |
| Lỗi A22 | Lỗi giao diện; đề không cung cấp bằng chứng về một bản sửa mới |

Kết luận: **không đề xuất quay lui cả ứng dụng và worker về A21**. Cổng đọc `FAIL` do làm sai nghĩa của `ON_HOLD`; cổng ghi ít nhất `UNKNOWN`, có nguy cơ biến ghi hợp lệ thành trạng thái khác; cổng tác vụ nền `FAIL`. Lược đồ còn cùng tên cột không cứu được ba vấn đề này.

Có thể ghi nhận “xem xét bản sửa tiến có hỗ trợ hợp đồng hiện tại” như một ứng viên cần đánh giá tiếp. Không được kết luận ứng viên đó đã an toàn khi chưa có gói cụ thể và bằng chứng. Việc có một bản sao lưu cũ cũng không giải đáp thông điệp `JOB-J2` hoặc trạng thái hợp lệ mới sẽ được bảo toàn thế nào.

Biến thể này cho thấy tương thích thường **có hướng**: A22 đọc được dữ liệu cũ không suy ra A21 đọc được mọi dữ liệu A22 tạo. Tương tự, bên nhận hiểu thông điệp cũ không chứng minh bên nhận cũ hiểu thông điệp mới.

## 7. Biến thể độc lập: phép biến đổi làm mất thông tin

Ca `LOSS-C` mô tả thay đổi trường lịch nhận hàng. Trước đây trường có thể mang `AM` hoặc `PM`; dạng mới chỉ giữ `DAY`:

```text
AM  ──► DAY
PM  ──► DAY
```

Fixture hiện tại chỉ cho biết `C701.delivery_slot = DAY`. Không có bản gốc theo từng định danh, nhật ký nghiệp vụ chứa giá trị cũ hoặc bằng chứng nào xác định C701 từng là AM hay PM.

Không thể suy ra giá trị gốc duy nhất từ `DAY`, vì hai đầu vào khác nhau tạo cùng một đầu ra. Một giá trị mặc định `AM` chỉ là một lựa chọn mới, không phải khôi phục sự thật. Một hàm “đảo” không thể tự tạo lại thông tin đã không còn trong dữ kiện.

Hồ sơ đúng cần ghi:

1. `UNKNOWN_ORIGINAL_VALUE`: thiếu giá trị gốc của C701.
2. Không khẳng định chuyển ngược dữ liệu là an toàn chỉ vì ứng dụng cũ cần AM/PM.
3. Nếu sau này có nguồn đối chiếu được phép sử dụng, cần đánh giá độ tin cậy, tính đầy đủ, định danh, thời điểm và các cập nhật hợp lệ phát sinh sau nguồn đó.
4. Một kế hoạch sửa dữ liệu, nếu cần, là quyết định riêng có phạm vi, kiểm soát xử lý lặp và phê duyệt phù hợp; bài tập hiện tại không thực hiện kế hoạch ấy.

Đừng đánh đồng ba câu: “có thể biểu diễn cấu trúc cũ”, “có thể chạy thao tác đảo” và “biết giá trị nghiệp vụ đúng để khôi phục”. Chúng đòi hỏi bằng chứng khác nhau.

## 8. Bảo toàn dữ liệu và đánh giá bằng chứng khôi phục

### 8.1. Trước hết xác định đường biên dữ liệu

Một hồ sơ bảo toàn cần phân loại:

| Nhóm | Ví dụ cần ghi nhận | Câu hỏi quyết định |
|---|---|---|
| Dữ liệu gốc | Đơn hàng, ghi chú, phiên bản bản ghi | Nguồn sự thật là gì, có ghi hợp lệ sau mốc ứng viên không? |
| Công việc đang chờ | Thông điệp, dấu đã xử lý | Có nguy cơ bỏ việc hoặc xử lý trùng khi thay đổi thành phần không? |
| Dữ liệu dẫn xuất | Báo cáo, chỉ mục tìm kiếm, bộ nhớ đệm | Có thật sự tái tạo được từ nguồn gốc còn đủ không? |
| Nội dung đi kèm | Tệp và tham chiếu tệp | Điểm dữ liệu ứng viên có đồng bộ với tập tệp được tham chiếu không? |
| Tác động bên ngoài | Thông báo đã gửi, xác nhận đã được nơi khác ghi nhận | Có cần đối soát riêng thay vì giả định dữ liệu nội bộ quyết định tất cả không? |

Không gọi một bản dữ liệu hiện tại có lỗi là “không cần giữ”. Nó có thể vẫn chứa ghi mới hợp lệ và bằng chứng duy nhất để phân biệt trước/sau. Ở cấp hồ sơ, cần nêu yêu cầu bảo toàn trạng thái hiện tại và dấu vết liên quan theo quyền truy cập, thời hạn lưu và quy trình của đơn vị; không mặc định công khai hoặc sao chép dữ liệu nhạy cảm.

### 8.2. Có bản sao lưu khác với đã có bằng chứng phục hồi

Một mục “backup: thành công” chỉ là tín hiệu về một bước. Để đánh giá ứng viên dữ liệu, hồ sơ còn cần:

- Định danh bản sao lưu, loại bản sao lưu, phạm vi và mốc nhất quán.
- Nguồn gốc, kiểm tra tính toàn vẹn, phiên bản công cụ/hệ dữ liệu liên quan.
- Các thành phần phụ thuộc cần thiết có đủ và liên tục tới mốc dự kiến không.
- Báo cáo phục hồi cô lập **đã có sẵn**, nếu có: báo cáo áp dụng cho bộ dữ liệu, phiên bản, quy mô và phạm vi nào; kết quả đối chiếu gì; phần nào chưa được kiểm chứng.
- Các ghi mới hợp lệ và tác động ngoài hệ thống không nằm trong điểm ứng viên sẽ được đối soát ra sao.

Bài này chỉ đọc hồ sơ và báo cáo tĩnh, không tạo bản sao, không thử phục hồi và không diễn tập trên hệ thống.

Trong PostgreSQL 17, phương án lưu trữ liên tục để phục hồi theo thời điểm cần bản sao nền cùng chuỗi WAL lưu trữ liên tục phù hợp; phạm vi của phương pháp là toàn bộ cụm cơ sở dữ liệu, không phải tùy ý một bảng. Không được suy từ “có một bản dump” sang “đã đủ điều kiện PITR”. [Tài liệu PostgreSQL 17 về Continuous Archiving và PITR](https://www.postgresql.org/docs/17/continuous-archiving.html).

Hệ quả cho hồ sơ quyết định là phải ghi đúng loại bằng chứng và phạm vi ảnh hưởng. Nếu chỉ một phần dữ liệu sai nhưng phương án tác động đến phạm vi lớn hơn, các dữ liệu không sai vẫn cần được bảo vệ. Nhận xét này là suy luận thiết kế hồ sơ, không phải hướng dẫn thao tác phục hồi PostgreSQL.

### 8.3. RPO và RTO không phải cùng một câu hỏi

- **RPO**, mục tiêu điểm phục hồi: mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian. Cần ghi rõ mốc tham chiếu, không chỉ ghi số phút.
- **RTO**, mục tiêu thời gian phục hồi: khoảng thời gian mục tiêu để đưa dịch vụ về mức sử dụng chấp nhận được, tính từ mốc đã thống nhất.

Trong fixture chính, mốc tham chiếu là 10:06. Điểm `B40` ở 09:40 có khoảng lùi 26 phút, vượt mục tiêu mất dữ liệu 5 phút của đề. Còn mục tiêu RTO 25 phút đặt hạn 10:31; chỉ có hồ sơ quyết định thì chưa đủ chứng minh đạt hạn. Thời gian suy xét, xác nhận tính đúng, đối soát công việc và xác nhận nghiệp vụ đều không được coi là bằng không.

Một báo cáo diễn tập cũ là bằng chứng có phạm vi, không phải cam kết cho mọi sự cố sau này. Cần phân biệt mục tiêu, ước tính và kết quả đo đã xác nhận.

## 9. Trình tự làm việc ngoại tuyến

Đây là các bước lập tài liệu, không phải runbook vận hành:

1. **Đóng phạm vi tình huống.** Ghi triệu chứng, mốc phát hiện, thành phần, dữ kiện chắc chắn và điều chưa biết. Phân biệt lỗi đọc/hiển thị với lỗi đã ghi dữ liệu.
2. **Lập dòng thời gian bằng chứng.** Nối bản phát hành, thay đổi cấu trúc, ghi nghiệp vụ và điểm dữ liệu ứng viên. Dùng cùng múi giờ và nêu nguồn mốc thời gian.
3. **Lập danh mục phải bảo toàn.** Đánh dấu ghi mới, cập nhật bản ghi cũ, thông điệp, tệp đi kèm và tác động ngoài phạm vi dữ liệu chính.
4. **Lập ma trận tương thích.** Mỗi tổ hợp cần chỉ rõ ứng dụng, môi trường, cấu hình, cấu trúc, dữ liệu và thông điệp. Tách đọc và ghi thành hai cột.
5. **So sánh các ứng viên.** Quay lui riêng mã, sửa tiến mã hoặc xem xét phục hồi dữ liệu riêng; ghi lợi ích, bằng chứng, mất mát tiềm năng và lý do loại từng phương án. Chấp nhận kết luận “chưa đủ dữ kiện”.
6. **Ghi quyết định và ranh giới quyền hạn.** Nêu khuyến nghị, điều kiện tiên quyết, điều kiện dừng, vai trò cần rà soát và xác nhận; ghi rõ chưa có hành động thực thi.
7. **Định nghĩa bằng chứng kết thúc.** Tách “đã lập hồ sơ” khỏi “dịch vụ đã phục hồi”. Ghi các kết quả nào một quy trình được phép thực hiện sau này phải cung cấp để đóng sự cố.

Với fixture chính, ma trận rút gọn là:

| Ứng viên | Dữ liệu/lược đồ | Đọc | Ghi bảo toàn | Tác vụ | Kết luận ngoại tuyến |
|---|---|---|---|---|---|
| A17 + ENV-E3 + CFG-G7 | D06 / S5 | PASS | PASS | PASS cho JOB-J1 | Có căn cứ khuyến nghị quay lui riêng ứng dụng |
| A17 + dữ liệu B40 | B40 / S4 | Từng phù hợp với hợp đồng cũ | Không giải quyết các ghi sau 09:40 | Không bù dữ liệu mất | Loại việc quay dữ liệu về B40 trong ca này |
| Một bản sửa mới chưa định danh | D06 / S5 | UNKNOWN | UNKNOWN | UNKNOWN | Chưa đủ bằng chứng để chọn |

Ma trận không tự cấp quyền hành động. Nếu hồ sơ mới thay đổi một giả định, chẳng hạn hàng đợi có hợp đồng khác, phải xem xét lại kết luận thay vì giữ nguyên các ô PASS cũ.

## 10. Bằng chứng kết thúc cần sâu hơn “trang đã mở được”

Đối với một quy trình phục hồi ngoài phạm vi thực hành này, hồ sơ nên yêu cầu kết quả ở nhiều tầng:

- **Đúng ứng viên:** định danh gói, môi trường và cấu hình khớp quyết định đã được chấp thuận.
- **Đúng dữ liệu:** tập định danh, trạng thái, revision và trường mới được bảo toàn theo yêu cầu.
- **Đúng nghiệp vụ:** đầu ra có nghĩa đúng với dữ liệu đầu vào, không chỉ có phản hồi thành công.
- **Đúng luồng nền:** không có công việc bị mất hoặc bị xử lý lặp ngoài dự kiến, hợp đồng thông điệp được bao phủ.
- **Đúng phạm vi thời gian:** có cửa sổ quan sát và tiêu chí được định nghĩa trước, gồm lỗi, độ trễ và tồn đọng phù hợp với ứng dụng; không bịa một ngưỡng dùng chung cho mọi hệ thống.
- **Đúng trạng thái báo cáo:** phân biệt đã đề xuất, đã phê duyệt, đã thực hiện và đã được xác nhận phục hồi.

Trong fixture chính, kiểm tra chỉ “4 đơn, tổng 10 sản phẩm” là chưa đủ. Nếu `O301` bị đổi về `NEW` nhưng số lượng giữ nguyên thì hai chỉ số tổng vẫn đúng, nghiệp vụ vẫn sai. Vì vậy phải kiểm tra cả định danh và giá trị quan trọng theo bản ghi. Ngược lại, chỉ xem một bản ghi mẫu cũng không chứng minh tập định danh đầy đủ.

Không dùng một trạng thái “thành công” duy nhất để che các cổng còn UNKNOWN. Nếu ghi chú của O303 chưa có bằng chứng bảo toàn, hồ sơ chưa được phép kết luận dữ liệu của fixture được giữ nguyên đầy đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa trong hồ sơ ngoại tuyến |
|---|---|---|
| Chọn A17 rồi ghi luôn “dữ liệu trở về trước phát hành” | Nhầm gói ứng dụng với trạng thái dữ liệu; dễ bỏ O303/O304 và xác nhận O301 | Tách các thành phần A, S, D, J; ghi rõ A17 đi với S5/D06 và loại B40 bằng danh sách sai khác |
| Ghi PASS cho cổng ghi vì S5 chỉ thêm trường tùy chọn | Cấu trúc cộng thêm không chứng minh cách bản cũ ghi dữ liệu; có thể mất trường không được nó biết tới | Dẫn EV-WRITE đúng tổ hợp; nếu thiếu thì ghi UNKNOWN và liệt kê yêu cầu bằng chứng bảo toàn, không tự nâng thành PASS |
| Chỉ đối chiếu “4 đơn, 10 sản phẩm” rồi kết luận dữ liệu đúng | Chỉ số tổng không phát hiện O301 bị đổi trạng thái hoặc O303 mất ghi chú | Đối chiếu thêm tập định danh, `O301 = CONFIRMED / revision 2` và `O303.delivery_note = Cửa phụ` |
| Lấy nhãn “backup thành công” làm bằng chứng rằng B40 chấp nhận được | Nhầm sự tồn tại của bản sao với phạm vi phục hồi và mức mất dữ liệu được chấp nhận | Ghi loại/mốc/phạm vi bằng chứng, sai khác so với D06 và khoảng lùi 26 phút so với mục tiêu 5 phút; không kết luận được phép phục hồi |
| Gán AM cho C701 rồi gọi đó là giá trị đã khôi phục | DAY có hai đầu vào có thể xảy ra; giá trị mặc định tạo thông tin mới thay vì chứng minh thông tin gốc | Ghi UNKNOWN_ORIGINAL_VALUE và loại nguồn đối chiếu cần có; giữ kết luận chưa xác định, không sửa bản ghi |
| Báo “đã phục hồi, đạt RTO” ngay khi hồ sơ được rà soát | Nhầm hoàn tất phân tích với kết quả dịch vụ; thời điểm mục tiêu không phải số đo thực tế | Kết luận “hoàn tất hồ sơ, chưa thực hiện”; ghi hạn mục tiêu 10:31 UTC riêng với bằng chứng vận hành còn thiếu |

## Bài thực hành

### Đề bài

Chỉ dùng các bảng và báo cáo giả lập đã cung cấp. Không chạy lệnh hoặc tạo môi trường thử nghiệm.

Các bài độc lập, không dùng đáp án bài trước làm đầu vào. Bài 1–4 và 7 dùng fixture chính ở mục 4–5; bài 5 chỉ dùng SEMANTIC-B ở mục 6; bài 6 chỉ dùng LOSS-C ở mục 7. Thứ tự đi từ nhận diện quyết định, tính toán, đánh giá bằng chứng đến xử lý ngoại lệ và tổng hợp hồ sơ.

1. Với ca chính, viết hai câu: khuyến nghị nào có căn cứ và điều gì phải giữ nguyên? Dẫn các mã bằng chứng tương ứng.
2. Nếu chọn B40 làm dữ liệu hiện hành mà không có đối soát bổ sung, chỉ ra toàn bộ sai khác nghiệp vụ quan trọng so với D06. Tính số đơn và số sản phẩm bị thiếu.
3. Với mốc 10:06 và RTO mục tiêu 25 phút, hạn mục tiêu là lúc nào? Có thể dùng riêng hồ sơ OFFLINE-ROLLBACK-01 để tuyên bố đạt RTO không?
4. Một người nói “S5 chỉ thêm trường nên A17 chắc chắn ghi an toàn”. Hãy chỉ ra điểm thiếu trong lập luận và báo cáo nào của đề giúp giải quyết điểm đó.
5. Trong ca SEMANTIC-B, xác định ba cổng bị lỗi hoặc chưa đủ bằng chứng. Có thể lấy kết luận ca chính áp dụng sang ca này không?
6. Trong ca LOSS-C, vì sao gán AM cho C701 không phải khôi phục? Cần loại bằng chứng nào trước khi biết giá trị gốc?
7. Viết ba điều kiện khiến khuyến nghị ca chính phải được xem xét lại. Kết thúc hồ sơ bằng một câu không gây hiểu nhầm rằng có thao tác thật đã được thực hiện.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho 7 bài thực hành</summary>

1. Có căn cứ khuyến nghị xem xét A17 với PKG-A17/ENV-E3/CFG-G7, giữ S5, D06 và hợp đồng JOB-J1. Bằng chứng: EV-READ, EV-WRITE, EV-JOB, EV-IDENTITY. Đây là kết luận ngoại tuyến trong phạm vi fixture.
2. Thiếu O303 và O304: 2 đơn, 7 sản phẩm; O301 mất trạng thái CONFIRMED và revision 2; ghi chú Cửa phụ của O303 cũng không còn. B40 chỉ có 2 đơn/3 sản phẩm thay vì 4 đơn/10 sản phẩm.
3. Hạn mục tiêu là 10:31 UTC cùng ngày giả lập. Chưa thể tuyên bố đạt RTO vì bài chỉ có tài liệu quyết định, không có đo đạc phục hồi thực tế.
4. Tính cộng thêm của cấu trúc không chứng minh hành vi ghi của ứng dụng cũ. EV-WRITE mới cung cấp bằng chứng bảo toàn ghi chú và trạng thái, cùng tính hợp lệ của bản ghi mới trên S5 trong đề.
5. Đọc FAIL vì hiểu sai ON_HOLD; ghi UNKNOWN và có nguy cơ ghi sai; tác vụ FAIL vì JOB-J2 không được worker A21 hỗ trợ. Hai ca độc lập, không chuyển PASS giữa chúng.
6. DAY có thể xuất phát từ AM hoặc PM. Cần nguồn gốc theo định danh đủ tin cậy, đủ mốc thời gian và có đánh giá cập nhật sau đó; không thể tự suy ra từ một giá trị hiện tại.
7. Ví dụ: xuất hiện trạng thái mới; có thông điệp khác JOB-J1; định danh gói/môi trường không khớp hoặc thiếu bằng chứng ghi bảo toàn. Câu kết phù hợp: “Đã hoàn tất hồ sơ phân tích fixture; chưa triển khai, khôi phục hoặc thay đổi dữ liệu nào.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã commit không đủ để định danh môi trường của ứng viên quay lui?
2. Cổng FAIL khác UNKNOWN ở điểm nào? Có thể mặc định một trong hai thành PASS để hoàn tất hồ sơ không?
3. Một bên nhận mới đọc được thông điệp cũ có chứng minh bên nhận cũ đọc được thông điệp mới không? Vì sao?
4. Nếu một thông báo đã được gửi ra ngoài phạm vi dữ liệu chính, việc đổi lại bản ghi nội bộ có thu hồi được tác động ấy không?
5. Một trang trả phản hồi thành công đã đủ bằng chứng kết thúc phục hồi chưa? Nêu ít nhất hai lớp bằng chứng còn cần xem xét.

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án cho 5 câu hỏi tự kiểm tra</summary>

1. Commit nhận diện nguồn, chưa nhận diện đủ gói đã đóng, phiên bản Python, tập phụ thuộc và cấu hình. Các thành phần E/C khác nhau có thể làm hành vi khác nhau, nên cần liên kết gói với môi trường đã được xác định.
2. FAIL là có dữ kiện cho thấy tiêu chí không đạt; UNKNOWN là chưa đủ bằng chứng để kết luận. Cả hai đều không phải PASS, nên phải ghi lý do loại hoặc khoảng trống bằng chứng thay vì hợp thức hóa ứng viên.
3. Không, vì tương thích có hướng. Bên nhận mới có thể hỗ trợ cả hai hợp đồng trong khi bên nhận cũ chỉ biết hợp đồng cũ; cần bằng chứng đúng tổ hợp gửi/nhận và thông điệp đang chờ.
4. Không thể mặc định thu hồi: nơi nhận có thể đã ghi nhận hoặc thực hiện hành động dựa trên thông báo. Hồ sơ cần nêu tác động ngoài phạm vi và nhu cầu đối soát riêng, không coi dữ liệu nội bộ là toàn bộ trạng thái nghiệp vụ.
5. Chưa đủ, vì phản hồi thành công không chứng minh dữ liệu và ý nghĩa nghiệp vụ đúng. Cần xem cả định danh/trường quan trọng của dữ liệu, hợp đồng và công việc nền, cùng phạm vi thời gian quan sát đã xác định; bài ngoại tuyến chỉ định nghĩa bằng chứng cần có, không cung cấp xác nhận vận hành.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi phạm vi giả lập, UTC và mốc 10:06; không suy từ lỗi giao diện sang khẳng định dữ liệu thật đúng.
- [ ] Ứng viên được nhận diện bằng A17 / PKG-A17 / ENV-E3 / CFG-G7, không chỉ một nhãn stable hoặc mã nguồn.
- [ ] Ma trận tách đọc, ghi bảo toàn và JOB-J1; mỗi PASS dẫn báo cáo EV-* đúng phạm vi, thiếu báo cáo ghi UNKNOWN.
- [ ] Danh mục bảo toàn liệt kê đủ O301, O302, O303, O304 và tổng 10 sản phẩm.
- [ ] Điều kiện dữ liệu kiểm tra riêng O301 ở CONFIRMED, revision 2 và ghi chú Cửa phụ của O303, không chỉ kiểm tổng.
- [ ] Lý do loại B40 nêu 2 đơn / 7 sản phẩm bị thiếu, cập nhật O301 bị mất và khoảng lùi 26 phút vượt mục tiêu 5 phút.
- [ ] SEMANTIC-B và LOSS-C được phân tích độc lập; không chuyển PASS của ca chính sang hợp đồng khác hoặc đoán giá trị gốc C701.
- [ ] Hạn RTO mục tiêu 10:31 UTC được tách khỏi kết quả đo thực tế; hồ sơ không tuyên bố đã đạt phục hồi.
- [ ] Có vai trò lập/rà soát trong bài tập, điều kiện xem xét lại và danh sách bằng chứng kết thúc; các vai trò không được tự cấp quyền thực thi.
- [ ] Kết luận nêu chỉ hoàn tất tài liệu; không có lệnh, thông tin đăng nhập, địa chỉ dịch vụ hay yêu cầu triển khai, migration hoặc phục hồi thật.

## 11. Những nguyên tắc cần giữ

- Quay lui ứng dụng không phải quay ngược thời gian của dữ liệu.
- Tương thích cần bao phủ cả đọc, ghi, ý nghĩa nghiệp vụ và công việc đang chờ.
- Bản cũ từng tốt không đồng nghĩa bản cũ an toàn trên trạng thái mới.
- Dữ liệu hợp lệ sau phát hành là tài sản cần bảo toàn, không phải chướng ngại để quay lui cho nhanh.
- Có thao tác đảo hoặc bản sao lưu không đồng nghĩa đã biết cách phục hồi thông tin đúng và đủ.
- Kết luận tốt có thể là “không chọn quay lui ứng viên này” hoặc “chưa đủ bằng chứng”.
- Một hồ sơ quyết định hoàn chỉnh vẫn khác với một lần phục hồi đã được xác nhận.

Các chi tiết thư viện/hệ dữ liệu trong bài được giới hạn theo **Django 5.2** và **PostgreSQL 17** tại các nguồn chính thức đã dẫn. Các phiên bản A17/A18, lược đồ S4/S5 và mọi báo cáo EV-* là nhãn học tập tự tạo, không mô tả hành vi mặc định của Django, PostgreSQL hay một công cụ triển khai cụ thể.

## Tài liệu tham khảo

- [Django 5.2 – Migration Operations](https://docs.djangoproject.com/en/5.2/ref/migration-operations/): Tra cứu giới hạn đảo của RunPython và RemoveField để phân biệt đảo cấu trúc với khôi phục thông tin đã mất.
- [Django 5.2 – Migrations](https://docs.djangoproject.com/en/5.2/topics/migrations/): Tra cứu mô hình lịch sử lược đồ, migration dữ liệu và model lịch sử khi đánh giá quan hệ giữa phiên bản ứng dụng và trạng thái dữ liệu.
- [PostgreSQL 17 – Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/17/continuous-archiving.html): Tra cứu phạm vi toàn cụm, bản sao nền và tính liên tục của WAL để đọc đúng bằng chứng ứng viên phục hồi, không dùng làm bài thực thi khôi phục.
