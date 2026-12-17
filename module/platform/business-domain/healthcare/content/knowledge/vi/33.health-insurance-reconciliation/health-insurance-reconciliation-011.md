# Thực hành bảng kê giả lập có phần bảo hiểm từ chối và xác nhận bên chịu chênh lệch

> **Trọng tâm bài học:** Tách kiểm tra chênh lệch điểm khỏi kiểm tra nhãn nhóm và phiên bản, rồi ghi rõ từng phần khớp, thiếu hoặc không khớp với đầu vào lớp học đã phê duyệt. **Nguyên tắc cốt lõi:** Chỉ xác minh siêu dữ liệu được cấp, giữ nguyên nguồn và giữ chờ khi thiếu căn cứ; không suy trách nhiệm của người bệnh hoặc bất kỳ bên nào từ nhánh từ chối hay từ chênh lệch quan sát được.

## Mục tiêu học tập

- Phân biệt phép tính chênh lệch điểm với kết luận về bên chịu trách nhiệm.
- Đối chiếu từng nhãn nhóm với đúng phiên bản đầu vào giả lập đã được người dạy phê duyệt.
- Nhận ra trường hợp thiếu nhãn, sai phiên bản hoặc nhãn không khớp và giữ nguyên tình trạng chờ dữ liệu.
- Giải thích vì sao nhánh phản hồi “từ chối giả lập” không cho phép suy ra người bệnh, cơ sở hay bất kỳ bên nào phải chịu chênh lệch.
- Lập kết quả kiểm tra có thể tái hiện mà không sửa dữ liệu nguồn hoặc tạo tác động tài chính.

## 1. Phạm vi đặc biệt của bài thực hành

> **Đây là bài tập kiểm tra dữ liệu lớp học, không phải công cụ xác định nghĩa vụ chi trả.** Cụm “xác nhận bên chịu chênh lệch” trong tên bài chỉ được sử dụng để đặt câu hỏi phân tích. Trong phạm vi bài này, người học **không xác định bên chịu**, mà kiểm tra xem nhãn nhóm hiển thị đã khớp siêu dữ liệu giả lập được người dạy phê duyệt hay chưa. Khi thiếu hoặc khác đầu vào đã phê duyệt, giữ sai lệch ở trạng thái chờ; không tự suy ra nhãn thay thế.

Toàn bộ mã, bảng và điểm số dưới đây đều được tạo riêng cho lớp học. Điểm là **điểm phi quy đổi**: không có giá trị tiền tệ, không mua bán, không đổi ra tiền hoặc dịch vụ, không dùng thanh toán và không đại diện cho khoản nợ, quyền lợi hay nghĩa vụ của bất kỳ ai. Không có hệ số quy đổi sang tiền.

Bài không áp dụng chính sách bảo hiểm thật; không đánh giá điều kiện hưởng hoặc quyền pháp lý; không cung cấp biểu mẫu, cách lập hay nộp hồ sơ; không hướng dẫn thanh toán, thu tiền, né tránh nghĩa vụ, chẩn đoán hoặc điều trị. Nhãn nhóm chỉ là mã trình bày dữ liệu do người dạy cung cấp, **không phải mã bên trả**. Người học không có phương tiện hoặc quyền để phân bổ, chuyển, lập khoản thu hay thu bất kỳ trách nhiệm tài chính nào.

Trong mô hình vận hành cơ sở y tế, một dòng đối soát có thể phải được đối chiếu với nhiều sự kiện nguồn. Bài tập này thu hẹp phần đó thành một phép kiểm tra chỉ đọc: đối chiếu dòng dữ liệu, tính chênh lệch điểm để kiểm soát số học và xác minh nguồn của nhãn nhóm. Từ kết quả kiểm tra đến một quyết định thực tế là một ranh giới mà bài học **không đi qua**.

## 2. Các đối tượng phải tách biệt trước khi đối chiếu

Không dùng một mã duy nhất cho mọi đối tượng trong quy trình. Trong bài tập lớp học, các mã dưới đây chỉ giúp nhận diện loại đối tượng, không chứa dữ liệu cá nhân hoặc thông tin chuyên môn y khoa.

| Đối tượng | Ví dụ mã giả lập | Ý nghĩa trong bài tập | Không được coi là |
|---|---|---|---|
| Hồ sơ người bệnh | `H7A` | Một đối tượng nhận diện trong bộ dữ liệu giả lập | Lịch hẹn hoặc lượt khám |
| Lịch hẹn | `A7A` | Một sự kiện đặt chỗ giả lập | Bằng chứng đã có lượt khám |
| Lượt khám | `V7A` | Một lần tiếp nhận giả lập | Toàn bộ lịch sử của hồ sơ |
| Chỉ định dịch vụ | `O7A` | Một đối tượng yêu cầu trong chuỗi nghiệp vụ mô phỏng | Kết quả hoặc kết luận về điểm |
| Kết quả | `Z7A` | Một đối tượng đầu ra giả lập có phiên bản | Bản ghi quyết định bên chịu |
| Dòng bảng kê lớp học | `D71` | Đơn vị dùng để kiểm tra các số và siêu dữ liệu được cấp | Hóa đơn, yêu cầu chi trả hoặc khoản nợ |

