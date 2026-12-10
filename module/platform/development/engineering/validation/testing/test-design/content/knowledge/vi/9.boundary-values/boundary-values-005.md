# Biên của số nguyên, số thực và độ chính xác biểu diễn

Phân tích giá trị biên tập trung vào những điểm mà hành vi của hệ thống có thể chuyển từ hợp lệ sang không hợp lệ, hoặc từ một kết quả nghiệp vụ sang kết quả khác. Với dữ liệu số, lỗi thường xuất hiện ở giới hạn nhỏ nhất, lớn nhất, bước tăng nhỏ nhất, giới hạn kiểu dữ liệu và điểm làm tròn. Một phép so sánh sai một đơn vị, phép tính tràn số hoặc sai số biểu diễn nhỏ cũng có thể làm thay đổi quyết định của hệ thống.

Thiết kế test cho số nguyên và số thực cần hiểu rõ miền giá trị mà nghiệp vụ cho phép, cách dữ liệu được lưu trữ và quy tắc so sánh. Số nguyên có các giá trị rời rạc nên có thể xác định phần tử liền kề bằng cách cộng hoặc trừ một đơn vị. Số thực về mặt toán học có thể nhận vô số giá trị trong một khoảng, nhưng máy tính chỉ biểu diễn được một tập hữu hạn các giá trị. Với số thập phân có quy tắc làm tròn, “giá trị liền kề” phụ thuộc vào độ chính xác nghiệp vụ được quy định.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là chuyển yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Bài viết này trình bày cách xác định biên số nguyên, biên số thực, độ chính xác biểu diễn và cách xây dựng test có thể tái lập.

## 1. Xác định đúng loại biên cần kiểm tra

Một trường số có thể chịu nhiều loại giới hạn cùng lúc. Trước khi chọn dữ liệu, hãy phân biệt các loại biên sau:

| Loại biên | Ý nghĩa | Ví dụ |
|---|---|---|
| Biên nghiệp vụ | Giới hạn do quy tắc sản phẩm hoặc chính sách đặt ra | Tuổi từ 18 đến 65; đơn hàng tối thiểu 100.000đ |
| Biên kiểu dữ liệu | Giới hạn mà kiểu lưu trữ hoặc giao thức có thể biểu diễn | Số nguyên 32 bit có dấu; kiểu decimal có precision và scale cố định |
| Biên định dạng | Giới hạn về số chữ số, số chữ số thập phân hoặc dạng đầu vào | Tối đa 2 chữ số sau dấu thập phân |
| Biên tính toán | Giới hạn phát sinh trong phép cộng, nhân, chia hoặc chuyển đổi | Tổng số lượng vượt miền số nguyên; phép nhân gây overflow |
| Biên làm tròn | Điểm mà quy tắc làm tròn đổi kết quả | 1,005 được làm tròn thành 1,01 theo half-up ở hai chữ số thập phân |
| Biên so sánh số thực | Điểm gần một giá trị mà sai số biểu diễn có thể ảnh hưởng điều kiện | So sánh kết quả tính với ngưỡng 0,3 |

Một giá trị có thể nằm trong miền nghiệp vụ nhưng không biểu diễn được bằng kiểu dữ liệu đang dùng. Ngược lại, kiểu dữ liệu có thể lưu được một giá trị rất lớn nhưng nghiệp vụ không cho phép. Test cần bao phủ cả hai lớp giới hạn và xác minh hệ thống xử lý đúng ở từng lớp.

## 2. Biên của số nguyên

Số nguyên có miền giá trị rời rạc. Nếu một trường chấp nhận mọi số nguyên từ `min` đến `max`, bao gồm cả hai đầu mút, tập giá trị hợp lệ là:

`min <= x <= max`

Với miền này, các giá trị thường được chọn ở hai phía của mỗi biên là:

- Phía dưới: `min - 1`, `min`, `min + 1`.
- Phía trên: `max - 1`, `max`, `max + 1`.

Ví dụ, chính sách cho phép người dùng từ 18 đến 65 tuổi, tính cả hai tuổi giới hạn:

| Test | Giá trị tuổi | Kết quả kỳ vọng |
|---|---:|---|
| INT-01 | 17 | Từ chối vì chưa đạt tuổi tối thiểu |
| INT-02 | 18 | Chấp nhận tại biên dưới |
| INT-03 | 19 | Chấp nhận ngay phía trong biên dưới |
| INT-04 | 64 | Chấp nhận ngay phía trong biên trên |
| INT-05 | 65 | Chấp nhận tại biên trên |
| INT-06 | 66 | Từ chối vì vượt tuổi tối đa |

Nếu yêu cầu quy định điều kiện nghiêm ngặt, ví dụ `min < x < max`, thì chính `min` và `max` là không hợp lệ. Không thể dùng cùng expected result như trường hợp hai đầu mút được bao gồm. Hãy chuyển điều kiện trong đặc tả thành biểu thức rõ ràng trước khi viết test.

### 2.1. Biên khi bước tăng lớn hơn một

Không phải trường số nguyên nào cũng chấp nhận mọi số nguyên liên tiếp. Một trường có thể yêu cầu số lượng là bội số của 5, số trang phải bắt đầu từ 1 và tăng theo bước 1, hoặc mã phiên bản chỉ nhận các giá trị cách nhau theo quy tắc riêng.

Nếu miền hợp lệ tăng theo bước `s`, giá trị hợp lệ gần biên có thể là `min`, `min + s` ở phía trong và giá trị gần nhất ngoài miền là `min - s` (nếu giá trị đó thuộc miền đầu vào có thể gửi). Ví dụ, số lượng kiện hàng phải là bội số của 5 và không nhỏ hơn 10:

| Giá trị | Kết quả kỳ vọng |
|---:|---|
| 5 | Không hợp lệ vì dưới mức tối thiểu |
| 10 | Hợp lệ tại biên dưới |
| 15 | Hợp lệ tại bước kế tiếp |
| 12 | Không hợp lệ vì không đúng bước tăng |

Trong trường hợp này, chỉ kiểm tra `min - 1`, `min` và `min + 1` sẽ không đủ để xác minh quy tắc bước tăng. Cần thêm giá trị không thuộc lưới hợp lệ, ví dụ 12, và giá trị liền kề hợp lệ là 15.

### 2.2. Biên của kiểu số nguyên và phép tính

Kiểu số nguyên có giới hạn lưu trữ riêng. Ví dụ, số nguyên 32 bit có dấu thường có miền từ `-2^31` đến `2^31 - 1`. Nếu phép tính vượt miền này, tùy ngôn ngữ và kiểu dữ liệu, hệ thống có thể báo lỗi, tràn vòng, chuyển sang kiểu rộng hơn hoặc tạo hành vi không xác định theo hợp đồng của nền tảng.

Các test nên kiểm tra:

- Giá trị nhỏ nhất và lớn nhất mà kiểu dữ liệu cho phép.
- Giá trị ngay bên ngoài miền có thể biểu diễn khi giao thức đầu vào cho phép gửi.
- Phép cộng hoặc trừ tại biên, ví dụ `MAX + 1` và `MIN - 1`.
- Phép nhân có kết quả vượt miền dù từng toán hạng đều hợp lệ.
- Chuyển đổi giữa kiểu có dấu và không dấu, giữa kiểu hẹp và kiểu rộng.
- Phân tích chuỗi số có nhiều chữ số, dấu âm, dấu cộng hoặc số 0 ở đầu theo hợp đồng API.

Ví dụ, hai số lượng đều nằm trong giới hạn nhưng tổng của chúng vượt giới hạn kiểu lưu trữ. Nếu chỉ xác thực từng đầu vào, hệ thống có thể bỏ sót overflow ở bước cộng. Vì vậy, cần kiểm tra cả giá trị đầu vào lẫn kết quả trung gian và kết quả cuối cùng.

## 3. Biên của số thực và số thập phân

