# Phân biệt Collect, Rule Order và Output Order

Một bảng quyết định có thể cho nhiều rule cùng khớp vì một trường hợp cần nhiều kết quả. Khi đó, BA phải xác định không chỉ **trả những kết quả nào**, mà còn **thứ tự có mang ý nghĩa nghiệp vụ hay không**.

Collect, Rule Order và Output Order đều hỗ trợ nhiều kết quả nhưng tổ chức danh sách theo những cách khác nhau. Nếu nhầm chúng, nơi sử dụng có thể chọn nhầm phần tử đầu tiên, hiểu sai mức ưu tiên hoặc biến một danh sách khuyến nghị thành các công việc thực hiện tuần tự.

Bài học dùng một ca hỗ trợ nội bộ giả lập để so sánh ba hit policy. Ca này độc lập với quy trình duyệt chi. Phần duyệt chi ở cuối bài làm rõ vì sao một quyết định chỉ chọn một cấp không nên được đổi thành đa kết quả để che các rule chồng lấn.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Giải thích điểm chung và khác biệt giữa Collect — C, Rule Order — R và Output Order — O.
- Lần theo các rule khớp trước khi xác định danh sách kết quả.
- Phân biệt thứ tự vật lý của rule với mức ưu tiên được khai báo cho giá trị đầu ra.
- Viết hợp đồng đầu ra dạng danh sách và cách nơi sử dụng xử lý nó.
- Kiểm chứng trường hợp nhiều rule khớp, không có phát hiện và đầu ra lặp.
- Nhận diện việc chọn hit policy để che một lỗi logic.
- Giữ đúng điều kiện chọn cấp duyệt và cách đo sai cấp.

## 2. Hit policy điều khiển việc trả kết quả, không thay điều kiện rule

Một bảng quyết định có:

- Input clause: khía cạnh đầu vào được đánh giá.
- Input entry: điều kiện của một rule đối với đầu vào tương ứng.
- Output clause: loại kết quả bảng trả.
- Output entry: giá trị hoặc biểu thức đầu ra của từng rule.
- Hit policy: cách xử lý tập rule khớp và tổ chức kết quả.

Trong cùng một rule, các input entry ở các cột khác nhau cùng phải thỏa mãn. Nhiều rule có thể cùng thỏa khi chúng diễn đạt những điều kiện độc lập hoặc chồng lấn có chủ đích.

Hit policy không làm một điều kiện sai thành đúng. Nó quy định phải làm gì với các rule đã khớp.

### 2.1. Ba câu hỏi cần tách

1. Rule nào khớp dữ liệu?
2. Những đầu ra nào được trả?
3. Danh sách có được sắp theo một nghĩa đã xác định không?

Ví dụ, ba yêu cầu bổ sung đều đúng thì cần trả cả ba. Việc yêu cầu nào xuất hiện trước phải dựa trên hit policy và hợp đồng, không suy từ một lần chạy của công cụ.

## 3. So sánh nhanh

Bài học dùng **Collect không tổng hợp** và một output clause để tập trung vào thứ tự kết quả.

| Hit policy | Ký hiệu | Kết quả của các rule khớp | Căn cứ thứ tự |
|---|---|---|---|
| Collect | C | Thu thập tất cả đầu ra khớp thành danh sách | Không quy định thứ tự nghiệp vụ |
| Rule Order | R | Trả tất cả đầu ra khớp thành danh sách | Thứ tự các rule trong bảng |
| Output Order | O | Trả tất cả đầu ra khớp thành danh sách | Thứ tự ưu tiên của giá trị đầu ra được khai báo |

Cả ba không phải cơ chế “chỉ lấy một dòng”. Nếu nghiệp vụ cần nhiều kết quả, nơi sử dụng phải xử lý một danh sách theo đúng nghĩa.

Collect không quy định thứ tự không có nghĩa công cụ phải xáo trộn ngẫu nhiên. Nó có thể thường trả một thứ tự có vẻ ổn định, nhưng phía sử dụng không được dựa vào đó như một bảo đảm của C.

Rule Order cũng không có nghĩa dừng ở rule đầu. Nó trả các rule khớp theo thứ tự rule. Output Order không chỉ trả giá trị ưu tiên cao nhất; nó vẫn trả các kết quả khớp, được sắp theo ưu tiên.

## 4. Tình huống minh họa độc lập