Các liên kết giữa những đối tượng này chỉ được đọc từ đầu vào của người dạy. Không suy liên kết từ tên gần giống, mã cùng hậu tố hoặc số điểm bằng nhau. Việc một lịch hẹn bị trùng không chứng minh rằng hai dòng bảng kê là một. Việc hai hồ sơ được xác định cần xem xét gộp không cho phép gộp các dòng điểm, nhãn nhóm hay phiên bản kết quả.

Trong phần tính toán sau, người dạy đã cấp năm dòng độc lập. Không cần và không được truy tìm dữ liệu người bệnh thật để bổ sung cho bài.

## 3. Hợp đồng dữ liệu của bộ đề

### 3.1. Ba nguồn đọc riêng biệt

Bộ đề có ba thành phần do người dạy cung cấp:

1. **Bảng số liệu `S6`**: chứa điểm đầu vào, điểm phản hồi và mã nhánh phản hồi cho từng dòng.
2. **Ảnh chụp hiển thị `T6`**: cho biết nhãn nhóm và phiên bản nguồn mà màn hình mô phỏng đang hiển thị. Đây là đối tượng cần kiểm tra, không mặc nhiên là đúng.
3. **Chỉ mục được phê duyệt `M6`, phiên bản `v2`**: chứa siêu dữ liệu nhãn nhóm được phép dùng làm chuẩn đối chiếu trong lớp học. Việc phê duyệt này chỉ xác nhận bộ đầu vào của bài tập, không phải phê duyệt nghĩa vụ hay giao dịch.

Người học không sửa ba nguồn trên. Kết quả làm bài là một bảng quan sát độc lập ghi **khớp, thiếu hoặc không khớp**. Không có thao tác ghi ngược nhãn nhóm lên hệ thống, lựa chọn bên trả hoặc tạo khoản thu.

Nếu thiếu một trong ba thành phần, không tự khôi phục bằng trí nhớ hoặc sao chép từ bộ đề khác. Ghi rõ thành phần thiếu và chờ người dạy cấp đầu vào giả lập đã phê duyệt.

### 3.2. Quy ước trường và mã

| Trường | Quy ước riêng của bộ đề |
|---|---|
| `line_id` | Mã dòng duy nhất trong bộ đề này |
| `p` | Điểm đầu vào lớp học, là số nguyên không âm |
| `q` | Điểm phản hồi lớp học, là số nguyên không âm và không lớn hơn `p` trong bộ đề này |
| `branch` | Mã nhánh phản hồi do người dạy đặt |
| `display_group` | Nhãn nhóm đang thấy trong ảnh chụp `T6`; không phải bên chịu |
| `display_version` | Phiên bản nguồn mà ảnh chụp tự khai báo cho nhãn đang hiển thị |
| `approved_group` | Nhãn nhóm trong chỉ mục `M6`; chỉ có giá trị làm chuẩn khi dòng đó có đầu vào đã phê duyệt |
| `approved_version` | Phiên bản của đầu vào nhãn nhóm dùng để đối chiếu |
| `delta` | Chênh lệch điểm số học `p - q`; không phải số tiền phải trả |

Các mã dưới đây là mã mờ của bài tập, không phải mã tiêu chuẩn hay mã của một tổ chức thực:

- `X4`: một nhánh phản hồi của bộ đề, không có ý nghĩa xác định bên chịu.
- `X9`: nhánh được người dạy đặt tên là **“từ chối giả lập”**. Tên này không biểu thị một quyết định bảo hiểm thật và không chứa thông tin về bên chịu chênh lệch.
- `K7`, `K9`, `K4`: nhãn nhóm trình bày. Không có bảng quy đổi các mã này sang người bệnh, cơ sở, đơn vị bảo hiểm hoặc bất kỳ chủ thể có nghĩa vụ nào.
- `∅`: dữ liệu không được cấp; không phải điểm không, không phải nhóm mặc định.

Không có quy tắc `branch → group`. Mọi cách tự nối nhánh phản hồi với nhãn nhóm đều nằm ngoài hợp đồng dữ liệu của bài.

### 3.3. Ba kết quả kiểm tra siêu dữ liệu

Để tránh nhầm với trạng thái tài chính, bảng làm bài dùng các mã kiểm tra riêng:

| Mã kết quả | Diễn giải | Giới hạn của kết luận |
|---|---|---|
| `E2` | Nhãn và phiên bản hiển thị khớp đầu vào được người dạy phê duyệt | Chỉ khẳng định tính khớp của siêu dữ liệu |
| `E8` | Chưa có đầu vào nhãn nhóm được phê duyệt cho dòng đó | Giữ chờ, không tự đặt nhãn |
| `E9` | Hiển thị khác nhãn hoặc khác phiên bản so với chuẩn được cấp | Giữ chờ, không tự thay nhãn |

`E2` không có nghĩa là “được thu”, “phải trả”, “đã giải quyết trách nhiệm” hoặc “chênh lệch đã được phân bổ”. `E8` và `E9` chỉ là kết quả kiểm tra học tập; không phải quyết định bác bỏ hoặc chấp nhận quyền lợi của ai.

