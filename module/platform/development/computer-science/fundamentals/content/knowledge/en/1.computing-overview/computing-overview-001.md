# Khoa học máy tính nghiên cứu điều gì: thông tin, tính toán và hệ thống

> **Chương: Tổng quan ngành**  
> **Trọng tâm:** Hiểu đối tượng nghiên cứu của khoa học máy tính, cách biểu diễn thông tin, cách thiết kế và đánh giá phép tính, và cách các thành phần phần cứng–phần mềm phối hợp để giải quyết một bài toán thực tế.

Giả sử bạn mở một ứng dụng thư viện, gõ mã sách `000127` rồi nhấn **Tìm kiếm**. Trong tích tắc, ứng dụng hiển thị tên sách, tác giả và số bản còn có thể mượn. Tác vụ tưởng như đơn giản ấy đặt ra nhiều câu hỏi:

- Làm thế nào một mã sách, một dòng chữ tiếng Việt hay số lượng sách được biểu diễn bằng dữ liệu trong máy?
- Làm thế nào chương trình tìm đúng cuốn sách giữa hàng triệu bản ghi? Có cách nào tìm nhanh hơn?
- Làm thế nào yêu cầu từ điện thoại đi tới máy chủ, truy vấn dữ liệu, rồi quay lại màn hình một cách an toàn và nhất quán?

Ba nhóm câu hỏi dẫn tới ba trụ cột của khoa học máy tính: **thông tin**, **tính toán** và **hệ thống**. Chúng gắn bó chặt chẽ: muốn tính toán phải biểu diễn dữ liệu; muốn phép tính hữu ích phải tổ chức cho nó chạy trong một hệ thống thực.

## 1. Khoa học máy tính là ngành học về điều gì?

**Khoa học máy tính** (*computer science*) nghiên cứu những gì có thể được biểu diễn, xử lý và tự động hóa bằng tính toán; nghiên cứu phương pháp xây dựng thuật toán, giới hạn của chúng, cũng như các nguyên lý tổ chức hệ thống thực thi. Đối tượng của ngành không chỉ là chiếc máy tính vật lý. Một thuật toán có thể được mô tả bằng ngôn ngữ tự nhiên, sơ đồ, công thức toán hoặc mã nguồn trước khi được chạy trên máy.

Có thể hình dung hành trình từ nhu cầu tới kết quả như sau:

```mermaid
flowchart LR
    A["Bài toán thực tế"] --> B["Mô hình và dữ liệu"]
    B --> C["Thuật toán"]
    C --> D["Chương trình"]
    D --> E["Hệ thống thực thi"]
    E --> F["Kết quả và tác động"]
    F -. "Đánh giá, điều chỉnh" .-> A
```

Ở mỗi chặng, câu hỏi cần trả lời khác nhau:

| Góc nhìn | Câu hỏi cốt lõi | Ví dụ trong ứng dụng thư viện |
| --- | --- | --- |
| **Thông tin** | Đối tượng và ý nghĩa của dữ liệu được mã hóa ra sao? | Mã `000127` phải giữ đủ sáu ký tự, kể cả các số 0 đầu. |
| **Tính toán** | Có quy trình rõ ràng nào biến đầu vào thành đầu ra đúng? | Tìm bản ghi có mã sách trùng yêu cầu. |
| **Hệ thống** | Quy trình chạy ở đâu, dùng tài nguyên nào và phối hợp thế nào? | Trình duyệt gửi yêu cầu tới máy chủ, máy chủ tra cơ sở dữ liệu. |
| **Đánh giá** | Kết quả có đúng, đủ nhanh, an toàn và đáp ứng nhu cầu? | Tìm chính xác, phản hồi kịp thời, không tiết lộ thông tin người mượn. |

Khoa học máy tính có liên hệ với toán học, kỹ thuật máy tính, kỹ nghệ phần mềm và công nghệ thông tin. Ranh giới giữa các lĩnh vực có thể giao nhau: khoa học máy tính đặt nặng nguyên lý, mô hình, thuật toán và khả năng tính toán; kỹ nghệ phần mềm chú trọng quy trình xây dựng và duy trì sản phẩm đáng tin cậy; kỹ thuật máy tính đi sâu vào phần cứng và giao diện phần cứng–phần mềm; công nghệ thông tin thường tập trung vào triển khai và vận hành công nghệ phục vụ tổ chức. **Biết sử dụng máy tính hay viết được một chương trình là kỹ năng quan trọng, nhưng chưa bao quát toàn bộ khoa học máy tính.**

## 2. Thông tin: từ ý nghĩa trong đời thực đến bit trong máy

### 2.1. Phân biệt sự vật, dữ liệu và thông tin

Một cuốn sách có nhiều thuộc tính: mã định danh, tiêu đề, tác giả, năm xuất bản, tình trạng mượn. Chương trình không lưu trực tiếp “cuốn sách ngoài đời”; nó lưu một **mô hình dữ liệu** về cuốn sách.

Ví dụ một bản ghi:

```json
{
  "ma_sach": "000127",
  "tieu_de": "Nhập môn thuật toán",
  "tac_gia": "Nguyễn An",
  "so_ban_con": 2,
  "cho_muon": true
}
```

Ở đây, các ký tự và con số được lưu là **dữ liệu**. Khi đặt trong ngữ cảnh rằng `so_ban_con = 2` biểu thị số bản đang có thể mượn, dữ liệu đó cung cấp **thông tin**. Nếu không định nghĩa rõ “còn” nghĩa là tổng số bản trong kho hay số bản chưa bị mượn, hai người có thể diễn giải cùng một giá trị theo hai cách khác nhau.