Số thực có thể được mô tả theo nhiều cách. Trong nghiệp vụ, người dùng thường nhập số thập phân như 12,50 hoặc 0,125. Trong chương trình, giá trị có thể được lưu dưới dạng dấu phẩy động nhị phân (binary floating point), số thập phân chính xác (decimal) hoặc số nguyên đã nhân theo một hệ số. Các cách lưu trữ này có hành vi khác nhau khi so sánh và tính toán.

### 3.1. Số thực có độ chính xác thập phân được quy định

Nếu yêu cầu nói trường tiền có hai chữ số thập phân, đơn vị nhỏ nhất hợp lệ là 0,01. Với ngưỡng 500.000,00, các giá trị lân cận theo độ chính xác nghiệp vụ là:

| Vị trí | Giá trị | Ý nghĩa |
|---|---:|---|
| Sát dưới | 499.999,99 | Giá trị hợp lệ ngay dưới ngưỡng |
| Tại biên | 500.000,00 | Giá trị đúng ngưỡng |
| Sát trên | 500.000,01 | Giá trị hợp lệ ngay trên ngưỡng |

Đây là cách chọn biên phù hợp khi hệ thống chỉ chấp nhận hai chữ số thập phân. Không nên dùng một số rất gần như `499999.999999` nếu hợp đồng đầu vào quy định phải có tối đa hai chữ số thập phân; đó có thể là test định dạng hoặc scale, không phải giá trị liền kề theo độ chính xác nghiệp vụ.

### 3.2. Số dấu phẩy động nhị phân

Các kiểu `float` hoặc `double` thường lưu số theo chuẩn dấu phẩy động nhị phân. Một số thập phân hữu hạn như 0,5 có biểu diễn nhị phân chính xác, nhưng các số như 0,1 và 0,2 thường không có biểu diễn nhị phân hữu hạn. Máy tính lưu giá trị gần nhất có thể biểu diễn, vì vậy một phép tính như `0.1 + 0.2` có thể cho kết quả gần 0,3 thay vì bằng chính xác 0,3.

Điều này có thể ảnh hưởng đến điều kiện so sánh:

```text
if (calculatedTotal == 0.3) {
    // nhánh xử lý có thể không được chạy như mong đợi
}
```

Với số dấu phẩy động, so sánh bằng tuyệt đối thường không phù hợp cho kết quả tính toán. Cách kiểm tra cần dựa trên dung sai (tolerance) được xác định từ yêu cầu và độ chính xác của phép tính. Một dạng so sánh phổ biến là:

`abs(actual - expected) <= max(absTolerance, relTolerance * max(abs(actual), abs(expected)))`

Trong đó:

- `absTolerance` là dung sai tuyệt đối, hữu ích khi giá trị gần 0.
- `relTolerance` là dung sai tương đối, giúp dung sai thay đổi theo độ lớn của giá trị.
- Các ngưỡng phải xuất phát từ yêu cầu về độ chính xác, đơn vị đo và sai số được chấp nhận.

Không chọn một epsilon tùy ý cho mọi trường số. Dung sai quá lớn có thể làm test chấp nhận sai lệch đáng kể; dung sai quá nhỏ có thể khiến test thất bại do khác biệt biểu diễn không có ý nghĩa nghiệp vụ.

### 3.3. Giá trị liền kề có thể biểu diễn

Với số dấu phẩy động, không thể dùng một bước thập phân cố định để mô tả giá trị kế tiếp trong mọi miền. Khoảng cách giữa hai giá trị biểu diễn được phụ thuộc vào độ lớn của số. Ở vùng có độ lớn lớn hơn, khoảng cách giữa các giá trị biểu diễn liên tiếp cũng thường lớn hơn.

Khi cần kiểm tra sát một ngưỡng `b`, có thể dùng khái niệm giá trị biểu diễn được liền trước và liền sau ngưỡng, thường được tạo bằng hàm tương đương `nextafter(b, -infinity)` và `nextafter(b, +infinity)` trong môi trường hỗ trợ. Các giá trị này hữu ích khi kiểm tra thuật toán số học, thư viện toán hoặc điều kiện so sánh ở mức biểu diễn máy.