## 4. Đề thực hành: năm dòng có hai nhánh từ chối giả lập

### 4.1. Bảng số liệu `S6`

Đây là dữ liệu số học đầy đủ cho bài. Tất cả giá trị là điểm phi quy đổi.

| `line_id` | `p` | `q` | `branch` |
|---|---:|---:|---|
| `D71` | 120 | 90 | `X4` |
| `D72` | 80 | 0 | `X9` |
| `D73` | 50 | 35 | `X4` |
| `D74` | 70 | 0 | `X9` |
| `D75` | 60 | 60 | `X4` |

### 4.2. Ảnh chụp hiển thị `T6`

| `line_id` | `display_group` | `display_version` |
|---|---|---|
| `D71` | `K7` | `v2` |
| `D72` | `∅` | `∅` |
| `D73` | `K7` | `v1` |
| `D74` | `K4` | `v2` |
| `D75` | `K9` | `v2` |

### 4.3. Chỉ mục `M6`, phiên bản `v2`, do người dạy phê duyệt

Cột “đầu vào đã phê duyệt” cho biết có được phép dùng cặp nhãn/phiên bản làm chuẩn của bài tập hay chưa. Dòng chưa được cấp đầu vào vẫn được liệt kê để người học nhìn thấy khoảng trống; không được hiểu khoảng trống là một nhãn được phê duyệt.

| `line_id` | Đầu vào nhãn nhóm đã phê duyệt | `approved_group` | `approved_version` |
|---|---|---|---|
| `D71` | Có | `K7` | `v2` |
| `D72` | Chưa có | `∅` | `∅` |
| `D73` | Có | `K9` | `v2` |
| `D74` | Có | `K4` | `v2` |
| `D75` | Có | `K9` | `v2` |

### 4.4. Nhiệm vụ của người học

1. Kiểm tra đủ mã dòng và tính duy nhất của từng mã trong ba bảng.
2. Tính `delta` cho từng dòng và kiểm tra tổng điểm toàn bộ bộ đề.
3. Đối chiếu nhãn **và** phiên bản hiển thị với `M6` để điền `E2`, `E8` hoặc `E9`.
4. Nêu cụ thể dòng nào phải giữ chờ và thiếu hoặc khác dữ liệu nào.
5. Giải thích vì sao hai dòng có cùng mã nhánh `X9` không cho phép suy ra cùng một bên chịu, cùng một nhãn nhóm hoặc cùng một hướng xử lý.
6. Viết một kết luận tối đa ba câu, không chứa quyết định phân bổ trách nhiệm.

Không cộng điểm theo nhãn nhóm rồi gọi đó là phần của một bên. Không tạo cột “ai trả”, “chuyển cho”, “cần thu” hoặc các cột có tác dụng tương đương. Sản phẩm chỉ gồm phép tính toàn bộ bảng, so sánh siêu dữ liệu và ghi nhận điều kiện chờ.

## 5. Trình tự kiểm tra chỉ đọc

```mermaid
flowchart TD
    A["Nhận S6, T6 và M6 do người dạy cấp"] --> B{"Đủ nguồn và nhận diện được phiên bản?"}
    B -- Không --> C["Ghi thiếu đầu vào và giữ chờ"]
    B -- Có --> D["Kiểm tra mã dòng và miền giá trị điểm"]
    D --> E{"Dữ liệu số học hợp lệ theo bộ đề?"}
    E -- Không --> F["Ghi lỗi dữ liệu và giữ chờ phép tính bị ảnh hưởng"]
    E -- Có --> G["Tính chênh lệch điểm p trừ q"]
    G --> H{"Có đầu vào nhãn nhóm đã phê duyệt?"}
    H -- Không --> I["Ghi E8, không suy nhãn"]
    H -- Có --> J{"Nhãn và phiên bản hiển thị cùng khớp?"}
    J -- Không --> K["Ghi E9, giữ nguyên ảnh chụp và chờ đầu vào được phê duyệt"]
    J -- Có --> L["Ghi E2: chỉ xác minh siêu dữ liệu"]
    I --> M["Lưu kết quả quan sát lớp học, không tác động tài chính"]
    K --> M
    L --> M
```

### Bước 1. Khóa phạm vi của bộ đề

Ghi nhận đang đối chiếu `S6`, `T6` và `M6/v2`. Trong bài tập, “khóa phạm vi” chỉ có nghĩa là nêu rõ nguồn dùng để làm bài, không phải khóa một tài khoản hay khóa quyền lợi.

Kiểm tra mỗi mã `D71` đến `D75` xuất hiện đúng một lần trong từng bảng. Nếu một mã có hai bản ghi cạnh tranh, chưa có căn cứ chọn bản ghi nào đúng. Không lấy dòng có điểm lớn hơn, nhãn thuận mắt hơn hoặc phiên bản tự khai cao hơn để thay cho việc làm rõ đầu vào.

### Bước 2. Kiểm tra số trước khi cộng

Với bộ đề này, `p` và `q` phải được cấp dưới dạng số nguyên không âm, đồng thời `q ≤ p`. Kiểm tra này là một quy ước của bài, không phải phát biểu về mọi hệ thống thực tế.