Một biểu diễn hữu ích cần xác định cả **giá trị** lẫn **ngữ nghĩa**: tên trường, đơn vị, kiểu dữ liệu, miền giá trị, và quy tắc hợp lệ. Chẳng hạn:

| Trường | Kiểu dữ liệu thích hợp | Ý nghĩa và ràng buộc |
| --- | --- | --- |
| `ma_sach` | Chuỗi ký tự (*string*) | Định danh; `"000127"` khác `"127"` nếu hệ thống quy định mã cố định sáu ký tự. |
| `tieu_de` | Chuỗi Unicode | Tên sách có thể chứa dấu tiếng Việt và nhiều hệ chữ. |
| `so_ban_con` | Số nguyên không âm | Đếm số bản khả dụng; không chấp nhận `-3` hay `1.5`. |
| `cho_muon` | Giá trị logic (*Boolean*) | `true` hoặc `false` theo chính sách thư viện. |

Lựa chọn kiểu dữ liệu là lựa chọn về **ý nghĩa** trước khi là lựa chọn kỹ thuật. Nếu đổi mã sách thành số nguyên, phép chuyển đổi có thể làm mất các số 0 đầu; nếu dùng số thực cho số lượng sách, chương trình có thể chấp nhận một trạng thái vô nghĩa.

### 2.2. Vì sao mọi thứ đều có thể được mã hóa bằng bit?

Máy tính số thông thường lưu trữ và xử lý các trạng thái nhị phân. Một **bit** có hai giá trị `0` hoặc `1`; một **byte** thường gồm 8 bit. Với `n` bit, ta có tối đa `2^n` cấu hình bit khác nhau. Ví dụ, 4 bit biểu diễn được 16 mẫu từ `0000` đến `1111`. Bản thân các mẫu này **không tự mang ý nghĩa**: người thiết kế phải thống nhất cách diễn giải chúng.

Số nguyên dương 13 có thể được viết trong hệ nhị phân là `1101`, bởi vì:

```text
13 = 1×8 + 1×4 + 0×2 + 1×1
   = 1101 (hệ cơ số 2)
```

Đối với văn bản, máy cần **bảng mã**. Unicode gán mã cho ký tự, còn UTF-8 quy định cách mã hóa mã ký tự thành dãy byte. Nhờ đó máy có thể lưu và truyền văn bản tiếng Việt như “thuật toán”. Một ký tự hiển thị không nhất thiết tương ứng đúng một byte hoặc một điểm mã Unicode; vì vậy đếm byte, đếm điểm mã và đếm ký tự người dùng nhìn thấy là ba vấn đề có thể khác nhau.

Ảnh được mô tả bằng các mẫu điểm ảnh, màu sắc và có thể thêm thông tin nén; âm thanh có thể được lấy mẫu thành các giá trị số; thời điểm, vị trí và quan hệ giữa các thực thể cũng có thể được mã hóa theo những cấu trúc xác định. **Biểu diễn là chiếc cầu nối giữa thế giới thực và thao tác tính toán.**

### 2.3. Biểu diễn luôn kéo theo quy ước và giới hạn

Không phải kiểu dữ liệu nào cũng lưu được mọi giá trị một cách chính xác:

- **Số nguyên:** nếu dùng số bit hữu hạn, miền giá trị biểu diễn được cũng hữu hạn; vượt miền có thể gây tràn số tùy ngôn ngữ và môi trường.
- **Số thực dấu phẩy động:** nhiều phân số thập phân, chẳng hạn `0.1`, không có biểu diễn nhị phân hữu hạn chính xác trong kiểu dấu phẩy động thông dụng. Vì thế so sánh kết quả tính toán đôi khi cần dung sai; các phép tính tài chính có thể dùng kiểu thập phân chính xác theo yêu cầu.
- **Văn bản:** hai chuỗi nhìn giống nhau có thể có chuỗi điểm mã Unicode khác nhau. Tìm kiếm hoặc so sánh tên tiếng Việt có thể cần quy tắc chuẩn hóa và đối chiếu phù hợp.
- **Ngày giờ:** giá trị `09:00` thiếu ngữ cảnh về ngày và múi giờ; cùng một mốc thời gian tuyệt đối có thể hiển thị khác nhau ở các múi giờ.
- **Giá trị thiếu:** `null` hoặc “chưa biết” khác với số `0`; một trường chưa nhập không đồng nghĩa số lượng bằng không.

Mọi phép mã hóa đều có chi phí. Nén **không mất dữ liệu** cho phép khôi phục chính xác dữ liệu gốc; nén **có mất dữ liệu** đánh đổi một phần thông tin để giảm kích thước theo mục tiêu sử dụng. Mã hóa ký tự, nén, mã hóa bảo mật (*encryption*) và hàm băm (*hashing*) là những khái niệm khác nhau, phục vụ các mục đích khác nhau; không nên dùng chúng như các từ đồng nghĩa.

### 2.4. Dữ liệu tốt phải gắn với quy tắc kiểm tra

Giả sử thư viện nhập số bản còn là `-1`. Máy hoàn toàn có thể lưu số `-1` nếu kiểu dữ liệu cho phép, nhưng trạng thái ấy vi phạm quy tắc nghiệp vụ. Vì vậy, bên cạnh kiểu dữ liệu cần có **bất biến dữ liệu** (*data invariant*), chẳng hạn:

```text
so_ban_con >= 0
ma_sach là duy nhất đối với mỗi đầu sách theo quy tắc định danh
chỉ cho mượn khi cho_muon = true và so_ban_con > 0
```

Máy tính không tự hiểu điều gì “hợp lý” trong bài toán. Con người phải diễn đạt điều đó thành điều kiện có thể kiểm tra được.

## 3. Tính toán: mô tả chính xác cách biến đầu vào thành đầu ra

### 3.1. Bài toán, thuật toán và chương trình

**Bài toán tính toán** mô tả tập đầu vào, kết quả mong muốn và các điều kiện cần thỏa mãn. **Thuật toán** là một quy trình gồm các bước xác định nhằm giải quyết một lớp trường hợp của bài toán. **Chương trình** là cách hiện thực quy trình ấy bằng một ngôn ngữ lập trình và môi trường chạy cụ thể.

Với bài toán tìm sách theo mã:

- **Đầu vào:** một danh sách bản ghi và mã cần tìm.
- **Đầu ra:** bản ghi có mã tương ứng hoặc thông báo không tìm thấy.
- **Điều kiện đúng:** chỉ trả về bản ghi có mã bằng chính xác mã đầu vào; nếu không có bản ghi phù hợp thì trả về trạng thái không tìm thấy.
- **Giả định:** mã sách là duy nhất và dữ liệu đầu vào tuân theo cấu trúc đã quy định.

Một thuật toán đơn giản là **tìm kiếm tuyến tính**: kiểm tra từng bản ghi theo thứ tự cho đến khi gặp mã cần tìm hoặc đi hết danh sách.

```text
THUẬT TOÁN TÌM_SÁCH(danh_sách, mã_cần_tìm)
    VỚI mỗi sách TRONG danh_sách
        NẾU sách.mã = mã_cần_tìm
            TRẢ VỀ sách
    TRẢ VỀ không_tìm_thấy
```

Hiện thực bằng Python:

```python
def tim_sach_theo_ma(danh_sach, ma_can_tim):
    for sach in danh_sach:
        if sach["ma_sach"] == ma_can_tim:
            return sach
    return None


sach = [
    {"ma_sach": "000126", "tieu_de": "Nhập môn lập trình"},
    {"ma_sach": "000127", "tieu_de": "Nhập môn thuật toán"},
    {"ma_sach": "000128", "tieu_de": "Cơ sở dữ liệu"},
]

ket_qua = tim_sach_theo_ma(sach, "000127")
print(ket_qua["tieu_de"] if ket_qua is not None else "Không tìm thấy")
# Kết quả: Nhập môn thuật toán
```

Đoạn mã cho biết **cách làm**, nhưng lý do nó đúng vẫn cần được giải thích. Trước mỗi vòng lặp, tất cả bản ghi đã kiểm tra đều có mã khác mã cần tìm; nếu gặp bản ghi khớp, ta trả về đáp án; nếu đã kiểm tra hết mà không khớp, kết luận “không tìm thấy” là đúng theo giả định dữ liệu. Cách lập luận dựa trên tính chất luôn được duy trì qua mỗi vòng lặp gọi là **bất biến vòng lặp**.

Thuật toán thường được kỳ vọng có bước thực hiện rõ ràng và kết thúc đối với đầu vào hợp lệ. Trong thực tế còn có chương trình chạy liên tục, chẳng hạn máy chủ chờ yêu cầu; điều đó không làm mất đi khả năng đặc tả và kiểm chứng từng tác vụ mà chương trình xử lý.

### 3.2. Logic là nền móng của quyết định

Máy không “suy đoán” rằng có thể cho mượn sách. Quy tắc được biểu diễn qua các mệnh đề logic:

```text
duoc_muon = cho_muon AND (so_ban_con > 0)
```

| `cho_muon` | `so_ban_con > 0` | `duoc_muon` |
| --- | --- | --- |
| `false` | `false` | `false` |
| `false` | `true` | `false` |
| `true` | `false` | `false` |
| `true` | `true` | `true` |

Các toán tử `AND`, `OR`, `NOT`, phép so sánh và điều kiện rẽ nhánh tạo nền tảng cho kiểm tra tính hợp lệ, phân quyền và thuật toán. Khi nhiều điều kiện tương tác, bảng chân trị, các trường hợp biên và lập luận logic giúp tránh thiếu trường hợp.

### 3.3. Một bài toán có thể có nhiều thuật toán

Tìm tuyến tính dễ triển khai và làm việc với danh sách chưa sắp xếp. Nhưng nếu có một triệu bản ghi, trường hợp xấu nhất cần kiểm tra tới một triệu phần tử. Với một danh sách **đã được sắp xếp theo mã**, tìm kiếm nhị phân có thể loại bỏ khoảng một nửa không gian tìm sau mỗi bước.

| Phương pháp | Điều kiện sử dụng | Số bước theo `n` trong trường hợp nêu | Đánh đổi |
| --- | --- | --- | --- |
| Tìm tuyến tính | Không cần dữ liệu sắp xếp | `O(n)` trong trường hợp xấu nhất | Đơn giản, ít cấu trúc phụ trợ. |
| Tìm nhị phân | Dữ liệu được sắp xếp và có khả năng truy cập phần tử giữa hiệu quả | `O(log n)` trong trường hợp xấu nhất | Phải duy trì thứ tự; không phù hợp như nhau với mọi cấu trúc lưu trữ. |
| Tra bảng băm (*hash table*) theo mã | Có bảng băm và hàm băm phù hợp | `O(1)` trung bình; có thể `O(n)` trong trường hợp xấu nhất | Tốn thêm bộ nhớ, phải xử lý va chạm và cập nhật. |