### 4.1. Câu hỏi quyết định

Một phiếu hỗ trợ nội bộ cần được bổ sung thông tin trước khi phân tích. Câu hỏi:

> Phiếu cần những yêu cầu bổ sung thông tin nào?

Ba cờ đã được xác nhận:

| Input | Kiểu | Ý nghĩa |
|---|---|---|
| `contactMissing` | Boolean | Thiếu thông tin liên hệ |
| `environmentMissing` | Boolean | Thiếu thông tin môi trường xảy ra vấn đề |
| `stepsMissing` | Boolean | Thiếu các bước tái hiện vấn đề |

Các cờ là dữ liệu đã xác định của bài thực hành. `false` nghĩa là không thiếu theo tiêu chí của ví dụ, không phải dữ liệu chưa biết.

Nếu một cờ chưa được kiểm tra hoặc không có giá trị, cần làm rõ đầu vào. Không tự đổi thành `false` để danh sách trông đầy đủ.

### 4.2. Đầu ra

Output clause `requestCode` có kiểu chuỗi, với các giá trị:

| Mã | Ý nghĩa |
|---|---|
| `"BO_SUNG_LIEN_HE"` | Đề nghị bổ sung thông tin liên hệ |
| `"BO_SUNG_MOI_TRUONG"` | Đề nghị bổ sung thông tin môi trường |
| `"BO_SUNG_BUOC_TAI_HIEN"` | Đề nghị bổ sung các bước tái hiện |

Đây là các yêu cầu bổ sung giả lập, không phải quy tắc chứng từ của phiếu đề nghị chi.

Mỗi mã chỉ nói **cần bổ sung thông tin gì**. Nó chưa gửi thông báo hoặc tạo task. Quy trình sẽ quyết định cách sử dụng danh sách.

### 4.3. Các rule dùng chung cho ba phiên bản

| Thứ tự rule | Mã rule | `contactMissing` | `environmentMissing` | `stepsMissing` | Output: `requestCode` |
|---:|---|---|---|---|---|
| 1 | R01 | `true` | `-` | `-` | `"BO_SUNG_LIEN_HE"` |
| 2 | R02 | `-` | `true` | `-` | `"BO_SUNG_MOI_TRUONG"` |
| 3 | R03 | `-` | `-` | `true` | `"BO_SUNG_BUOC_TAI_HIEN"` |

Dấu `-` trong input entry nghĩa là ô đó không hạn chế giá trị để khớp rule. Nó không có nghĩa “dữ liệu thiếu” hoặc “bằng false”.

R01 khớp khi thiếu liên hệ, bất kể hai cờ còn lại trong miền đầu vào hợp lệ. Nếu cả ba cờ đều true, cả ba rule khớp. Đây là đa kết quả có chủ đích.

Các bảng Markdown trong bài minh họa logic, chưa phải tệp DMN hoàn chỉnh.

## 5. Collect — lấy tất cả, không cam kết thứ tự

Với đầu vào:

```json
{
  "contactMissing": true,
  "environmentMissing": true,
  "stepsMissing": true
}
```

Collect không tổng hợp phải thu thập ba đầu ra khớp. Một kết quả hợp lệ có thể được biểu diễn:

```json
[
  "BO_SUNG_LIEN_HE",
  "BO_SUNG_MOI_TRUONG",
  "BO_SUNG_BUOC_TAI_HIEN"
]
```

Danh sách có cùng ba phần tử theo một thứ tự khác cũng phù hợp với nghĩa C. Không suy rằng phần tử đầu là quan trọng nhất hoặc phải thực hiện trước.

### 5.1. Khi nào phù hợp?

C phù hợp khi cần biết toàn bộ phát hiện hoặc yêu cầu và thứ tự không mang nghĩa nghiệp vụ.

Ví dụ, giao diện có thể gom tất cả yêu cầu bổ sung vào một thông báo. Nếu giao diện muốn sắp theo một quy tắc hiển thị riêng, phải đặc tả việc sắp đó riêng. Đừng âm thầm coi thứ tự ngẫu nhiên quan sát được của C là ưu tiên.

Nếu mức ưu tiên là một phần của kết quả quyết định, nên đánh giá liệu O phù hợp hơn. Nếu thứ tự lấy từ vị trí rule có chủ đích, R diễn đạt rõ hơn.

### 5.2. Collect không đồng nghĩa một tập hợp tự loại trùng