Tuy nhiên, không phải mọi bài test nghiệp vụ đều cần kiểm tra ULP (unit in the last place) hoặc giá trị biểu diễn liền kề. Nếu yêu cầu chỉ chấp nhận hai chữ số thập phân, hãy dùng bước 0,01 cho test nghiệp vụ; dành kiểm tra giá trị liền kề nhị phân cho những thành phần mà sai số dấu phẩy động có ý nghĩa.

## 4. Độ chính xác, scale và làm tròn

Độ chính xác (precision) và scale thường được dùng khi mô tả kiểu decimal. Precision là tổng số chữ số có thể lưu; scale là số chữ số ở phần thập phân. Ví dụ, `DECIMAL(8,2)` thường cho phép tối đa tám chữ số tổng cộng, trong đó hai chữ số ở bên phải dấu thập phân. Miền tối đa theo kiểu và quy ước dấu cần được xác định cụ thể theo hệ quản trị dữ liệu hoặc nền tảng sử dụng.

Với trường decimal, cần kiểm tra các nhóm sau:

- Giá trị đúng scale, chẳng hạn 12,34 khi scale là 2.
- Giá trị có ít chữ số thập phân hơn, chẳng hạn 12,3; xác định hệ thống có tự bổ sung số 0 hay không.
- Giá trị có nhiều chữ số thập phân hơn, chẳng hạn 12,345; xác định hệ thống từ chối hay làm tròn.
- Giá trị tại giới hạn precision và giá trị vượt giới hạn.
- Giá trị âm, số 0 và giá trị rất nhỏ nếu nghiệp vụ cho phép hoặc cần từ chối.

Làm tròn là quy tắc nghiệp vụ, không nên để mặc định của ngôn ngữ hoặc cơ sở dữ liệu quyết định ngoài ý muốn. Các chính sách phổ biến gồm half-up, half-even, floor và truncate; chúng có thể tạo kết quả khác nhau tại điểm giữa. Ví dụ, khi làm tròn đến hai chữ số thập phân, giá trị 1,005 có thể cho kết quả 1,01 theo half-up hoặc 1,00 theo half-even tùy chữ số giữ lại và quy tắc tie-breaking. Cần xác định rõ cách xử lý số âm và thời điểm làm tròn.

Ví dụ tập test cho quy tắc half-up đến hai chữ số thập phân:

| Đầu vào decimal | Kết quả làm tròn kỳ vọng |
|---:|---:|
| 1,004 | 1,00 |
| 1,005 | 1,01 |
| 1,006 | 1,01 |
| -1,005 | -1,01 nếu chính sách half-up được định nghĩa là làm tròn xa số 0 tại điểm giữa |

Bảng này chỉ đúng khi hệ thống dùng số thập phân chính xác và chính sách được định nghĩa như mô tả. Nếu chuyển đầu vào sang binary float trước khi làm tròn, giá trị gần điểm giữa có thể bị lưu hơi thấp hoặc hơi cao, dẫn tới kết quả khác mong đợi. Test cần xác định kiểu dữ liệu tại từng bước, không chỉ giá trị được hiển thị trên giao diện.

## 5. Chọn kỹ thuật kiểm thử biên cho từng dạng số

### 5.1. Kiểm thử hai giá trị và ba giá trị

Phân tích giá trị biên hai giá trị (two-value boundary testing) thường chọn giá trị ngay trong và ngay ngoài biên. Phân tích ba giá trị (three-value boundary testing) chọn thêm một giá trị tiếp theo ở phía trong hoặc ngoài để tăng khả năng phát hiện lỗi lệch một đơn vị.

Với biên dưới bao gồm `min`, có thể chọn `min - 1`, `min` và `min + 1`. Với biên trên bao gồm `max`, chọn `max - 1`, `max` và `max + 1`. Đối với số thực decimal, “ngay bên cạnh” phải dựa vào scale; đối với float nhị phân, cần cân nhắc giá trị biểu diễn được liền kề nếu mục tiêu là kiểm tra thuật toán số.