Số `0` của `q` ở `D72` và `D74` là dữ liệu có thật trong bộ đề, nên có thể tính chênh lệch. Ngược lại, nếu một biến thể bài tập để trống `q`, không được tự đổi ô trống thành `0`. Khi chưa đủ số, ghi “chưa tính được”, không lén đưa dòng đó vào tổng đã kiểm tra.

### Bước 3. Tính chênh lệch nhưng chưa gắn ý nghĩa trách nhiệm

Công thức duy nhất cho phần số học:

```text
delta = p - q
```

Đây là phép so sánh giữa hai số do người dạy cấp. `delta > 0` cho thấy hai giá trị khác nhau trong bộ đề. Nó không cho biết chênh lệch có phải khoản phải thu, có hợp lệ hay bên nào chịu.

### Bước 4. Đối chiếu nguồn nhãn nhóm

Với từng dòng, hỏi lần lượt:

- `M6/v2` có đầu vào nhãn nhóm đã phê duyệt cho dòng này không?
- Nếu có, nhãn trong `T6` có bằng nhãn trong `M6` không?
- Phiên bản tự khai trong `T6` có đúng phiên bản đã được cấp cho dòng không?

Chỉ khi cả nhãn và phiên bản cùng khớp mới ghi `E2`. Không dùng `branch`, số điểm, `delta` hoặc nhãn của dòng lân cận để bù một điều kiện chưa đạt.

### Bước 5. Giữ chờ phần chưa đủ căn cứ

Với `E8`, nêu rõ chưa có đầu vào được phê duyệt. Với `E9`, nêu rõ khác nhãn, khác phiên bản hoặc cả hai. Giữ nguyên bằng chứng của ảnh chụp cũ. Không tự chỉnh ảnh chụp, không sửa chuẩn đối chiếu và không biến nhãn của chuẩn thành một thao tác ghi lại dữ liệu.

Khi người dạy cấp một bộ đầu vào giả lập mới đã phê duyệt và một ảnh chụp mới, có thể thực hiện **một lượt kiểm tra chỉ đọc mới**. Kết quả lượt cũ vẫn phản ánh nguồn cũ; không được xóa lịch sử để tạo cảm giác chưa từng có sai lệch.

### Bước 6. Kết luận đúng mức chứng cứ

Kết luận cần tách ba điều: kết quả số học, kết quả kiểm tra siêu dữ liệu và các điểm còn chờ. Không được thêm một quyết định về bên chịu vào cuối bảng chỉ vì đã hoàn thành phép cộng.

## 6. Sản phẩm mẫu: kiểm tra đầu-cuối bộ đề

Kịch bản bắt đầu khi người dạy cấp `S6`, `T6` và `M6/v2` ở phần 4. Người học thực hiện sáu bước chỉ đọc ở phần 5, tạo bảng quan sát từng dòng, tổng điểm, ghi nhận phần chờ và kết luận giới hạn ở dữ liệu lớp học. Sản phẩm hoàn chỉnh cùng tiêu chí nghiệm thu nằm dưới đây; hãy hoàn thành phần 4 trước khi mở lời giải.

<details>
<summary>Lời giải số học và kiểm tra siêu dữ liệu</summary>

### 6.1. Kết quả từng dòng

| Dòng | `p` | `q` | `delta` | Kiểm tra | Căn cứ quan sát |
|---|---:|---:|---:|---|---|
| `D71` | 120 | 90 | 30 | `E2` | `K7/v2` hiển thị khớp `K7/v2` đã phê duyệt |
| `D72` | 80 | 0 | 80 | `E8` | Chưa có đầu vào nhãn nhóm được phê duyệt; ô trống không phải nhóm |
| `D73` | 50 | 35 | 15 | `E9` | Hiển thị `K7/v1`, khác cả nhãn và phiên bản so với `K9/v2` |
| `D74` | 70 | 0 | 70 | `E2` | `K4/v2` hiển thị khớp `K4/v2` đã phê duyệt |
| `D75` | 60 | 60 | 0 | `E2` | `K9/v2` hiển thị khớp `K9/v2` đã phê duyệt |

Có ba dòng `E2`, một dòng `E8` và một dòng `E9`. Đây là số lượng kết quả kiểm tra, không phải số lượng dòng được phép thu hoặc được phân bổ trách nhiệm.

### 6.2. Kiểm tra tổng toàn bộ bộ đề

```text
Tổng p     = 120 + 80 + 50 + 70 + 60 = 380 điểm
Tổng q     =  90 +  0 + 35 +  0 + 60 = 185 điểm
Tổng delta =  30 + 80 + 15 + 70 +  0 = 195 điểm
Kiểm tra   = 380 - 185 = 195 điểm
```

Tổng số học khớp không làm cho toàn bộ siêu dữ liệu trở nên đúng. Dù tổng `195` đã kiểm tra được, `D72` vẫn thiếu đầu vào và `D73` vẫn không khớp. Không sử dụng `195` làm số tiền, khoản cần thu hoặc cơ sở chọn bên chịu.

### 6.3. Hai dòng `X9`