Ký hiệu **Big O** mô tả mức tăng của lượng tài nguyên khi kích thước đầu vào tăng, theo mô hình và điều kiện đã nêu. `O(n)` nghĩa là chi phí tăng không nhanh hơn bậc tuyến tính theo `n` ở quy mô lớn; `O(log n)` tăng theo logarit; `O(1)` không tăng theo kích thước đầu vào trong mô hình đang xét. Big O không tự cho biết thời gian chạy tính bằng giây.

Chẳng hạn, `log₂(1.000.000)` xấp xỉ `19,93`, nên tìm nhị phân trên một mảng có một triệu phần tử đã sắp xếp cần khoảng 20 lần chia đôi để thu hẹp vùng tìm kiếm. Tuy nhiên, **sắp xếp ban đầu cũng tốn công**, cập nhật có thể làm thay đổi thứ tự, và tìm kiếm trong cơ sở dữ liệu còn chịu chi phí truy xuất đĩa, bộ nhớ đệm và mạng. Không thể kết luận cách nào “tốt nhất” chỉ bằng một ký hiệu Big O.

Để đánh giá thuật toán, ngoài thời gian cần xem **bộ nhớ bổ sung**, tính đúng đắn, số lần đọc/ghi dữ liệu, chi phí chuẩn bị và tần suất truy vấn. Một thuật toán xử lý từng bản ghi một lần có thể đủ cho vài trăm cuốn sách nhưng thiếu hiệu quả khi phải phục vụ hàng triệu lượt tìm.

### 3.4. Cấu trúc dữ liệu quyết định cách thao tác

**Cấu trúc dữ liệu** là cách tổ chức dữ liệu để những thao tác cần thiết trở nên rõ ràng và hiệu quả. Chọn cấu trúc dữ liệu là một phần của thiết kế thuật toán.

| Cấu trúc | Đặc tính cơ bản | Ví dụ |
| --- | --- | --- |
| Mảng/danh sách (*array/list*) | Lưu dãy phần tử; truy cập bằng chỉ số hiệu quả đối với mảng | Danh sách các cuốn sách đang hiển thị. |
| Ngăn xếp (*stack*) | Vào sau, ra trước (*LIFO*) | Quản lý lời gọi hàm, thao tác hoàn tác. |
| Hàng đợi (*queue*) | Vào trước, ra trước (*FIFO*) | Xếp các yêu cầu cần xử lý lần lượt. |
| Tập hợp (*set*) | Chú trọng các giá trị không trùng lặp | Tập mã sách được đánh dấu yêu thích. |
| Bảng băm/bản đồ (*map/dictionary*) | Liên kết khóa với giá trị để tra cứu | Ánh xạ mã sách sang thông tin sách. |
| Cây (*tree*) | Tổ chức phân cấp; nhiều biến thể hỗ trợ tìm kiếm có thứ tự | Cây thư mục, chỉ mục cơ sở dữ liệu. |
| Đồ thị (*graph*) | Mô tả đỉnh và quan hệ giữa các đỉnh | Mạng liên kết bài học, tuyến đường, quan hệ người dùng. |

Một **kiểu dữ liệu trừu tượng** mô tả tập thao tác và hành vi mong đợi, ví dụ “hàng đợi” hỗ trợ thêm cuối và lấy đầu. Việc dùng mảng, danh sách liên kết hay cấu trúc khác để hiện thực hàng đợi là quyết định triển khai. Sự tách biệt này giúp ta suy nghĩ ở mức phù hợp trước khi đi vào chi tiết.

### 3.5. Không phải mọi bài toán đều có lời giải tính toán hoàn hảo

Khoa học máy tính còn nghiên cứu **khả năng tính toán** (*computability*): bài toán nào có thuật toán giải được trong mô hình xác định? Có những bài toán tổng quát được chứng minh là không thể giải bằng một thuật toán luôn kết thúc và luôn cho kết quả đúng cho mọi đầu vào. Ví dụ kinh điển là **bài toán dừng**: không tồn tại một thuật toán tổng quát xác định chính xác với mọi chương trình và mọi đầu vào liệu chương trình đó có dừng hay không.

Với những bài toán giải được về mặt lý thuyết, chi phí thời gian hoặc bộ nhớ vẫn có thể quá lớn. Khi đó người thiết kế có thể dùng thuật toán xấp xỉ, cách làm dựa trên kinh nghiệm (*heuristic*) hoặc thuật toán ngẫu nhiên, miễn là mô tả rõ điều kiện và giới hạn bảo đảm. **“Tính được” và “tính được đủ nhanh, đủ chính xác cho mục đích sử dụng” là hai câu hỏi khác nhau.**

## 4. Tư duy tính toán: cách biến vấn đề phức tạp thành vấn đề xử lý được

**Tư duy tính toán** (*computational thinking*) là phương pháp phân tích, mô hình hóa và tổ chức lời giải để có thể mô tả, kiểm chứng, tự động hóa khi phù hợp. Nó hữu ích ngay cả trước khi chọn một ngôn ngữ lập trình.

Một quy trình thực hành thường gồm:

1. **Xác định bài toán và ràng buộc.** “Tìm sách” là tìm theo mã duy nhất, theo từ khóa trong tiêu đề, hay gợi ý sách liên quan? Mỗi yêu cầu dẫn tới kết quả và tiêu chí đánh giá khác nhau.
2. **Phân rã.** Tách chức năng thành nhập yêu cầu, kiểm tra dữ liệu, tìm kiếm, kiểm tra quyền, hiển thị kết quả và ghi nhận tương tác.
3. **Nhận ra mẫu hình.** “Tìm một đối tượng theo khóa” xuất hiện trong quản lý kho, tài khoản, đơn hàng, vé và thư viện; ta có thể tái sử dụng nguyên lý thuật toán.
4. **Trừu tượng hóa.** Ở bước tìm mã, chỉ cần quan tâm đến `ma_sach`, chưa cần xét kích thước hay màu bìa sách. Giữ đặc điểm liên quan và tạm gác chi tiết không quyết định lời giải.
5. **Thiết kế và kiểm chứng.** Viết thuật toán, xác định trạng thái đầu vào/đầu ra, kiểm tra trường hợp bình thường và trường hợp biên, rồi đo chất lượng.

Không phải lúc nào cũng thực hiện các bước này một lần theo đường thẳng. Khi phát hiện yêu cầu mới, ta quay lại mô hình dữ liệu hoặc thuật toán. Chẳng hạn, nếu tìm sách cần hỗ trợ lỗi gõ tiếng Việt, so khớp chuỗi tuyệt đối không còn đủ; có thể cần chuẩn hóa, chỉ mục văn bản hoặc xếp hạng kết quả tìm kiếm.

### Tính đúng đắn cần một đặc tả kiểm chứng được

Với hàm tìm sách, các tình huống nên xem xét gồm: danh sách rỗng; mã ở vị trí đầu, giữa, cuối; mã không tồn tại; mã có số 0 đầu; dữ liệu trùng mã dù quy tắc không cho phép. Có thể viết kiểm thử cho các tình huống được xác định trước, nhưng kiểm thử hữu hạn không chứng minh chương trình hoàn toàn không có lỗi. Lập luận về bất biến và điều kiện đầu vào giúp tăng độ tin cậy của lời giải.

Đặc tả cũng cần phân biệt:

- **Yêu cầu chức năng:** hệ thống trả về đúng cuốn sách theo mã.
- **Yêu cầu phi chức năng:** phản hồi đủ nhanh, dữ liệu đáng tin cậy, chỉ người được phép mới xem thông tin nhạy cảm, và hệ thống vẫn hoạt động ổn định khi số người dùng tăng.

Một chức năng trả về câu trả lời đúng nhưng mất nhiều phút khi tải tăng vẫn có thể không đáp ứng nhu cầu thực tế.

## 5. Hệ thống: nơi phép tính thực sự diễn ra

Thuật toán mô tả logic xử lý; **hệ thống máy tính** cung cấp môi trường để logic đó chạy. Một hệ thống thường gồm phần cứng, hệ điều hành, môi trường thực thi, chương trình ứng dụng, dữ liệu, các giao thức giao tiếp và con người vận hành.

### 5.1. Từ mã nguồn đến lệnh được thực thi

Phần cứng có các vai trò khác nhau:

- **CPU** thực hiện các lệnh máy, phép toán và điều khiển luồng xử lý.
- **RAM** giữ dữ liệu và lệnh đang cần truy cập nhanh; nội dung RAM thông thường không được duy trì khi mất nguồn.
- **Thiết bị lưu trữ bền vững** như SSD giữ tệp và dữ liệu qua các lần khởi động.
- **Thiết bị mạng** hỗ trợ trao đổi dữ liệu giữa các máy.

Mã nguồn cần được đưa về dạng mà môi trường thực thi hiểu được. Tùy ngôn ngữ và công cụ, có thể có bước biên dịch sang mã máy, biên dịch thành mã trung gian, thông dịch hoặc kết hợp biên dịch đúng thời điểm chạy (*JIT*). Vì thế không nên đồng nhất mọi ngôn ngữ với đúng một cách thực thi.

Khi chương trình hoạt động, hệ điều hành quản lý tiến trình, luồng, bộ nhớ, tệp, quyền truy cập và các thiết bị. Ví dụ, ứng dụng yêu cầu đọc một tệp, hệ điều hành và hệ thống tệp phối hợp với thiết bị lưu trữ để phục vụ yêu cầu. Chương trình thường không tự điều khiển trực tiếp từng mạch phần cứng.

Một chương trình có thể có nhiều **luồng** thực thi, còn hệ điều hành có thể chạy xen kẽ nhiều tiến trình trên tài nguyên hữu hạn. Điều này đặt ra vấn đề đồng thời: hai thao tác cùng sửa một dữ liệu có thể xung đột nếu không được điều phối đúng.

### 5.2. Từ một cú nhấp tới yêu cầu qua mạng

Hãy theo dấu việc người dùng tra mã `000127` trên ứng dụng web:

```mermaid
flowchart TD
    U["Người dùng"] --> UI["Trình duyệt / giao diện"]
    UI -->|"Yêu cầu HTTPS"| API["Dịch vụ ứng dụng"]
    API -->|"Tra cứu mã sách"| DB[("Cơ sở dữ liệu")]
    DB -->|"Bản ghi hoặc không tìm thấy"| API
    API -->|"Phản hồi"| UI
    UI -->|"Hiển thị kết quả"| U
```