Không được mặc định đầu ra dạng danh sách sẽ tự gộp các giá trị giống nhau.

Trong ví dụ mở rộng giả lập, thêm R04 cũng khớp và trả `"BO_SUNG_LIEN_HE"`. C không tổng hợp có thể chứa hai lần mã đó từ hai rule khớp. Nếu nghiệp vụ chỉ muốn một thông báo liên hệ, cần xác định:

- Hai rule có bị trùng không cần thiết không?
- Hai rule có hai căn cứ khác nhau cần giữ không?
- Nơi sử dụng cần danh sách phát hiện hay danh sách mã đã loại trùng?

Không chỉ bỏ một phần tử rồi mất quan hệ với bằng chứng của rule. Có thể giữ dấu vết từng phát hiện và tạo một góc nhìn gộp để hiển thị nếu đó là thiết kế đã chốt.

### 5.3. Collect có tổng hợp là một phạm vi khác

DMN còn có các biến thể Collect gắn phép tổng hợp, chẳng hạn cộng hoặc lấy giá trị nhỏ/lớn. Chúng có hợp đồng đầu ra và ràng buộc riêng.

Trong bài, ký hiệu C luôn nói **Collect không có phép tổng hợp**, trả danh sách các kết quả khớp. Không dùng kết quả hoặc cách kiểm tra của một dạng tổng hợp để diễn giải C trong các ví dụ dưới đây.

## 6. Rule Order — tất cả kết quả theo thứ tự rule

Với cùng đầu vào cả ba cờ true, R trả:

```json
[
  "BO_SUNG_LIEN_HE",
  "BO_SUNG_MOI_TRUONG",
  "BO_SUNG_BUOC_TAI_HIEN"
]
```

Thứ tự này được xác định vì R01 đứng trước R02, R02 đứng trước R03.

Nếu chỉ R01 và R03 khớp:

```json
[
  "BO_SUNG_LIEN_HE",
  "BO_SUNG_BUOC_TAI_HIEN"
]
```

R02 không khớp nên không tạo một ô trống ở giữa.

### 6.1. Khi nào phù hợp?

R phù hợp khi bảng có một trình tự xuất kết quả đã được nghiệp vụ xác định thông qua thứ tự rule.

Ví dụ giả định, nhóm muốn lời yêu cầu theo bố cục thống nhất: liên hệ, môi trường, rồi bước tái hiện. Nếu chọn R để diễn đạt điều đó, việc đổi vị trí rule có thể đổi nghĩa đầu ra.

Đây là một lựa chọn trình bày trong ca hỗ trợ, không phải chính sách ưu tiên xử lý của mọi tổ chức.

### 6.2. Đổi vị trí có thể là thay đổi hành vi

Nếu sắp lại thành R03, R01, R02, cùng dữ liệu sẽ cho:

```json
[
  "BO_SUNG_BUOC_TAI_HIEN",
  "BO_SUNG_LIEN_HE",
  "BO_SUNG_MOI_TRUONG"
]
```

Không coi việc sắp lại bảng cho đẹp là không có ảnh hưởng khi dùng R.

Mã R01/R02/R03 dùng để truy vết. Thứ tự chữ hoặc số trong mã không thay thế vị trí rule thực tế. Nếu công cụ có số thứ tự dòng, cần biết chúng phản ánh cấu trúc nào sau khi chỉnh sửa.

### 6.3. Rule Order khác First

First chỉ lấy kết quả của rule khớp đầu tiên. Rule Order lấy tất cả rule khớp, rồi giữ thứ tự của chúng.

Nếu nơi sử dụng chỉ đọc phần tử đầu của danh sách R, nó đã thêm một hành vi lựa chọn ở ngoài bảng. Cần chứng minh đó là yêu cầu đúng, không phải một cách xử lý thiếu danh sách.

## 7. Output Order — tất cả kết quả theo ưu tiên đầu ra

O cần thứ tự ưu tiên được khai báo cho các giá trị đầu ra. Trong ca thực hành, giả định nhóm chọn:

1. `"BO_SUNG_BUOC_TAI_HIEN"`.
2. `"BO_SUNG_LIEN_HE"`.
3. `"BO_SUNG_MOI_TRUONG"`.

Danh sách trên đi từ ưu tiên cao đến thấp. Nó chỉ là quy ước minh họa cho việc sắp yêu cầu, không chứng minh một SLA hoặc thứ tự làm việc bắt buộc.