`D72` và `D74` cùng thuộc nhánh từ chối giả lập `X9`, nhưng chỉ `D74` có nhãn nhóm được phê duyệt và khớp ảnh chụp. `D72` phải giữ chờ do thiếu đầu vào. Sự khác nhau này chỉ chứng minh rằng cần kiểm tra nguồn của từng dòng; nó không chứng minh `K4` là bên chịu hay cho phép sao chép `K4` sang `D72`.

Đặc biệt, không được kết luận “phản hồi từ chối nên người bệnh chịu”, “cơ sở chịu” hoặc “chuyển sang bên khác”. Bộ đề không cấp căn cứ hoặc phương tiện để đưa ra bất kỳ kết luận nào như vậy.

### 6.4. Mẫu kết luận đúng phạm vi

“Bộ đề `S6` có chênh lệch số học tổng cộng 195 điểm phi quy đổi. Đối chiếu `T6` với `M6/v2` cho ba dòng khớp siêu dữ liệu, `D72` thiếu đầu vào nhãn nhóm được phê duyệt và `D73` khác nhãn cùng phiên bản nên hai dòng này giữ chờ. Kết quả không xác định hoặc chuyển bất kỳ trách nhiệm chi trả nào.”

### 6.5. Các lựa chọn thiết kế và lý do

1. **Giữ ba nguồn riêng:** `S6` phục vụ số học, `T6` là ảnh chụp được kiểm tra, `M6/v2` là chuẩn nhãn do người dạy phê duyệt. Tách nguồn giúp phát hiện `D73` khác chuẩn, thay vì coi màn hình tự khai là bằng chứng đúng.
2. **Tách kết quả số khỏi siêu dữ liệu:** `D72` tính được 80 điểm nhưng vẫn là `E8`. Nếu chỉ có một cờ “đúng”, phép cộng hợp lệ dễ che khuất đầu vào còn thiếu.
3. **So cặp nhãn–phiên bản, không so nhãn đơn lẻ:** Cặp này xác định điều đã quan sát trong đúng lượt kiểm tra. Việc nhãn giống nhau nhưng phiên bản khác vẫn là `E9`, không được tự chọn bản cao hơn.
4. **Không sửa nguồn và không có trường phân bổ:** Bảng quan sát chỉ ghi căn cứ, mã kiểm tra và điều kiện chờ. Thiết kế này giữ được bằng chứng của `D72`, `D73` và không tạo đường từ điểm lớp học sang quyết định trách nhiệm hoặc khoản thu thật.

### 6.6. Tiêu chí nghiệm thu sản phẩm mẫu

Các tiêu chí sau chỉ nghiệm thu bài làm lớp học, không phải thủ tục bảo hiểm hay mẫu xác nhận nghĩa vụ.

| Mã | Cho trước (Given) | Khi (When) | Kết quả phải quan sát được (Then) |
|---|---|---|---|
| `C2` | Năm mã dòng xuất hiện duy nhất, số đúng miền giá trị của `S6` | Kiểm tra từng dòng và tổng | Có đủ năm chênh lệch, tổng `p = 380`, `q = 185`, `delta = 195` điểm phi quy đổi; không cộng theo nhãn để gán cho bên nào |
| `C3` | `D71`, `D74`, `D75` có nhãn và phiên bản khớp chuẩn | Đối chiếu từng cặp | Ba dòng là `E2`; mô tả chỉ là khớp siêu dữ liệu, không phải xác nhận bên chịu |
| `C4` | `D72` có `q = 0` nhưng chưa có đầu vào nhãn được phê duyệt | Kiểm tra số và nguồn nhãn riêng | Chênh lệch 80 điểm và `E8` cùng tồn tại; ghi thiếu đầu vào, không suy nhãn từ `X9` |
| `C5` | `D73` hiển thị `K7/v1`, chuẩn là `K9/v2` | So sánh nhãn và phiên bản | Ghi `E9` do khác cả hai, giữ nguyên ảnh chụp và chờ nguồn mới; không chép chuẩn đè lên ảnh chụp |

Kết thúc lượt này, sản phẩm gồm bảng ở 6.1, phép kiểm tổng ở 6.2, giải thích ngoại lệ ở 6.3 và kết luận ở 6.4. Hai điểm chờ vẫn được giữ nguyên; hoàn thành bài làm không có nghĩa là đã giải quyết sai lệch nguồn hay xác nhận trách nhiệm chi trả.

</details>

## 7. Cách ghi nhận sai lệch mà không tạo quyết định chi trả

Một ghi nhận tốt đủ để người dạy tái hiện lỗi trong bộ đề, nhưng không chứa thao tác tác động đến bên thứ ba.

Ví dụ ghi nhận cho `D73`:

```text
Nguồn số: S6
Ảnh chụp: T6
Chuẩn đầu vào lớp học: M6/v2
Dòng: D73
Quan sát hiển thị: K7/v1
Quan sát chuẩn đã phê duyệt: K9/v2
Kết quả kiểm tra: E9
Lý do: khác nhãn và khác phiên bản
Điều kiện tiếp tục: có bộ đầu vào giả lập đã phê duyệt và ảnh chụp
để thực hiện lượt so sánh mới; không sửa hay ghi đè lượt hiện tại.
Giới hạn: không xác định bên chịu, không phát sinh khoản thu.
```