1. **Giao diện** nhận đầu vào, có thể kiểm tra định dạng cơ bản trước khi gửi yêu cầu.
2. **Mạng** chuyển yêu cầu tới dịch vụ. Trong một kết nối web thông dụng, hệ thống có thể phân giải tên miền thành địa chỉ IP, thiết lập kết nối và dùng HTTPS để bảo vệ nội dung trao đổi. Chi tiết vận chuyển phụ thuộc giao thức: chẳng hạn HTTP/1.1 và HTTP/2 thường chạy trên TCP, còn HTTP/3 dùng QUIC trên UDP.
3. **Máy chủ** nhận yêu cầu qua thành phần mạng và môi trường thực thi; ứng dụng xác định thao tác cần làm, kiểm tra quyền và chuẩn bị truy vấn.
4. **Cơ sở dữ liệu** tìm bản ghi theo mã, có thể nhờ một chỉ mục để giảm khối lượng dữ liệu phải đọc.
5. **Máy chủ** tạo phản hồi theo định dạng đã thống nhất, ví dụ JSON, và gửi lại cho phía người dùng.
6. **Giao diện** diễn giải dữ liệu trả về và hiển thị thông tin hoặc thông báo “không tìm thấy”.

Trong đường đi này, **giao thức** quy định cách các bên trao đổi dữ liệu; **API** quy định cách thành phần phần mềm yêu cầu và nhận chức năng; **cơ sở dữ liệu** quản lý lưu trữ, tổ chức và truy vấn dữ liệu. Những khái niệm ấy giải quyết các vấn đề khác nhau nhưng phải kết hợp nhất quán.

Hình trên là một mô hình tối giản. Hệ thống thực có thể thêm bộ cân bằng tải, bộ nhớ đệm, hàng đợi tác vụ, nhiều dịch vụ, nhiều máy chủ dữ liệu và cơ chế giám sát. Mỗi thành phần tăng khả năng đáp ứng một số yêu cầu, đồng thời tạo thêm chi phí và điểm có thể phát sinh lỗi.

### 5.3. Cơ sở dữ liệu: lưu được chưa đủ, còn phải truy vấn đúng

Trong cơ sở dữ liệu quan hệ, một bảng `books` có thể có các cột `book_id`, `title`, `available_copies`. Bản ghi được xác định bằng **khóa chính**, còn các **ràng buộc** giúp bảo vệ tính hợp lệ. Một truy vấn cơ bản:

```sql
SELECT book_id, title, available_copies
FROM books
WHERE book_id = '000127';
```

Nếu hệ quản trị duy trì chỉ mục phù hợp trên `book_id`, truy vấn có thể tránh quét toàn bộ bảng. Tuy nhiên, cách thực thi cụ thể phụ thuộc loại chỉ mục, thống kê dữ liệu, kích thước bảng, điều kiện truy vấn và kế hoạch do hệ quản trị lựa chọn. **Chỉ mục giúp một số phép đọc nhanh hơn nhưng thường tốn thêm dung lượng và chi phí cập nhật.**

Khi người dùng **mượn** sách, yêu cầu không chỉ là đọc. Nếu hai người đồng thời thấy còn một bản và cùng bấm mượn, cách làm “đọc số lượng → tự trừ 1 → ghi lại” có thể dẫn tới sai lệch nếu không điều phối giao dịch. Với hệ quản trị giao dịch thích hợp, có thể diễn đạt một cập nhật có điều kiện:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = '000127'
  AND available_copies > 0;
```

Ứng dụng phải kiểm tra **số hàng thực sự được cập nhật** để biết mượn thành công hay đã hết sách. Trong nghiệp vụ đầy đủ, việc giảm số bản và tạo phiếu mượn cần nằm trong một **giao dịch** có tính chất nhất quán và tính nguyên tử thích hợp; nếu một bước lỗi, toàn bộ thay đổi liên quan phải được xử lý đúng theo quy tắc. Đây là ví dụ cho thấy tính đúng đắn của hệ thống phụ thuộc cả thuật toán lẫn cơ chế phối hợp nhiều thao tác.

### 5.4. Thời gian chạy thực tế là kết quả của nhiều chi phí

Nếu thuật toán tìm trong bộ nhớ mất ít phép so sánh nhưng máy chủ phải chờ dữ liệu từ ổ lưu trữ hoặc chờ phản hồi qua mạng, thời gian người dùng quan sát được vẫn có thể lớn. Một cách nhìn đơn giản:

```text
Độ trễ quan sát ≈ thời gian truyền + thời gian chờ
                + thời gian xử lý + thời gian đọc/ghi
                + thời gian hiển thị