Với ba rule cùng khớp, O trả:

```json
[
  "BO_SUNG_BUOC_TAI_HIEN",
  "BO_SUNG_LIEN_HE",
  "BO_SUNG_MOI_TRUONG"
]
```

R03 đứng cuối trong bảng nhưng đầu ra của nó có mức ưu tiên cao nhất.

### 7.1. Ưu tiên là metadata được khai báo, không được đoán

O không tự suy:

- Mã nào có tên nghe quan trọng hơn.
- Thứ tự chữ cái của chuỗi.
- Số nào lớn hơn nếu đầu ra là số.
- Rule nào xuất hiện sớm hơn.

Cần khai báo đúng thứ tự giá trị đầu ra trong mô hình phù hợp với công cụ sử dụng. Một cột annotation ghi “cao” chưa tự tạo thứ tự ưu tiên của O.

Nếu thêm giá trị đầu ra mới, cần xem lại khai báo ưu tiên và các nơi sử dụng. Không để công cụ hoặc bên nhận tự đoán giá trị mới đứng ở đâu.

### 7.2. Khi nào phù hợp?

O phù hợp khi tất cả phát hiện đều cần được trả, nhưng danh sách phải thể hiện mức ưu tiên của kết quả.

Nếu chỉ cần một kết quả ưu tiên cao nhất, đó là câu hỏi khác. Output Order không tự bỏ các kết quả còn lại; cần xem hit policy hoặc cách tổ chức quyết định phù hợp với yêu cầu một kết quả.

### 7.3. Không dựa vào thứ tự giữa các kết quả đồng hạng

Nếu hai rule khớp cùng trả một giá trị, mức ưu tiên của giá trị đó giống nhau. Không dùng O để suy ra một thứ tự thứ cấp giữa nguồn rule nếu chưa có hợp đồng rõ.

Nếu cần cả mã kết quả và dấu vết từng rule, phải thiết kế dữ liệu truy vết phù hợp. Không mặc định chỉ nhìn danh sách mã là biết phần tử giống nhau đến từ rule nào.

Bài dùng một output clause để cách xếp ưu tiên rõ ràng. Với nhiều output clause, cần làm rõ cách ưu tiên của bộ đầu ra theo mô hình và công cụ, thay vì tự nối hoặc cộng mức ưu tiên các cột.

## 8. So sánh cùng một tập rule khớp

Giả sử thứ tự bảng vẫn là R01, R02, R03; ưu tiên đầu ra O là bước tái hiện, liên hệ, môi trường.

| Rule khớp | Collect — C | Rule Order — R | Output Order — O |
|---|---|---|---|
| Chỉ R01 | Một kết quả liên hệ | Liên hệ | Liên hệ |
| R01 và R02 | Cả liên hệ và môi trường, không cam kết thứ tự | Liên hệ, môi trường | Liên hệ, môi trường |
| R02 và R03 | Cả môi trường và bước tái hiện, không cam kết thứ tự | Môi trường, bước tái hiện | Bước tái hiện, môi trường |
| R01, R02, R03 | Cả ba, không cam kết thứ tự | Liên hệ, môi trường, bước tái hiện | Bước tái hiện, liên hệ, môi trường |

Trong ví dụ không có rule mặc định, đầu vào đủ ba cờ đã xác định và đều false nghĩa là không có yêu cầu bổ sung từ ba tiêu chí này. Hợp đồng danh sách biểu diễn kết quả đó bằng `[]`.

Danh sách rỗng không chứng minh mọi khía cạnh của phiếu đã đầy đủ. Nó chỉ nói không có phát hiện trong phạm vi các rule đã đánh giá.

Nếu một cờ chưa xác định hoặc bảng chưa được đánh giá, không dùng `[]` để làm như không có phát hiện. Trạng thái chưa đánh giá, lỗi và danh sách không có kết quả cần được phân biệt.

### 8.1. Vì sao một lần chạy chưa đủ phân biệt C và R?

Công cụ có thể trả C theo đúng thứ tự các rule trong một lần chạy. Kết quả quan sát đó cũng có thể trùng R.

Để biết nghĩa được bảo đảm, cần xem hit policy và hợp đồng. Không suy ngược hit policy chỉ từ một danh sách mẫu.

### 8.2. Đổi thứ tự rule ảnh hưởng gì?