Đây không phải biểu mẫu bảo hiểm, mẫu nộp hồ sơ hoặc chỉ dẫn xử lý một vụ việc thật. Chỉ dùng trong bài tập với các mã mờ đã cấp.

Với `D72`, không viết “thiếu bên trả”. Cách diễn đạt đúng là “thiếu đầu vào nhãn nhóm được phê duyệt”. Cách thứ nhất đã ngầm biến nhãn nhóm thành chủ thể phải trả; cách thứ hai mô tả đúng điều còn thiếu trong dữ liệu lớp học.

## 8. Kiểm chứng khi có sự kiện nghiệp vụ liên quan

Bảng dưới đây đưa các tình huống quen thuộc của vận hành y tế vào vai trò **kiểm tra nguồn**, không đưa ra cách quyết định hoặc thu hồi tiền. Mỗi tình huống là một biến thể độc lập của bài tập, không cộng dồn vào năm dòng ở phần 4.

| Tình huống giả lập do người dạy thông báo | Điều cần kiểm tra trong bộ đầu vào | Điểm dừng bắt buộc |
|---|---|---|
| Một lịch hẹn có dấu hiệu trùng | Có đầu vào đã phê duyệt xác nhận dòng nào thuộc ảnh chụp nào hay chưa; lịch hẹn vẫn khác lượt khám | Không tự xóa, gộp hoặc cộng các dòng điểm chỉ vì lịch hẹn giống nhau |
| Hai hồ sơ được đưa vào quy trình xem xét gộp | Có dữ liệu giả lập được người có vai trò phù hợp trong kịch bản phê duyệt và giữ liên kết nguồn cũ hay chưa | Không thực hiện gộp; không suy rằng nhãn nhóm hoặc các dòng điểm tự chuyển theo hồ sơ |
| Kịch bản mô phỏng báo một dịch vụ bị hủy sau mốc thu giả định | Có ảnh chụp mới và đầu vào đã phê duyệt cho bài tập hay chưa | Không tính hay thực hiện hoàn tiền; không tự sửa điểm hoặc chọn bên chịu |
| Một kết quả được đính chính sang phiên bản mới | Mã đối tượng kết quả, quan hệ phiên bản và nguồn ảnh chụp có được cấp rõ hay chưa | Không lấy bản kết quả mới làm căn cứ tự thay nhãn nhóm; không diễn giải chuyên môn y khoa |
| Người học không được cấp một phần dữ liệu | Phần dữ liệu được phép đọc có đủ để so sánh không | Không tìm hồ sơ thật hoặc mở rộng truy cập; ghi thiếu đầu vào và giữ chờ |

Một sự kiện nghiệp vụ có thể làm ảnh chụp hiện tại không còn đủ để kết luận về dữ liệu của bài. Nó không phải lệnh tự động thay một nhãn nhóm hoặc phân bổ lại chênh lệch. Với mọi biến thể, người học chỉ tiếp tục khi được cấp đầu vào giả lập đã phê duyệt phù hợp, rồi kiểm tra lại tính khớp trên một lượt quan sát mới.

## Lỗi thường gặp và cách sửa

| Lỗi trong bài làm | Vì sao không đạt | Cách làm đúng trong phạm vi bài |
|---|---|---|
| Thấy `X9` rồi gọi chênh lệch là “phần người bệnh chịu” | Suy nghĩa vụ từ mã phản hồi; bộ đề không chứa căn cứ đó | Chỉ ghi nhánh `X9`, tính số học nếu đủ số và kiểm tra nhãn với nguồn đã phê duyệt |
| Dùng `K4` của `D74` cho `D72` vì cùng `X9` | Tự tạo quy tắc nhánh–nhóm không có trong đầu vào | Giữ `D72` ở `E8` |
| Đổi ô nhãn trống thành một nhóm mặc định | `∅` là thiếu dữ liệu, không phải nhóm | Ghi thiếu đầu vào được phê duyệt, không tự điền |
| Thấy tổng khớp nên cho tất cả dòng là đúng | Tổng không kiểm tra được nguồn nhãn hoặc phiên bản | Báo riêng kiểm tra số học và kiểm tra siêu dữ liệu |
| Nhãn đúng nhưng bỏ qua phiên bản | Không thể chứng minh dùng đúng đầu vào của lượt kiểm tra | Đối chiếu cả nhãn và phiên bản |
| Sao chép `K9/v2` vào ảnh chụp cũ của `D73` | Biến kiểm tra chỉ đọc thành sửa dữ liệu, làm mất bằng chứng sai lệch | Giữ ảnh chụp cũ; chỉ so sánh lại khi người dạy cấp nguồn mới phù hợp |
| Gọi `E2` là đã xác nhận bên chịu | Vượt quá ý nghĩa của kết quả kiểm tra | Viết rõ “khớp siêu dữ liệu nhãn nhóm” |
| Đưa 195 điểm vào thông báo thu hoặc hoàn | Điểm phi quy đổi không có giá trị tài chính; bài không có thao tác này | Giữ kết quả trong sản phẩm học tập |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với `S6`; không cộng dồn điểm giữa các bài. Mọi dữ kiện mới đều là đầu vào giả lập do người dạy cấp, dùng các quy ước mã và điểm phi quy đổi ở phần 3.