### 5.2. Kiểm tra kết hợp biên và lớp tương đương

Biên thường là nơi hai lớp tương đương gặp nhau. Hãy kiểm tra ít nhất một đại diện thông thường của mỗi lớp và các giá trị sát điểm chuyển. Nếu trường có nhiều biên độc lập, ví dụ số tiền vừa có min vừa có max, cần kiểm tra cả hai phía và các giá trị đúng tại mỗi giới hạn.

Nếu một biên phụ thuộc vào trường khác, ví dụ hạn mức tín dụng khác theo loại tài khoản, hãy kiểm tra biên ở từng điều kiện có thể làm thay đổi hạn mức. Không nhân mọi biên với mọi trường một cách máy móc; ưu tiên những tương tác có quy tắc hoặc rủi ro thực tế.

### 5.3. Kiểm tra biên của kết quả tính toán

Ngoài đầu vào, kết quả phép tính cũng có thể chạm biên. Ví dụ, đơn giá và số lượng đều hợp lệ nhưng tích của chúng vượt giới hạn tổng tiền; hoặc mỗi phần tử đều nhỏ hơn max nhưng tổng cộng vượt max. Cần thiết kế test cho:

- Cộng dồn đến đúng giới hạn và vượt giới hạn một bước.
- Nhân hai toán hạng hợp lệ tạo kết quả vượt miền lưu trữ.
- Chia cho số rất nhỏ, chia cho 0 hoặc tạo kết quả không hữu hạn nếu kiểu số cho phép.
- Chuyển đổi đơn vị hoặc scale làm mất chữ số có ý nghĩa.
- Làm tròn ở từng dòng so với làm tròn tổng cuối cùng.

Kết quả kỳ vọng phải nêu rõ hệ thống từ chối, giới hạn, làm tròn hay dùng kiểu dữ liệu rộng hơn. Không tự suy đoán rằng overflow sẽ luôn tạo exception hoặc luôn được phát hiện.

## 6. Ví dụ thiết kế test cho trường tiền

Giả sử một API nhận `amount` theo đơn vị tiền tệ, cho phép từ 0,00 đến 999.999,99, tối đa hai chữ số thập phân, không chấp nhận số âm và dùng quy tắc half-up khi tính thuế đến hai chữ số. Đây là chính sách giả định để minh họa; hệ thống thực tế cần dùng đúng giới hạn và quy tắc đã được xác nhận.

| Test ID | Đầu vào | Mục tiêu | Kết quả kỳ vọng |
|---|---:|---|---|
| AMT-01 | -0,01 | Dưới biên thấp nhất | Từ chối vì số tiền âm |
| AMT-02 | 0,00 | Đúng biên thấp nhất | Chấp nhận nếu số 0 được phép |
| AMT-03 | 0,01 | Bước nhỏ nhất hợp lệ | Chấp nhận |
| AMT-04 | 999.999,98 | Sát dưới biên trên | Chấp nhận |
| AMT-05 | 999.999,99 | Đúng biên trên | Chấp nhận |
| AMT-06 | 1.000.000,00 | Vượt biên trên | Từ chối vì vượt giới hạn nghiệp vụ |
| AMT-07 | 12,3 | Thiếu chữ số ở scale | Chấp nhận và chuẩn hóa thành 12,30 nếu hợp đồng quy định |
| AMT-08 | 12,345 | Vượt scale | Từ chối hoặc làm tròn theo đúng hợp đồng API; không được để hành vi không xác định |
| AMT-09 | 1,005 | Điểm giữa làm tròn | 1,01 theo half-up |
| AMT-10 | Giá trị vượt precision kiểu lưu trữ | Biên kiểu dữ liệu | Trả lỗi có kiểm soát, không cắt cụt hoặc lưu sai giá trị |

Đối với AMT-08, cần xác nhận chính sách trước khi cố định expected result. Nếu API từ chối nhiều hơn hai chữ số thập phân, test phải kiểm tra thông báo và mã lỗi. Nếu API tự làm tròn, test phải kiểm tra quy tắc làm tròn và giá trị được lưu. Không thể dùng một expected result chung cho hai hợp đồng khác nhau.