- C: tập các đầu ra khớp không thay vì chỉ đổi vị trí, nhưng thứ tự danh sách không được cam kết.
- R: thứ tự đầu ra có thể đổi.
- O: thứ tự ưu tiên giữa các giá trị khác nhau không đổi nếu khai báo ưu tiên giữ nguyên.

Đổi điều kiện hoặc output entry là thay đổi khác, có thể làm tập kết quả đổi trong cả ba policy.

## 9. Thứ tự kết quả không phải thứ tự thực hiện công việc

Một danh sách có thứ tự chưa tạo:

- Task cho từng mã.
- Quan hệ task trước/sau.
- Cơ chế chờ tất cả hoàn tất.
- Người thực hiện.
- Thời hạn hoặc quyền bỏ qua yêu cầu.

Nếu quy trình cần người đề nghị bổ sung cả ba nội dung một lần, có thể gom danh sách vào một yêu cầu. Nếu cần tạo nhiều công việc, phải đặc tả cách tạo, liên kết và kết thúc.

Không tự chuyển một danh sách O thành ba task tuần tự. Có thể những nội dung đó được bổ sung cùng lúc, hoặc mức ưu tiên chỉ phục vụ cách hiển thị.

Tương tự, C không có nghĩa các công việc phải chạy song song. Hit policy tổ chức kết quả quyết định, không thay gateway hay ngữ nghĩa hoạt động trong BPMN.

### 9.1. Hợp đồng nơi sử dụng

| Nội dung cần xác định | Ví dụ câu hỏi |
|---|---|
| Kiểu kết quả | Luôn nhận danh sách, kể cả khi chỉ một phần tử? |
| Ý nghĩa thứ tự | Không quan tâm, theo rule hay theo ưu tiên? |
| Kết quả lặp | Giữ từng phát hiện hay gộp thông báo? |
| Không có phát hiện | Danh sách rỗng trong điều kiện nào? |
| Chưa đánh giá/lỗi | Được biểu diễn và xử lý khác ra sao? |
| Tác động | Chỉ hiển thị hay tạo công việc? |
| Truy vết | Có nối được phần tử với rule, đầu vào và phiên bản không? |

Nếu bên nhận chỉ có một trường chuỗi, không tự ép danh sách thành một giá trị rồi bỏ phần còn lại. Cần sửa hợp đồng hoặc xác nhận lại câu hỏi quyết định.

## 10. Chọn policy bằng câu hỏi nghiệp vụ

Một cách chọn:

1. Trường hợp này có thể hợp lệ khi nhiều rule cùng khớp không?
2. Nghiệp vụ cần tất cả kết quả hay chỉ một kết quả?
3. Nếu cần tất cả, thứ tự có nghĩa không?
4. Nếu có thứ tự, nó lấy từ vị trí rule hay ưu tiên của giá trị đầu ra?
5. Dữ liệu trả về và nơi sử dụng có giữ đúng nghĩa đó không?

| Nhu cầu | Policy trong phạm vi bài |
|---|---|
| Tất cả phát hiện, thứ tự không mang nghĩa | C không tổng hợp |
| Tất cả kết quả theo thứ tự rule được quản lý | R |
| Tất cả kết quả theo ưu tiên giá trị đã khai báo | O |
| Chỉ một cấp duyệt theo các nhánh loại trừ nhau | Cần policy/mô hình một kết quả; không dùng C/R/O để che chồng lấn |

Không chọn R chỉ vì bảng đang được xếp đẹp. Không chọn O chỉ vì muốn một danh sách “có vẻ quan trọng”. Cần xác nhận nguồn của thứ tự và cách người dùng sử dụng nó.

## 11. Giữ quyết định cấp duyệt là một kết quả đúng phạm vi

Ca duyệt chi dùng các dữ kiện bắt buộc:

1. Số tiền nguyên dương được kiểm tra trước; không làm tròn.
2. Số tiền hợp lệ nhưng thiếu chứng từ phải bổ sung trước chọn cấp.
3. Phiếu đủ điều kiện dưới 20 triệu đến trưởng bộ phận; từ 20 triệu đến giám đốc.
4. Đo chờ và sai cấp.

Bảng chọn cấp sau đủ điều kiện:

| Rule | Số tiền đã xác thực, đồng | Cấp |
|---|---:|---|
| A01 | < 20.000.000 | Trưởng bộ phận |
| A02 | >= 20.000.000 | Giám đốc |