### Bài A. Cùng nhãn nhưng sai phiên bản

Người dạy cấp một biến thể độc lập, chỉ có một dòng `D81`:

- `p = 45`, `q = 30`, `branch = X9`.
- Ảnh chụp hiển thị `K9/v1`.
- Đầu vào nhãn nhóm đã phê duyệt là `K9/v2`.

Hãy tính chênh lệch điểm, chọn mã kiểm tra và giải thích có được suy ra bên chịu từ `X9` hay không. Không dùng dữ kiện của bộ `S6` để thay thế cho biến thể này.

### Bài B. Thiếu số và thiếu nhãn

Một biến thể độc lập khác có dòng `D82`:

- `p = 55`, `q = ∅`, `branch = X9`.
- Ảnh chụp không có nhãn nhóm.
- Chưa được cấp đầu vào nhãn nhóm đã phê duyệt.

Hãy chỉ ra những kết luận nào chưa thể có. Có được thay `q` bằng `0`, lấy `delta = 55` hoặc gán nhãn từ một dòng `X9` khác không?

### Bài C. Đầu vào mới nhưng ảnh chụp chưa đổi

Trong một biến thể độc lập, người dạy cấp chỉ mục nhãn nhóm mới đã phê duyệt cho `D83` là `K4/v3`. Ảnh chụp được cấp để kiểm tra vẫn hiển thị `K4/v2`. Cả hai nguồn đều có nhận diện rõ ràng. Hãy chọn kết quả kiểm tra và viết điều kiện cần để thực hiện lượt so sánh tiếp theo, không tự sửa ảnh chụp.

### Bài D. Thiết kế kết quả cho một bộ đề mới

Người dạy cấp đủ ba nguồn độc lập `S8`, `T8`, `M8/v4`, mỗi mã xuất hiện đúng một lần trong mỗi nguồn. Bảng dưới chỉ ghép các cột để đọc đề, không làm mất nguồn gốc từng cột; cả hai dòng của `M8/v4` đều có đầu vào nhãn đã phê duyệt.

| Mã dòng | `S8`: `p` | `S8`: `q` | `S8`: `branch` | `T8`: nhãn/phiên bản | `M8/v4`: nhãn/phiên bản |
|---|---:|---:|---|---|---|
| `D84` | 32 | 12 | `X9` | `K7/v4` | `K7/v4` |
| `D85` | 18 | 18 | `X4` | `K9/v3` | `K9/v4` |

Tạo bảng quan sát hai dòng gồm chênh lệch điểm, mã kiểm tra và căn cứ; kiểm tra tổng toàn bộ bộ đề. Viết ba tiêu chí Cho trước–Khi–Thì lần lượt kiểm tra số học, trường hợp khớp và trường hợp sai phiên bản. Kết thúc bằng tối đa hai câu nêu điểm chờ và giới hạn kết luận; không tạo trường phân bổ, chuyển nghĩa vụ hoặc khoản phải thu.

<details>
<summary>Đáp án các bài tập độc lập</summary>

**Bài A:** Chênh lệch là `45 - 30 = 15` điểm phi quy đổi. Kết quả `E9` vì phiên bản không khớp dù nhãn giống nhau. `X9` không cho phép suy ra bên chịu và không làm thay đổi kết quả kiểm tra phiên bản.

**Bài B:** Chưa tính được chênh lệch vì thiếu `q`; không được thay ô trống bằng `0`. Phần nhãn nhóm là `E8` vì chưa có đầu vào được phê duyệt. Không lấy nhãn từ dòng khác và không xác định bên chịu.

**Bài C:** Kết quả là `E9` vì `v2` không khớp `v3`. Giữ nguyên ảnh chụp hiện tại và kết quả lượt kiểm tra. Chỉ thực hiện lượt so sánh mới khi người dạy cấp đầu vào giả lập đã phê duyệt và ảnh chụp phù hợp để kiểm tra; sự hiện diện của một chỉ mục mới không tự làm ảnh chụp cũ trở thành đúng, cũng không tạo quyền sửa hoặc chuyển trách nhiệm.

**Bài D:** Bảng quan sát chỉ gồm các kết quả sau:

| Dòng | `delta` (điểm phi quy đổi) | Kiểm tra | Căn cứ |
|---|---:|---|---|
| `D84` | 20 | `E2` | `K7/v4` khớp chuẩn đã phê duyệt; `X9` không quyết định bên chịu |
| `D85` | 0 | `E9` | Nhãn `K9` khớp nhưng `v3` khác `v4`; chênh lệch bằng không không bỏ được kiểm tra phiên bản |

Tổng `p = 50`, tổng `q = 30`, tổng `delta = 20` điểm và `50 - 30 = 20`. Ba tiêu chí mẫu:

1. Cho trước số của hai dòng hợp lệ và mã duy nhất, khi tính từng dòng rồi kiểm tổng, thì nhận `20`, `0` và tổng `20` điểm phi quy đổi, không gộp theo nhãn nhóm.
2. Cho trước `D84` có `K7/v4` ở cả ảnh chụp lẫn chuẩn đã phê duyệt, khi so cặp nhãn–phiên bản, thì ghi `E2` chỉ với ý nghĩa khớp siêu dữ liệu, bất kể nhánh `X9`.
3. Cho trước `D85` hiển thị `K9/v3` còn chuẩn là `K9/v4`, khi kiểm tra phiên bản, thì ghi `E9`, giữ nguồn cũ và không tự sửa ảnh chụp dù `delta = 0`.