```

Đây là mô hình phân tích các thành phần chi phí, không phải công thức đo chính xác cho mọi kiến trúc. Nhiều hoạt động có thể diễn ra song song hoặc chồng lấn. Khi tối ưu hệ thống, cần **đo đạc** để biết nút thắt nằm ở thuật toán, cơ sở dữ liệu, mạng, bộ nhớ hay điểm tranh chấp tài nguyên.

Các thuộc tính cần đánh giá gồm:

| Thuộc tính | Câu hỏi thực tế |
| --- | --- |
| **Đúng đắn** | Trả về đúng sách? Số bản còn có bị âm khi nhiều người cùng mượn? |
| **Hiệu năng** | Thời gian phản hồi và lượng yêu cầu xử lý được khi tải tăng là bao nhiêu? |
| **Khả năng mở rộng** | Khi thư viện lớn gấp 100 lần, cần thay đổi thuật toán, chỉ mục hoặc hạ tầng nào? |
| **Độ tin cậy** | Nếu mạng gián đoạn hoặc máy chủ lỗi, ứng dụng xử lý và phục hồi ra sao? |
| **Bảo mật** | Ai được xem lịch sử mượn? Yêu cầu và dữ liệu lưu trữ được bảo vệ thế nào? |
| **Khả năng bảo trì** | Khi đổi quy tắc cho mượn, có dễ sửa và kiểm tra mà không phá hỏng chức năng khác không? |

Độ phức tạp thuật toán và hiệu năng hệ thống liên quan nhưng không đồng nhất: một lựa chọn có lợi về số phép tính có thể bất lợi về truy xuất đĩa, sử dụng RAM hoặc tính đồng thời.

## 6. Ba trụ cột liên kết với nhau như thế nào?

Xét ba phiên bản của cùng một chức năng thư viện:

**Phiên bản A — tìm sách trong danh sách nhỏ.** Dữ liệu được lưu trong một mảng các bản ghi, chương trình tìm tuyến tính và hiển thị kết quả. Cách làm phù hợp để học cách biểu diễn dữ liệu, viết vòng lặp, kiểm tra kết quả và hiểu chi phí `O(n)`.

**Phiên bản B — tìm sách trong kho lớn.** Hệ thống dùng cơ sở dữ liệu, khóa chính và chỉ mục. Cần quyết định cách lưu mã sách, cách chuẩn hóa văn bản, cách đặt truy vấn và cách đánh giá thời gian truy xuất. Ở đây cấu trúc dữ liệu, thuật toán và tổ chức lưu trữ tác động lẫn nhau.

**Phiên bản C — nhiều người đồng thời tìm và mượn.** Ngoài tìm kiếm, hệ thống phải kiểm tra danh tính và quyền, duy trì giao dịch nhất quán, xử lý lỗi mạng, ghi nhận lịch sử và theo dõi hiệu năng. Vấn đề chuyển từ “một hàm có đúng không?” sang “nhiều thành phần phối hợp có giữ đúng quy tắc không?”.

| Tình huống thay đổi | Câu hỏi về thông tin | Câu hỏi về tính toán | Câu hỏi về hệ thống |
| --- | --- | --- | --- |
| Thêm tìm kiếm tiếng Việt không dấu | Cần biểu diễn và chuẩn hóa chuỗi thế nào? | So khớp và xếp hạng kết quả ra sao? | Chỉ mục tìm kiếm hỗ trợ gì, cập nhật lúc nào? |
| Số sách tăng mạnh | Khóa và mô hình bản ghi có hợp lý? | Tra cứu `O(n)` còn phù hợp? | Dung lượng, chỉ mục, bộ nhớ đệm có đáp ứng? |
| Hai người mượn cùng một bản | Trạng thái “còn một bản” có ý nghĩa gì? | Quy tắc mượn bảo đảm điều kiện nào? | Giao dịch và xử lý đồng thời ngăn lỗi ra sao? |
| Mạng chập chờn | Thao tác thất bại được biểu diễn thế nào? | Có nên thử lại, thử lại có an toàn? | Phát hiện gián đoạn, xử lý yêu cầu lặp và khôi phục thế nào? |

Ví dụ cuối đặc biệt đáng chú ý: nếu người dùng nhấn **Mượn** và bị mất mạng ngay sau khi máy chủ ghi nhận thành công, phía người dùng có thể không biết giao dịch đã xảy ra. Nếu gửi lại yêu cầu một cách mù quáng, hệ thống có nguy cơ tạo thêm lượt mượn. Thiết kế có thể dùng **mã định danh yêu cầu** và quy tắc xử lý lặp để bảo đảm một thao tác nghiệp vụ chỉ được ghi nhận theo ý định đã xác định. Đây là tình huống mà chỉ viết đúng một hàm trừ số lượng vẫn chưa đủ để xây một chức năng đáng tin cậy.

## 7. Những câu hỏi nền tảng cần mang theo khi học

Khi gặp một hệ thống hoặc bài toán mới, hãy thử phân tích theo chuỗi câu hỏi:

1. **Ta đang giải quyết nhu cầu nào?** Đầu vào, đầu ra, giả định, giới hạn và tiêu chí thành công là gì?
2. **Thông tin được mô hình hóa ra sao?** Các đối tượng, kiểu dữ liệu, định danh, quan hệ, đơn vị và bất biến là gì?
3. **Ta sẽ tính toán như thế nào?** Có những thuật toán nào; vì sao chúng đúng; chúng tiêu tốn thời gian và bộ nhớ thế nào?
4. **Phép tính chạy trong môi trường nào?** CPU, bộ nhớ, thiết bị lưu trữ, hệ điều hành, mạng, dịch vụ và cơ sở dữ liệu tham gia đến đâu?
5. **Điều gì xảy ra ngoài trường hợp lý tưởng?** Dữ liệu thiếu, đầu vào sai, nhiều người truy cập, lỗi máy, yêu cầu lặp và dữ liệu nhạy cảm được xử lý thế nào?

Lối suy nghĩ này áp dụng được cho nhiều lĩnh vực: sắp xếp điểm số, định tuyến giao hàng, phát hiện thư rác, xây công cụ tìm kiếm hay quản lý tài khoản ngân hàng. Tuy mỗi bài toán có quy mô và yêu cầu khác nhau, chúng đều cần biến mục tiêu đời thực thành **mô hình rõ ràng**, **quy trình tính toán có thể đánh giá** và **hệ thống thực thi có thể tin cậy**.

### Một số ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Khoa học máy tính là học cách dùng máy tính.” | Ngành nghiên cứu thông tin, thuật toán, tính toán, cấu trúc và hệ thống; thao tác công cụ chỉ là một phần. |
| “Viết được mã nguồn tức là đã giải xong bài toán.” | Mã cần đúng theo đặc tả, xử lý trường hợp biên, đáp ứng hiệu năng và chạy an toàn trong môi trường thực. |
| “Có cùng dữ liệu thì mọi cách lưu trữ đều như nhau.” | Kiểu dữ liệu, cấu trúc, ràng buộc và cách mã hóa quyết định ý nghĩa, tính chính xác và chi phí xử lý. |
| “Thuật toán có Big O tốt hơn sẽ luôn nhanh hơn.” | Hằng số, quy mô dữ liệu, chi phí chuẩn bị, truy xuất bộ nhớ và đặc điểm phần cứng đều ảnh hưởng hiệu năng thực. |
| “Chương trình đúng khi chạy một mình sẽ đúng khi nhiều người dùng.” | Tương tranh, giao dịch, lỗi mạng và trạng thái phân tán có thể tạo thêm các tình huống sai. |
| “Máy tính có thể giải chính xác mọi bài toán nếu đủ mạnh.” | Có giới hạn về khả năng tính toán; nhiều bài toán khác tuy giải được vẫn không khả thi trong giới hạn tài nguyên. |

## 8. Thực hành tư duy trên một bài toán nhỏ

**Tình huống:** Bạn cần thiết kế chức năng giữ chỗ một cuốn sách. Khi người dùng yêu cầu giữ chỗ, hệ thống chỉ chấp nhận nếu cuốn sách đang được cho mượn và còn ít nhất một bản khả dụng.

Trước khi viết mã, hãy tự thực hiện bốn việc:

1. **Đặc tả dữ liệu.** Nêu kiểu và ý nghĩa của `ma_sach`, `so_ban_con`, `cho_muon` và `ma_nguoi_dung`. Trường nào là định danh? Trường nào không được âm?
2. **Đặc tả quy tắc.** Viết điều kiện logic để chấp nhận yêu cầu, đồng thời xác định kết quả khi mã không tồn tại hoặc người dùng không có quyền.
3. **Chọn cách tra cứu.** Nếu chỉ có 20 cuốn sách, có cần chỉ mục phức tạp không? Nếu có 2 triệu cuốn và hàng nghìn yêu cầu mỗi giây, những lựa chọn nào đáng đo đạc?
4. **Xét đồng thời.** Nếu hai người giữ chỗ khi chỉ còn một bản, hệ thống phải bảo vệ bất biến nào? Cần giao dịch và kiểm tra kết quả cập nhật ở đâu?

Một phương án thiết kế ban đầu có thể giữ `ma_sach` dưới dạng chuỗi, `so_ban_con` là số nguyên không âm, dùng điều kiện `cho_muon AND so_ban_con > 0`, tra cứu theo khóa và giảm số bản khả dụng trong giao dịch. Đó mới là mô hình đầu tiên; để triển khai hoàn chỉnh còn cần quy định về quyền người dùng, thời hạn giữ chỗ, trường hợp hủy và cách xử lý yêu cầu gửi trùng.

## 9. Khoa học máy tính còn đặt câu hỏi về trách nhiệm sử dụng

Hệ thống ảnh hưởng đến con người nên “chạy được” chưa đủ. Việc chọn thu thập dữ liệu gì, lưu bao lâu, ai được truy cập, có thể xóa dữ liệu như thế nào và quyết định tự động có thể gây bất công hay không là những câu hỏi thiết kế thực tế. Ví dụ, thư viện có thể cần thông tin để quản lý lượt mượn nhưng không vì thế mà mọi nhân viên hoặc mọi dịch vụ đều nên xem được toàn bộ lịch sử đọc của người dùng.

Các nguyên tắc như **thu thập dữ liệu tối thiểu theo mục đích**, **kiểm soát quyền truy cập**, **bảo vệ thông tin trong quá trình lưu và truyền**, **kiểm tra tính đúng đắn** và **giải thích được các quyết định quan trọng** kết nối kiến thức kỹ thuật với trách nhiệm nghề nghiệp. Đây không phải vấn đề tách rời thuật toán: lựa chọn mô hình dữ liệu, API, cơ chế lưu trữ và quy trình xử lý đều có thể tạo ra hoặc giảm bớt rủi ro.

## 10. Tổng kết và hướng học tiếp

Khoa học máy tính nghiên cứu cách **biểu diễn thông tin**, **thực hiện và đánh giá tính toán**, và **tổ chức hệ thống** để việc tính toán phục vụ những mục tiêu cụ thể. Ba trụ cột liên kết theo một chuỗi lập luận:

> **Hiểu bài toán → mô hình hóa dữ liệu → xây dựng thuật toán đúng → chọn cấu trúc dữ liệu phù hợp → triển khai trong hệ thống → đo, kiểm tra và cải tiến.**

Từ nền tảng này, người học có thể đi sâu lần lượt vào tư duy tính toán, logic và toán rời rạc, biểu diễn dữ liệu, thuật toán và độ phức tạp, cấu trúc dữ liệu, rồi tiếp tục kết nối chúng với kiến trúc máy tính, hệ điều hành, mạng và cơ sở dữ liệu. Khi học bất kỳ chủ đề nào, hãy luôn hỏi cả ba câu: **Dữ liệu có ý nghĩa gì? Phép tính nào tạo ra kết quả? Hệ thống thực thi và bảo vệ kết quả đó bằng cách nào?**