## 7. Ví dụ kiểm tra sai số dấu phẩy động

Giả sử một thành phần tính toán khoảng cách dùng `double` và quyết định một điểm có nằm trong bán kính `r` hay không. Quy tắc toán học là khoảng cách `d` không vượt quá `r`. Test cần kiểm tra ba trường hợp quanh ngưỡng:

| Test | Quan hệ giữa d và r | Kết quả kỳ vọng |
|---|---|---|
| GEO-01 | `d` nhỏ hơn `r` một lượng có ý nghĩa theo độ chính xác yêu cầu | Nằm trong vùng |
| GEO-02 | `d` đúng ngưỡng theo dữ liệu chuẩn | Nằm trong vùng nếu biên được bao gồm |
| GEO-03 | `d` lớn hơn `r` một lượng vượt dung sai cho phép | Ngoài vùng |

Nếu dữ liệu được tính qua nhiều phép toán dấu phẩy động, test cần xác định dung sai phù hợp với đơn vị và sai số thuật toán. Có thể bổ sung trường hợp sát ngưỡng trong phạm vi dung sai để xác minh chính sách xử lý, nhưng không nên coi mọi sai lệch nhỏ đều là hợp lệ. Cần có test ở cả hai phía của ngưỡng dung sai để phát hiện việc chọn epsilon quá rộng.

Khi cần kiểm tra mức biểu diễn máy, hãy tạo giá trị dấu phẩy động liền trước và liền sau ngưỡng bằng công cụ phù hợp với ngôn ngữ. Ghi lại kiểu số, giá trị thập phân được in ra và biểu diễn thực tế nếu có thể. Điều này giúp tái lập lỗi mà chỉ ghi một chuỗi thập phân làm tròn có thể không đủ.

## 8. Viết test case có thể truy vết

Một test giá trị biên cần có đủ thông tin để người khác hiểu vì sao chọn giá trị đó và có thể chạy lại:

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã duy nhất |
| Yêu cầu | Mã yêu cầu và biểu thức giới hạn đã xác nhận |
| Kiểu dữ liệu | Integer, float, double, decimal hoặc kiểu cụ thể của API/database |
| Biên | Biên nghiệp vụ, biên kiểu dữ liệu, scale hoặc điểm làm tròn |
| Giá trị đầu vào | Giá trị chính xác, đơn vị và định dạng gửi đi |
| Tiền điều kiện | Trạng thái tài khoản, cấu hình precision/scale và dữ liệu liên quan |
| Bước thực hiện | API, thao tác hoặc phép tính cần chạy |
| Kết quả kỳ vọng | Chấp nhận, từ chối, giá trị sau chuẩn hóa/làm tròn hoặc lỗi có kiểm soát |
| Bằng chứng | Giá trị trả về, dữ liệu lưu, log hoặc mã lỗi |

Với số thực, nên ghi cả cách tạo dữ liệu và kiểu dữ liệu ở từng bước. Hai chuỗi `0.3` và kết quả của phép cộng `0.1 + 0.2` có thể đi vào chương trình theo những đường khác nhau. Với tiền, cần ghi rõ đơn vị nhỏ nhất, scale, quy tắc làm tròn và thời điểm làm tròn.