Kết luận mẫu: “`D85` giữ chờ do khác phiên bản; chỉ đối chiếu lại khi được cấp bộ đầu vào giả lập đã phê duyệt và ảnh chụp phù hợp. Tổng 20 điểm cùng các mã kiểm tra không xác định trách nhiệm của người bệnh hay bên nào, không tạo hoặc chuyển khoản thu.”

</details>

## Câu hỏi tự kiểm tra

1. Chênh lệch điểm bằng không có đủ để bỏ kiểm tra nhãn nhóm không?
2. Hai dòng cùng `X9` có thể nhận hai kết quả kiểm tra siêu dữ liệu khác nhau không?
3. Vì sao `D73` là `E9`, còn `D72` là `E8`?
4. Sau khi có ba dòng `E2`, có thể nói ba dòng đã xác định được bên chịu không?
5. Nếu có một ảnh chụp mới nhưng không biết nó dựa trên phiên bản đầu vào nào, nên làm gì?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Không. Phép tính điểm và kiểm tra siêu dữ liệu trả lời hai câu hỏi khác nhau; `D75` vẫn phải kiểm tra nhãn và phiên bản.
2. Có. Trong bộ đề, `D72` là `E8`, còn `D74` là `E2`. Không được dùng nhánh phản hồi để suy nhãn hoặc nghĩa vụ.
3. `D73` có chuẩn đã phê duyệt nhưng hiển thị không khớp. `D72` chưa có đầu vào nhãn nhóm đã phê duyệt để đối chiếu.
4. Không. `E2` chỉ xác minh nhãn cùng phiên bản khớp nguồn giả lập được cấp.
5. Ghi rõ thiếu nhận diện phiên bản, giữ chờ và yêu cầu người dạy bổ sung đầu vào giả lập đã phê duyệt. Không tự chọn một phiên bản hoặc ghi đè kết quả cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ dùng ba nguồn giả lập được cấp cho đúng lượt bài tập.
- [ ] Không lẫn hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và dòng bảng kê.
- [ ] Phân biệt số `0` với dữ liệu chưa được cấp.
- [ ] Kiểm tra tổng điểm và từng dòng, không gộp các biến thể độc lập.
- [ ] Đối chiếu nhãn nhóm lẫn phiên bản với đầu vào người dạy đã phê duyệt.
- [ ] Giữ chờ khi thiếu hoặc khác đầu vào; không tự chọn nhãn thay thế.
- [ ] Giữ nguyên ảnh chụp và kết quả cũ để tái hiện được phép kiểm tra.
- [ ] Không suy trách nhiệm từ nhánh từ chối giả lập `X9`.
- [ ] Không gọi nhãn nhóm là bên trả hoặc gọi điểm là khoản phải thu.
- [ ] Không có phân bổ, chuyển nghĩa vụ, lập khoản thu, thu tiền hay thao tác với dữ liệu thật.

**Điểm cốt lõi:** Một bảng có thể cộng đúng nhưng vẫn thiếu căn cứ dữ liệu. Trong bài thực hành này, hành động đúng là chỉ xác minh điều đã được cấp, giữ sai lệch chờ đầu vào giả lập được phê duyệt và dừng trước mọi kết luận về trách nhiệm thực tế.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây chỉ dùng tra cứu nguồn gốc, chất lượng và phiên bản dữ liệu cho phép kiểm tra nhãn của bài. Chúng không quy định các mã lớp học `X4`, `X9`, `K7`, `K9`, `K4`, `E2`, `E8`, `E9` và không được dùng để suy chính sách, quyền lợi hay trách nhiệm chi trả thực tế. Bài vận dụng ý tưởng kiểm chứng dữ liệu từ các nguồn này; đây không phải quy trình đối soát bảo hiểm theo chuẩn của các tài liệu đó.

1. [W3C — PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/)
   - Tra cứu mô hình nguồn gốc dữ liệu, quan hệ dẫn xuất và bản sửa đổi ở mục 5.2; hỗ trợ giải thích việc giữ liên hệ giữa ảnh chụp cũ và lượt quan sát mới thay vì ghi đè bằng chứng.
2. [W3C — Data on the Web Best Practices](https://www.w3.org/TR/dwbp/)
   - Tra cứu Best Practice 7 về nhận diện phiên bản và Best Practice 8 về lịch sử phiên bản; dùng để phân biệt một nguồn có phiên bản rõ với dữ liệu hiển thị chưa đủ căn cứ đối chiếu.
3. [W3C — Data on the Web Best Practices: Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/)
   - Tra cứu mục 4.1 về phép đánh giá chất lượng gắn với dữ liệu và tiêu chí cụ thể; tham khảo để tách kiểm tra số học khỏi kiểm tra siêu dữ liệu. Đây là Working Group Note, không phải quy định ngành bảo hiểm.