Hai miền không giao nhau; một phiếu có đúng một cấp theo ngưỡng. Một policy như Unique phù hợp với yêu cầu không nhiều hơn một rule khớp, đồng thời vẫn phải kiểm tra độ bao phủ miền hợp lệ.

### 11.1. Đổi policy không sửa được lỗi chồng lấn

Nếu viết A01 là `<= 20000000` và A02 là `>= 20000000`, đúng 20 triệu khớp cả hai.

Đổi sang C, R hoặc O sẽ tạo một danh sách gồm hai kết quả. Nó không làm quy tắc trở thành đúng vì dữ kiện yêu cầu giám đốc tại đúng ngưỡng.

Không chọn phần tử đầu của R hoặc O để giấu kết quả sai. Cần sửa điều kiện A01 thành dưới 20 triệu, giữ A02 từ 20 triệu.

### 11.2. Trả nhiều kết quả không cho phép chọn cấp trước chứng từ

Phiếu 20 triệu thiếu chứng từ chưa được trả cấp giám đốc, kể cả khi một bảng đa kết quả muốn trả đồng thời “bổ sung chứng từ” và “giám đốc”.

Nếu tạo một bảng phát hiện độc lập cho mục đích khác, phải giữ phạm vi và không biến phát hiện thành việc chọn cấp sớm. Trong quy trình bài, bổ sung vẫn trước chọn cấp.

Ca hỗ trợ ở mục 4 không được dùng như một bộ điều kiện chứng từ cho phiếu chi. Hai ca có dữ liệu và mục đích khác nhau.

## 12. Gắn kết quả bảng với phép đo

Bài dùng quy ước:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa sai lệch đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Chưa bắt đầu tại chốt thì báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc thì báo thiếu dữ liệu. Thời điểm hoàn tất không thay mốc bắt đầu. Thời gian bổ sung ngoài hàng đợi cần đo riêng.

Ví dụ mẫu độc lập:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa: sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút: trung bình 20 phút trên đúng 3.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút: báo đang chờ.
- 1 phiếu đã bắt đầu nhưng thiếu mốc: báo thiếu dữ liệu.

Không đếm số phần tử danh sách DMN thành số phiếu. Một phiếu có ba yêu cầu bổ sung vẫn là một đơn vị nghiệp vụ; đó không phải ba phiếu hay ba lần phân công.

Để giải thích kết quả, cần giữ mã phiếu, phiên bản đầu vào, bảng/policy/phiên bản, rule khớp, kết quả và tác động phân công khi có.

## 13. Kiểm chứng khác nhau theo policy

| Nội dung kiểm tra | C không tổng hợp | R | O |
|---|---|---|---|
| Rule khớp đầy đủ | Kiểm tra tất cả đầu ra | Kiểm tra tất cả đầu ra | Kiểm tra tất cả đầu ra |
| Thứ tự danh sách | Không yêu cầu một chuỗi cố định | Phải theo thứ tự rule | Phải theo ưu tiên khai báo |
| Đổi vị trí rule | Không thay kỳ vọng về các phần tử khớp | Xem lại thứ tự mong đợi | Ưu tiên giá trị vẫn là căn cứ |
| Đổi ưu tiên đầu ra | Không tạo nghĩa thứ tự cho C | Không thay thứ tự rule | Có thể đổi thứ tự kết quả |
| Rule cùng trả một giá trị | Không tự giả định loại trùng | Giữ nghĩa từng rule khớp | Không tự suy thứ tự giữa các phần tử đồng hạng |

Với C, nếu kiểm tra so sánh danh sách đúng từng vị trí, một thứ tự hợp lệ khác có thể bị báo sai. Cần so nội dung và số lần xuất hiện theo hợp đồng, không vô tình biến C thành một tập tự loại trùng.

Với R, chỉ so tập phần tử sẽ bỏ lỗi thứ tự. Với O, phải có khai báo ưu tiên làm căn cứ, không lấy thứ tự quan sát hiện tại làm đáp án.

Nếu có giá trị chưa khai báo hoặc kiểu sai, cần xử lý theo hợp đồng và kiểm chứng trong công cụ, không tự đoán mức ưu tiên.

## 14. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Tính kết quả ba policy

Dùng bảng R01–R03, thứ tự và ưu tiên đã cho:

| Ca | `contactMissing` | `environmentMissing` | `stepsMissing` |
|---|---|---|---|
| T01 | true | true | true |
| T02 | false | true | true |
| T03 | true | false | true |
| T04 | false | false | false |

Yêu cầu:

1. Liệt kê rule khớp.
2. Viết danh sách kết quả với R và O.
3. Với C, nêu các phần tử cần có và yêu cầu về thứ tự.
4. Giải thích T04 khác trường hợp một cờ chưa xác nhận như thế nào.

### Bài 2. Đổi bảng, đổi ưu tiên

Các thay đổi độc lập:

1. Sắp lại rule theo R03, R01, R02 nhưng không đổi điều kiện hoặc đầu ra.
2. Giữ thứ tự rule cũ, đổi ưu tiên đầu ra thành môi trường, liên hệ, bước tái hiện.
3. Thêm R04 khớp và cùng trả BO_SUNG_LIEN_HE như R01.

Với đầu vào T01, nêu ảnh hưởng đến C, R và O. Không coi mã rule tự xác định thứ tự, không mặc định mọi policy tự loại trùng.

### Bài 3. Chọn policy

Chọn và giải thích:

- A: Trả tất cả phát hiện, bên nhận không dùng thứ tự.
- B: Trả mọi kết quả theo bố cục rule đã được nghiệp vụ quản lý.
- C: Trả mọi khuyến nghị theo danh sách mức ưu tiên giá trị.
- D: Chỉ cần một kết quả ưu tiên cao nhất.
- E: Phiếu đủ điều kiện có đúng một cấp theo ngưỡng duyệt chi.

Với D và E, giải thích vì sao không thể chỉ gọi chung là “đa kết quả có sắp xếp”.

### Bài 4. Phản biện cách dùng kết quả

Đánh giá:

1. C luôn trả theo thứ tự bảng trong môi trường thử, nên bên nhận chọn phần tử đầu làm quan trọng nhất.
2. R cho ba kết quả nên BPMN bắt buộc chạy ba task tuần tự.
3. O tự sắp theo chữ cái nếu không ghi ưu tiên.
4. Đổi bảng cấp duyệt từ Unique sang Collect để không còn báo nhiều rule khớp.
5. Phiếu 20 triệu thiếu chứng từ được trả cả “bổ sung” và “giám đốc”, nên đã đủ thông tin để đi tiếp.
6. Một phiếu có ba đầu ra được đếm là ba phiếu trong báo cáo hoàn thành.

### Bài 5. Kiểm tra cách đo

Dùng mẫu ở mục 12:

1. Tính sai cấp và chờ trung bình.
2. Nêu cách báo phiếu đang chờ và phiếu thiếu mốc.
3. Giải thích vì sao gửi bổ sung nhiều lần không tạo nhiều phiếu trong mẫu số.
4. Nếu có thêm một phiếu thiếu chứng từ bị phân công, phân loại thế nào?
5. Có thể từ danh sách đầu ra hoặc thứ tự O suy ra thời gian bắt đầu xem xét không?

## 15. Tự đối chiếu

### Đối chiếu Bài 1

Để bảng gọn, gọi L là liên hệ, M là môi trường, B là bước tái hiện. Đây chỉ là ký hiệu viết tắt của các mã đầu ra đã định nghĩa.

| Ca | Rule khớp | R | O | C |
|---|---|---|---|---|
| T01 | R01, R02, R03 | [L, M, B] | [B, L, M] | Có L, M, B; không cam kết thứ tự |
| T02 | R02, R03 | [M, B] | [B, M] | Có M, B; không cam kết thứ tự |
| T03 | R01, R03 | [L, B] | [B, L] | Có L, B; không cam kết thứ tự |
| T04 | Không có rule | [] theo hợp đồng ví dụ | [] theo hợp đồng ví dụ | [] theo hợp đồng ví dụ |

T04 có ba cờ đã kiểm tra đều false. Một cờ chưa xác nhận là thiếu căn cứ đầu vào, không được thay false rồi kết luận không có phát hiện.

Cần giữ nghĩa đầy đủ: [] chỉ nói không có yêu cầu từ các rule trong phạm vi, không chứng minh mọi thông tin của phiếu đã đủ.

### Đối chiếu Bài 2

Thay đổi 1:

- C vẫn cần cả L, M, B, không cam kết thứ tự.
- R đổi thành [B, L, M].
- O vẫn [B, L, M] theo ưu tiên đã khai báo.

Việc R và O tình cờ giống nhau sau sắp lại không làm chúng trở thành cùng một policy.

Thay đổi 2:

- C vẫn không có nghĩa ưu tiên.
- R vẫn [L, M, B].
- O đổi thành [M, L, B].

Thay đổi 3:

- C không tổng hợp cần phản ánh đầu ra của cả các rule khớp, không tự gộp L chỉ vì cùng mã.
- R đặt đầu ra R04 tại vị trí tương ứng trong thứ tự rule.
- O đặt hai giá trị L vào cùng nhóm ưu tiên L; không suy một thứ tự nguồn giữa chúng chỉ từ policy O.

Cần kiểm tra R04 là trùng không cần thiết hay một căn cứ riêng. Nếu muốn gộp thông báo, đặc tả cách gộp và giữ truy vết thay vì mặc định.

### Đối chiếu Bài 3

A phù hợp C không tổng hợp.

B phù hợp R khi thứ tự rule thật sự là hợp đồng cần giữ.

C phù hợp O với khai báo ưu tiên giá trị.

D cần câu hỏi/mô hình một kết quả, chẳng hạn đánh giá một policy chọn theo ưu tiên phù hợp; O vẫn trả tất cả kết quả khớp. Không cắt bỏ phần còn lại mà không xác nhận hợp đồng.

E cần các rule loại trừ nhau, một cấp theo ngưỡng. Unique là một lựa chọn phù hợp cho yêu cầu không nhiều hơn một rule khớp, cùng việc kiểm tra độ bao phủ. C/R/O không sửa được điều kiện chồng lấn.

### Đối chiếu Bài 4

1. Không được dựa vào thứ tự quan sát của C như một bảo đảm ưu tiên. Cần hợp đồng và policy đúng nghĩa.
2. Danh sách R có thứ tự không tự tạo quan hệ task tuần tự. BPMN phải mô tả hành vi thực hiện.
3. O cần ưu tiên giá trị được khai báo; không tự suy chữ cái hoặc mức lớn nhỏ.
4. Đổi policy chỉ làm chồng lấn trở thành nhiều kết quả, không sửa căn cứ cấp duyệt.
5. Thiếu chứng từ phải bổ sung trước chọn cấp. Trả giám đốc đồng thời đã vi phạm điều kiện đó.
6. Đếm sai đơn vị. Một phiếu có nhiều kết quả vẫn là một phiếu; số phát hiện là một chỉ số khác.

### Đối chiếu Bài 5

Sai cấp là **1/5 = 20%**. Chờ trung bình trên ba phiếu đủ mốc là **20 phút**.

Báo một phiếu chưa bắt đầu với tuổi hàng đợi 40 phút và một phiếu đã bắt đầu nhưng thiếu mốc. Không gán hai giá trị bằng 0.

Gửi bổ sung thuộc vòng đời cùng mã phiếu; có thể đếm riêng số lượt nhưng không tạo mã phiếu mới cho mẫu số nếu đơn vị đang đo là phiếu.

Phiếu thiếu chứng từ bị phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp đã định nghĩa. Vẫn phải báo lỗi đó để một chỉ số không che sai lệch khác.

Thứ tự kết quả O hoặc R không phải dấu thời gian bắt đầu thực tế. Cần sự kiện phân công và xem xét đúng nghĩa.

## 16. Hoàn thiện hợp đồng đa kết quả

Một bảng đa kết quả cần câu hỏi rõ, rule khớp có chủ đích, hit policy, khai báo ưu tiên nếu có và cách nơi sử dụng xử lý danh sách. Các ca kiểm chứng phải phù hợp với ý nghĩa thứ tự, dữ liệu chưa biết và kết quả lặp.

Collect trả tất cả mà không cam kết thứ tự; Rule Order giữ thứ tự rule; Output Order dùng ưu tiên giá trị được khai báo. Sự khác biệt đó phải được giữ khi hiển thị, tạo công việc, kiểm chứng và thay đổi bảng.

Chọn đúng policy giúp người đọc hiểu danh sách nói gì. Giữ đúng điều kiện đầu vào và câu hỏi nghiệp vụ giúp tránh dùng một danh sách hợp lệ về cấu trúc để che một quyết định sai.