## 9. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng `min - 1` cho mọi trường số | Sai với số thực có scale hoặc trường có bước tăng lớn hơn 1 | Xác định đơn vị và bước hợp lệ nhỏ nhất |
| Nhầm biên nghiệp vụ với biên kiểu dữ liệu | Có thể bỏ sót overflow hoặc từ chối nhầm giá trị hợp lệ | Kiểm tra cả hai miền và phép tính trung gian |
| So sánh float bằng tuyệt đối | Test không ổn định hoặc nhánh so sánh sai | Dùng dung sai có căn cứ hoặc kiểu decimal phù hợp |
| Dùng một epsilon cho mọi độ lớn | Chấp nhận sai số quá lớn hoặc quá nhỏ | Xác định dung sai tuyệt đối/tương đối theo miền |
| Coi số thập phân hiển thị là giá trị lưu thực tế | Bỏ sót sai số do chuyển đổi sang binary float | Kiểm tra kiểu lưu trữ và các phép chuyển đổi |
| Không quy định cách làm tròn | Kết quả khác nhau giữa ngôn ngữ, thư viện hoặc cơ sở dữ liệu | Đặc tả rõ half-up, half-even, truncate hoặc chính sách khác |
| Chỉ kiểm tra đầu vào mà không kiểm tra kết quả phép tính | Bỏ sót overflow, mất scale hoặc làm tròn sai | Tạo test cho cộng, nhân, chia và tổng hợp |
| Chọn lớp không đồng nhất | Giá trị đại diện không phản ánh mọi nhánh xử lý | Chia lớp theo hành vi và xác nhận quy tắc |

## 10. Quy trình thiết kế và rà soát

1. **Đọc điều kiện nghiệp vụ:** xác định min, max, bao gồm hay loại trừ biên, đơn vị, bước tăng và quy tắc làm tròn.
2. **Xác định kiểu dữ liệu:** làm rõ kiểu ở giao diện, API, tầng xử lý và cơ sở dữ liệu; ghi precision, scale và miền lưu trữ.
3. **Phân lớp đầu vào:** chia lớp hợp lệ, không hợp lệ và các lớp có hành vi khác nhau; không gộp dữ liệu sai nếu phản hồi khác nhau.
4. **Chọn giá trị biên:** lấy giá trị tại biên, ngay phía trong và ngay phía ngoài theo bước nhỏ nhất có ý nghĩa.
5. **Kiểm tra phép tính:** xét overflow, underflow, sai số tích lũy, chuyển đổi kiểu, làm tròn và kết quả trung gian.
6. **Chọn cách so sánh:** dùng so sánh chính xác cho số nguyên/decimal chính xác; dùng tolerance hoặc kiểm tra giá trị biểu diễn liền kề cho số dấu phẩy động theo yêu cầu.
7. **Viết expected result:** nêu rõ chấp nhận, từ chối, chuẩn hóa, làm tròn hoặc lỗi có kiểm soát; xác nhận các quy tắc chưa rõ với chủ sở hữu nghiệp vụ.
8. **Truy vết và duy trì:** liên kết test với yêu cầu, biên và kiểu dữ liệu; cập nhật khi giới hạn, scale hoặc nền tảng lưu trữ thay đổi.

Trước khi kết thúc, hãy kiểm tra: đã bao phủ cả hai phía của mỗi biên chưa; có kiểm tra đúng giá trị tại biên không; bước nhỏ nhất có đúng với đơn vị nghiệp vụ không; có tách biên nghiệp vụ khỏi biên kiểu dữ liệu không; phép tính trung gian có thể tràn không; quy tắc scale và làm tròn đã rõ chưa; và dung sai số thực có căn cứ đo lường không?

## 11. Kết luận

Kiểm thử biên số nguyên chủ yếu dựa vào giá trị rời rạc liền kề, giới hạn kiểu và kết quả phép tính. Kiểm thử số thực cần xem xét cả độ chính xác nghiệp vụ lẫn cách máy tính biểu diễn giá trị. Với decimal có scale cố định, bước nhỏ nhất thường đến từ số chữ số thập phân được cho phép; với binary floating point, khoảng cách giữa các giá trị biểu diễn thay đổi theo độ lớn và phép so sánh cần dung sai phù hợp.

Một bộ test tốt phải xác định đúng loại biên, đơn vị, kiểu dữ liệu và chính sách làm tròn; kiểm tra giá trị tại biên và hai phía; đồng thời xác minh kết quả của các phép tính. Khi mọi giá trị được gắn với yêu cầu và kết quả kỳ vọng rõ ràng, test biên có thể phát hiện lỗi lệch một đơn vị, overflow, sai scale và sai số biểu diễn trước khi chúng ảnh hưởng đến người dùng.
