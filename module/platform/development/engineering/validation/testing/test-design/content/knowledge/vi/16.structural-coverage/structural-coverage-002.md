# Statement coverage và hành vi chưa được kiểm chứng chỉ bằng số dòng

Khi chạy test, một công cụ có thể báo rằng 80%, 90% hoặc 100% mã nguồn đã được thực thi. Con số đó cho biết test đã đi qua bao nhiêu phần mã được công cụ đo, nhưng không tự chứng minh chương trình trả kết quả đúng. Một câu lệnh có thể đã chạy mà không có assertion kiểm tra kết quả; một nhánh điều kiện có thể chưa từng được đi qua; hoặc test có thể dùng dữ liệu quá đơn giản để phát hiện lỗi.

**Statement coverage** đo tỷ lệ câu lệnh thực thi đã được chạy ít nhất một lần trong phạm vi đo. Nó hữu ích để tìm phần mã chưa được thực thi và đánh giá độ rộng của bộ test. Tuy nhiên, không nên nhầm statement coverage với số dòng được tô màu trong báo cáo, cũng không nên xem tỷ lệ cao là bằng chứng đầy đủ về hành vi.

Bài học này giải thích cách đọc statement coverage, phân biệt nó với line coverage và branch coverage, nhận diện hành vi còn chưa được kiểm chứng dù tỷ lệ cao, và dùng dữ liệu coverage để cải thiện test case có expected result, assertion và khả năng truy vết.

Sau bài học, người học có thể:

- Giải thích statement coverage đo điều gì và cách diễn giải tỷ lệ.
- Phân biệt statement coverage với line, branch và condition coverage.
- Nhận ra trường hợp mọi câu lệnh đã chạy nhưng một nhánh hoặc hành vi vẫn chưa được kiểm tra.
- Phân biệt việc thực thi mã với việc xác minh kết quả bằng assertion.
- Dùng báo cáo coverage để tìm khoảng trống, rồi bổ sung test dựa trên yêu cầu và rủi ro.
- Đánh giá giới hạn của coverage và tránh tối ưu con số thay cho chất lượng kiểm thử.

## 1. Statement coverage là gì?

Statement coverage (bao phủ câu lệnh) là tỷ lệ các câu lệnh thực thi được công cụ ghi nhận đã chạy ít nhất một lần trong quá trình thực hiện bộ test.

\[
\text{Statement coverage} =
\frac{\text{Số câu lệnh thực thi đã chạy}}{\text{Tổng số câu lệnh thực thi trong phạm vi đo}}
\times 100\%
\]

Ví dụ, nếu công cụ nhận diện 100 câu lệnh thực thi và test đã chạy qua 85 câu lệnh, statement coverage là 85%.

Một câu lệnh được tính là đã bao phủ khi luồng thực thi đi qua nó. Chỉ số này không nhất thiết cho biết:

- Kết quả của câu lệnh có đúng hay không.
- Giá trị đầu vào nào đã làm câu lệnh chạy.
- Mọi hướng của một điều kiện đã được kiểm tra chưa.
- Các kết quả trả về hoặc tác động phụ đã được assertion xác minh chưa.
- Tổ hợp trạng thái và dữ liệu quan trọng đã được thử chưa.

### 1.1. Câu lệnh thực thi là gì?

Câu lệnh thực thi là một đơn vị mã có thể được thực hiện, ví dụ phép gán, lời gọi hàm, câu lệnh trả về, thao tác ghi dữ liệu hoặc biểu thức điều khiển tùy ngôn ngữ và công cụ đo.

Ví dụ:

```javascript
let fee = 30000;
if (eligibleTotal >= 500000) {
  fee = 0;
}
return fee;
```

Các công cụ khác nhau có thể xác định đơn vị đo và cách xử lý biểu thức điều khiển hơi khác nhau. Vì vậy, khi đọc báo cáo cần biết công cụ đang hiển thị statement coverage, line coverage hay một chỉ số khác; không suy ra loại coverage chỉ từ màu sắc của editor.

### 1.2. Cách tính tỷ lệ

Giả sử một module có 40 câu lệnh thực thi trong phạm vi đo. Sau khi chạy test, công cụ ghi nhận 32 câu lệnh đã được chạy:

\[
\frac{32}{40} \times 100\% = 80\%
\]

Kết quả 80% có nghĩa là 8 câu lệnh chưa được thực thi trong lần chạy đó. Nó không có nghĩa 80% yêu cầu đã được kiểm tra hoặc 80% hành vi đúng.

Tỷ lệ cũng phụ thuộc vào phạm vi được đo. Nếu loại trừ thư mục, module, mã sinh tự động hoặc mã không được instrument, mẫu số sẽ thay đổi. Khi so sánh hai báo cáo, cần bảo đảm phạm vi, công cụ, cấu hình và cách tính tương đương.

## 2. Statement coverage khác line coverage

Line coverage (bao phủ dòng) đo những dòng mã được thực thi theo cách công cụ xác định. Statement coverage đo các câu lệnh. Hai chỉ số có thể gần nhau nhưng không đồng nhất.

Một dòng có thể chứa nhiều câu lệnh:

```javascript
fee = 0; audit("discount applied");
```

Nếu chỉ một phần của dòng được thực thi trong một ngôn ngữ hoặc cách instrument cụ thể, line coverage có thể không phản ánh chính xác từng câu lệnh. Ngược lại, một câu lệnh có thể trải qua nhiều dòng:

```javascript
const eligible =
  account.active &&
  order.total >= minimum;
```

Các công cụ có thể báo cáo theo dòng, câu lệnh, biểu thức hoặc nhánh. Cần đọc định nghĩa của công cụ và phiên bản đang dùng.

| Chỉ số | Đơn vị đo chính | Câu hỏi trả lời |
|---|---|---|
| Line coverage | Dòng mã được ghi nhận thực thi | Những dòng nào đã chạy? |
| Statement coverage | Câu lệnh thực thi | Những câu lệnh nào đã chạy? |
| Branch coverage | Nhánh/đích của quyết định | Mỗi hướng của điều kiện đã được đi qua chưa? |
| Condition coverage | Điều kiện Boolean thành phần | Mỗi điều kiện con đã từng đúng và sai chưa? |

Một báo cáo có line coverage 100% không nhất thiết có branch coverage 100%. Tương tự, statement coverage 100% không chứng minh mọi điều kiện hoặc mọi tổ hợp đầu vào đã được kiểm tra.

## 3. Ví dụ: 100% statement coverage nhưng thiếu một nhánh

Xét hàm tính phí giao hàng:

```javascript
function shippingFee(eligibleTotal) {
  let fee = 30000;

  if (eligibleTotal >= 500000) {
    fee = 0;
  }

  return fee;
}
```

Quy tắc nghiệp vụ là:

- Giá trị đủ điều kiện nhỏ hơn 500.000 đồng: phí 30.000 đồng.
- Giá trị đủ điều kiện từ 500.000 đồng trở lên: miễn phí giao hàng.

Giả sử bộ test chỉ gọi hàm với `eligibleTotal = 600000` và kiểm tra kết quả bằng 0:

```javascript
test("miễn phí khi đạt ngưỡng", () => {
  const actual = shippingFee(600000);
  expect(actual).toBe(0);
});
```

Trong lần chạy này:

- `let fee = 30000` đã chạy.
- Điều kiện `eligibleTotal >= 500000` đã được đánh giá.
- Câu lệnh `fee = 0` đã chạy.
- `return fee` đã chạy.

Mọi câu lệnh thực thi trong ví dụ đã được đi qua ít nhất một lần, nên statement coverage có thể đạt 100%. Nhưng điều kiện chỉ được kiểm tra theo hướng đúng. Hướng sai, tức đơn hàng dưới ngưỡng, chưa được chạy. Hành vi trả phí 30.000 đồng vẫn chưa được xác minh.

### 3.1. Bổ sung test để kiểm tra nhánh còn thiếu

```javascript
test("thu phí khi dưới ngưỡng", () => {
  const actual = shippingFee(499999);
  expect(actual).toBe(30000);
});

test("miễn phí tại đúng ngưỡng", () => {
  const actual = shippingFee(500000);
  expect(actual).toBe(0);
});

test("miễn phí trên ngưỡng", () => {
  const actual = shippingFee(500001);
  expect(actual).toBe(0);
});
```

Các test mới kiểm tra cả hai hướng của điều kiện và ba giá trị quan trọng quanh biên. Statement coverage có thể vẫn là 100%, nhưng branch coverage và độ bao phủ giá trị biên được cải thiện.

### 3.2. Điều gì được chứng minh?

Khi test `499999` chạy và assertion xác nhận phí 30.000 đồng, nhóm có bằng chứng cho trường hợp dưới ngưỡng. Khi test `500000` chạy và assertion xác nhận phí bằng 0, nhóm có bằng chứng rằng biên được bao gồm. Test `500001` xác minh phía trên ngưỡng.

Số câu lệnh được chạy không thay thế được các kết quả cụ thể này. Muốn kết luận hành vi đúng, cần có oracle và assertion phù hợp.

## 4. Thực thi câu lệnh không đồng nghĩa với xác minh hành vi

Coverage ghi nhận mã đã chạy; assertion xác minh điều gì đã xảy ra so với kết quả mong đợi. Một test có thể làm tăng coverage nhưng không kiểm tra kết quả.

Ví dụ:

```javascript
test("gọi chức năng tính phí", () => {
  shippingFee(600000);
});
```

Test này gọi hàm và có thể làm các câu lệnh được tính là đã bao phủ. Nhưng không có assertion nào kiểm tra phí thực tế. Nếu hàm trả `30000` thay vì `0`, test vẫn có thể xanh.

Một test có xác minh kết quả:

```javascript
test("đạt ngưỡng thì miễn phí", () => {
  expect(shippingFee(600000)).toBe(0);
});
```

Assertion nên kiểm tra đúng điều quan trọng theo yêu cầu. Không nên chỉ assertion rằng hàm không ném lỗi nếu hợp đồng còn quy định giá trị trả về, trạng thái hoặc tác động phụ.

### 4.1. Các loại điều cần assertion

- **Giá trị trả về:** phí, tổng tiền, mã trạng thái hoặc dữ liệu đầu ra.
- **Trạng thái:** đơn hàng, tài khoản, phiên hoặc đối tượng sau thao tác.
- **Tác động phụ:** bản ghi được tạo, sự kiện được phát, số dư được cập nhật.
- **Không xảy ra tác động:** không ghi nợ khi giao dịch bị từ chối; không lưu dữ liệu sai.
- **Tương tác với phụ thuộc:** dịch vụ ngoài được gọi đúng số lần, đúng tham số hoặc không được gọi khi đầu vào bị từ chối.
- **Thông tin lỗi:** mã lỗi và trường gây lỗi theo hợp đồng.

### 4.2. Assertion yếu và assertion có ý nghĩa

Giả sử chức năng rút tiền phải trừ đúng số tiền khi giao dịch thành công.

Assertion yếu:

```javascript
expect(response.status).toBe(200);
```

Assertion có ý nghĩa hơn:

```javascript
expect(response.status).toBe(200);
expect(response.body.transaction.status).toBe("COMPLETED");
expect(account.balance).toBe(previousBalance - requestedAmount);
expect(cashDispenser.dispensedAmount).toBe(requestedAmount);
```

Ví dụ này kiểm tra phản hồi, trạng thái giao dịch, số dư và số tiền xuất. Trong test thực tế, các giá trị mong đợi cần được tính từ dữ liệu đầu vào hoặc oracle độc lập, không lấy lại từ chính kết quả cần kiểm tra.

## 5. Branch coverage và condition coverage bổ sung điều gì?

Statement coverage có thể đạt 100% dù một quyết định chỉ đi theo một hướng. Branch coverage tập trung vào các nhánh hoặc đích của quyết định, chẳng hạn nhánh `if` đúng và sai.

### 5.1. Branch coverage

Với một điều kiện `if/else`, có hai nhánh:

```javascript
if (accountActive) {
  allowTransaction();
} else {
  rejectTransaction();
}
```

Nếu test chỉ dùng tài khoản đang hoạt động, nhánh `allowTransaction` chạy nhưng nhánh `rejectTransaction` chưa chạy. Branch coverage của quyết định này là 50% theo cách đếm hai nhánh.

Để đạt 100% branch coverage, cần ít nhất một test cho `accountActive=true` và một test cho `accountActive=false`, với điều kiện các nhánh đều khả thi và được công cụ đo nhận diện.

### 5.2. Condition coverage

Một quyết định có thể gồm nhiều điều kiện Boolean:

```javascript
if (isMember && eligibleTotal >= 500000) {
  applyDiscount();
}
```

Hai điều kiện thành phần là:

- `isMember`.
- `eligibleTotal >= 500000`.

Condition coverage kiểm tra mỗi điều kiện thành phần từng nhận giá trị đúng và sai. Một test cho thành viên với tổng đạt ngưỡng và một test cho người không phải thành viên có thể bao phủ một số giá trị, nhưng do short-circuit, điều kiện thứ hai có thể không được đánh giá khi điều kiện thứ nhất sai.

Vì vậy, cần chọn dữ liệu để từng điều kiện thực sự được đánh giá cả hai giá trị. Branch coverage và condition coverage đo những khía cạnh khác nhau; đạt một chỉ số không tự động chứng minh chỉ số còn lại đạt.

Ví dụ với biểu thức `A && B`, hai test sau có thể đi qua cả hai kết quả của quyết định:

| Test | A | B có được đánh giá? | Giá trị B nếu được đánh giá | Kết quả quyết định |
|---|---|---|---|---|
| BC-01 | Đúng | Có | Đúng | Đúng |
| BC-02 | Sai | Không, do short-circuit | Chưa có giá trị trong lần đánh giá này | Sai |

Hai test đã đi qua nhánh đúng và nhánh sai, nên có thể đạt 100% branch coverage cho quyết định này. Nhưng điều kiện B chỉ được đánh giá là đúng; chưa có bằng chứng B có thể sai. Muốn bao phủ cả hai giá trị của B, thêm một test `A=Đúng, B=Sai`. Đây là ví dụ vì sao branch coverage không tự động kéo theo condition coverage.

### 5.3. Bảng ví dụ điều kiện

| Test | isMember | eligibleTotal >= 500.000 | Kết quả |
|---|---|---|---|
| COV-01 | Đúng | Đúng | Áp dụng giảm giá |
| COV-02 | Đúng | Sai | Không áp dụng |
| COV-03 | Sai | Đúng | Không áp dụng |
| COV-04 | Sai | Sai | Không áp dụng |

Bốn tổ hợp trên thể hiện đầy đủ các kết hợp của hai điều kiện. Trong một số bài toán, có thể rút gọn theo mục tiêu coverage và tính chất đánh giá biểu thức; nhưng không nên bỏ qua tổ hợp cần thiết để chứng minh từng điều kiện có ảnh hưởng độc lập.

### 5.4. MC/DC trong hệ thống có yêu cầu bảo đảm cao

Modified Condition/Decision Coverage (MC/DC) là tiêu chí nghiêm ngặt hơn, thường gặp trong lĩnh vực an toàn và hệ thống có yêu cầu bảo đảm cao. Mỗi điều kiện thành phần phải được chứng minh có thể làm thay đổi kết quả quyết định một cách độc lập, trong khi các điều kiện khác được giữ phù hợp.

Ví dụ với `A AND B`, một tập test MC/DC tối thiểu có thể là:

| Test | A | B | Quyết định |
|---|---|---|---|
| MC-01 | Đúng | Đúng | Đúng |
| MC-02 | Sai | Đúng | Sai |
| MC-03 | Đúng | Sai | Sai |

MC-01 so với MC-02 cho thấy thay đổi A có thể làm thay đổi quyết định khi B giữ đúng. MC-01 so với MC-03 thể hiện tương tự với B. Tiêu chí và cách tính MC/DC có thể khác nhau theo tiêu chuẩn hoặc công cụ, nên phải áp dụng đúng hướng dẫn dự án.

## 6. Vì sao số dòng hoặc tỷ lệ coverage cao vẫn bỏ sót lỗi?

### 6.1. Một nhánh chưa chạy

Như ví dụ phí giao hàng, tất cả câu lệnh có thể chạy trong một đường đi dù một hướng của điều kiện chưa được kiểm tra. Lỗi nằm trong nhánh chưa chạy sẽ không được phát hiện.

### 6.2. Giá trị biên chưa được thử

Test có thể đi qua cùng một câu lệnh với dữ liệu thông thường mà không kiểm tra ranh giới. Ví dụ, chỉ thử 600.000 đồng không chứng minh điều kiện đúng tại 500.000 đồng hoặc sai ở 499.999 đồng.

### 6.3. Assertion không kiểm tra quy tắc quan trọng

Test có thể chạy toàn bộ mã nhưng chỉ kiểm tra status code. Lỗi tính tiền, sai quyền hoặc thay đổi dữ liệu vẫn có thể tồn tại.

### 6.4. Tổ hợp nhiều điều kiện chưa được kiểm tra

Một quyết định phụ thuộc vai trò, trạng thái tài khoản, MFA và loại tài nguyên có thể có nhiều tổ hợp. Test từng điều kiện riêng lẻ chưa chứng minh tương tác giữa chúng.

### 6.5. Lỗi ở trạng thái hoặc chuỗi sự kiện

Một thao tác có thể hoạt động ở trạng thái ban đầu nhưng sai sau reset, retry, hủy hoặc sự kiện đến muộn. Statement coverage không mô tả đầy đủ chuỗi chuyển trạng thái đã được kiểm tra.

### 6.6. Test không kiểm tra tác động phụ

API có thể trả lỗi đúng nhưng vẫn ghi dữ liệu, trừ tiền hoặc phát sự kiện. Nếu assertion chỉ kiểm tra phản hồi, tác động phụ sai có thể bị bỏ sót.

### 6.7. Mã chạy nhưng không có oracle đáng tin cậy

Một test có thể so sánh actual với expected được tính bằng chính logic triển khai. Nếu cả hai cùng sai, test vẫn đạt. Coverage không đánh giá tính độc lập hoặc độ tin cậy của oracle.

### 6.8. Các yếu tố ngoài mã chưa được kiểm tra

Môi trường, quyền, cấu hình, dữ liệu, đồng thời, hiệu năng và tích hợp có thể ảnh hưởng hành vi. Coverage mã nguồn không chứng minh các điều kiện đó đã được kiểm tra.

## 7. Dùng báo cáo coverage để tìm test còn thiếu

Báo cáo coverage hữu ích nhất khi được xem như bản đồ chỉ ra mã chưa chạy và các vùng cần điều tra. Không nên chỉ xem phần trăm tổng.

### 7.1. Xem phạm vi và cấu hình đo

Trước khi đọc con số, xác định:

- Những module và file nào được tính.
- Mã sinh tự động, mã thư viện hoặc test helper có được bao gồm không.
- Công cụ đang báo line, statement, branch hay condition coverage.
- Báo cáo được tạo từ unit test, integration test hay toàn bộ pipeline.
- Các test nào thực sự được chạy và có test nào bị skip hoặc blocked không.

Nếu phạm vi thay đổi giữa các lần chạy, phần trăm có thể tăng hoặc giảm mà không phản ánh chất lượng test thay đổi tương ứng.

### 7.2. Đi từ vùng chưa bao phủ đến yêu cầu

Với mỗi câu lệnh hoặc nhánh chưa được thực thi:

1. Xác định chức năng và quy tắc nghiệp vụ mà đoạn mã phục vụ.
2. Kiểm tra đường đi có thể xảy ra trong sản phẩm hay là mã không còn dùng.
3. Tìm điều kiện hoặc trạng thái cần thiết để đi tới đoạn mã.
4. Thiết kế test với dữ liệu và tiền điều kiện rõ ràng.
5. Xác định expected result độc lập và assertion tương ứng.
6. Chạy lại test và xem cả coverage lẫn kết quả xác minh.
7. Nếu đoạn mã không thể tới được, điều tra dead code, cấu hình hoặc thiết kế thay vì tạo test giả.

### 7.3. Không tạo test chỉ để tô xanh mã

Một test gọi hàm với bất kỳ đầu vào nào chỉ để chạy thêm câu lệnh có thể làm tăng coverage nhưng không tạo bằng chứng về hành vi. Test cần có mục tiêu gắn với yêu cầu, đầu vào có ý nghĩa và assertion đủ mạnh.

Nếu một nhánh không thể xảy ra theo thiết kế, cần ghi rõ lý do và xử lý theo quy trình dự án. Không nên xóa điều kiện hoặc đánh dấu loại trừ chỉ để tăng tỷ lệ.

## 8. Ví dụ: coverage và chất lượng test cho chức năng rút tiền

Giả sử hệ thống chỉ cho phép rút tiền khi tất cả điều kiện sau đúng:

- Thẻ hợp lệ.
- PIN đúng.
- Tài khoản đang hoạt động.
- Số tiền dương và đúng mệnh giá.
- Số dư đủ.
- Hạn mức ngày còn đủ.
- ATM có đủ tiền mặt.

Một test thành công có thể chạy qua các câu lệnh kiểm tra và phần ghi nợ/xuất tiền. Nhưng nó chưa chứng minh các nhánh từ chối hoạt động đúng.

### 8.1. Bộ test có mục tiêu

| ID | Điều kiện được thay đổi | Kết quả mong đợi | Assertion quan trọng |
|---|---|---|---|
| ATM-01 | Tất cả điều kiện đúng | Giao dịch thành công | Số dư giảm đúng; tiền xuất đúng; giao dịch được ghi nhận một lần |
| ATM-02 | Thẻ không hợp lệ | Từ chối | Không ghi nợ; không xuất tiền |
| ATM-03 | PIN sai | Từ chối theo chính sách PIN | Không ghi nợ; số lần nhập sai được cập nhật đúng nếu có |
| ATM-04 | Tài khoản bị khóa | Từ chối | Không xuất tiền; trạng thái tài khoản không bị thay đổi ngoài quy tắc |
| ATM-05 | Số tiền bằng 0 hoặc sai mệnh giá | Từ chối | Không tạo giao dịch thành công |
| ATM-06 | Số dư thiếu một đơn vị | Từ chối vì không đủ số dư | Số dư giữ nguyên |
| ATM-07 | Hạn mức còn lại nhỏ hơn số tiền yêu cầu | Từ chối | Không ghi nợ; hạn mức không bị trừ sai |
| ATM-08 | ATM thiếu tiền mặt | Từ chối hoặc xử lý theo hợp đồng | Tài khoản không bị ghi nợ nếu tiền chưa được xuất |

### 8.2. Coverage và assertion cùng trả lời hai câu hỏi

- Coverage: các câu lệnh và nhánh nào đã được thực thi?
- Assertion: hành vi, trạng thái và tác động nào đã được xác minh?

Một bộ test tốt cần cả hai. Coverage giúp tìm vùng chưa chạy; assertion giúp chứng minh kết quả tại vùng đã chạy.

## 9. Coverage không phải là mục tiêu chất lượng duy nhất

Tỷ lệ coverage có thể là một chỉ báo hữu ích, nhưng một con số tổng hợp không thể đại diện cho toàn bộ chất lượng kiểm thử.

| Chỉ số/bằng chứng | Cho biết điều gì | Không chứng minh điều gì |
|---|---|---|
| Statement coverage | Câu lệnh nào đã chạy | Kết quả đúng hoặc mọi nhánh đã chạy |
| Branch coverage | Các nhánh quyết định đã được đi qua | Mọi tổ hợp điều kiện hoặc giá trị biên đã được thử |
| Condition coverage | Điều kiện Boolean thành phần đã nhận cả hai giá trị | Mọi tương tác phức tạp đều đúng |
| Assertion và oracle | Kết quả quan sát được so với kỳ vọng | Mọi hành vi chưa chạy đều đúng |
| Requirement traceability | Yêu cầu có test/bằng chứng liên quan | Test được thiết kế tốt hoặc đủ sâu |
| Mutation testing | Một số lỗi giả định có bị test phát hiện không | Tất cả lỗi thực tế đều được phát hiện |

### 9.1. Tỷ lệ cao không đồng nghĩa ít lỗi

Một dự án có statement coverage 95% vẫn có thể có lỗi nghiêm trọng trong 5% chưa chạy, hoặc trong 95% đã chạy nhưng không có assertion phù hợp. Ngược lại, một module nhỏ có coverage thấp vì một đoạn mã hiếm khi dùng có thể không mang rủi ro cao như một nhánh thanh toán chưa được kiểm tra.

Hãy đánh giá tỷ lệ cùng với mức quan trọng của đoạn mã, chất lượng oracle, độ sâu assertion, các nhánh chưa bao phủ và lịch sử lỗi.

### 9.2. Cẩn trọng với ngưỡng coverage

Ngưỡng như 80% hoặc 90% có thể giúp nhóm phát hiện xu hướng giảm coverage, nhưng không nên là tiêu chí duy nhất để chấp nhận phát hành. Nếu chỉ thưởng theo phần trăm, nhóm có thể thêm test ít assertion, loại trừ mã khó test hoặc viết test không có giá trị nghiệp vụ.

Nếu dự án đặt ngưỡng, cần ghi rõ phạm vi, loại coverage, cách xử lý mã không thể tới và các nhánh rủi ro cao bắt buộc phải được kiểm tra. Mọi ngoại lệ nên có lý do và người phê duyệt.

## 10. Quy trình cải thiện bộ test dựa trên coverage

Một quy trình thực tế có thể gồm:

1. **Chạy bộ test hiện tại:** tạo báo cáo với phạm vi và cấu hình đã biết.
2. **Đọc vùng chưa bao phủ:** xem file, câu lệnh, nhánh và điều kiện chưa được thực thi.
3. **Liên kết với hành vi:** xác định quy tắc, trạng thái hoặc lỗi mà đoạn mã đại diện.
4. **Đánh giá rủi ro:** ưu tiên thanh toán, quyền, dữ liệu, bảo mật, trạng thái và các nhánh có hậu quả cao.
5. **Chọn kỹ thuật:** dùng giá trị biên, phân lớp tương đương, bảng quyết định, chuyển trạng thái hoặc ma trận tham số.
6. **Viết expected result và assertion:** kiểm tra đầu ra, trạng thái và tác động phụ.
7. **Chạy lại và xem xét:** xác minh test đạt, coverage thay đổi đúng và không tạo test trùng lặp vô ích.
8. **Ghi nhận khoảng trống còn lại:** mô tả lý do, rủi ro và kế hoạch xử lý.

Coverage nên được xem xét trong review test và theo dõi theo thời gian. Một lần tăng coverage không có nghĩa chất lượng đã tăng nếu test không kiểm tra thêm hành vi.

## 11. Những nhầm lẫn thường gặp

**“100% statement coverage nghĩa là 100% hành vi đã được kiểm tra.”** Không đúng. Câu lệnh có thể chạy mà nhánh khác chưa chạy hoặc kết quả không được assertion.

**“Số dòng màu xanh chính là statement coverage.”** Không nhất thiết. Line coverage và statement coverage có đơn vị đo khác nhau; cần xem loại chỉ số trong báo cáo.

**“Chỉ cần gọi hàm là test đủ.”** Việc gọi hàm có thể làm tăng coverage, nhưng nếu không kiểm tra kết quả thì lỗi vẫn có thể lọt.

**“Branch coverage 100% nghĩa là mọi tổ hợp điều kiện đã được kiểm tra.”** Branch coverage kiểm tra hướng của quyết định, không nhất thiết bao phủ mọi tổ hợp của các điều kiện con.

**“Coverage thấp luôn có nghĩa test kém.”** Cần xem phần chưa bao phủ là gì, có thể tới được không và rủi ro ra sao. Tỷ lệ không thay thế đánh giá kỹ thuật.

**“Có thể loại trừ mã khó test để đạt ngưỡng.”** Loại trừ chỉ nên dựa trên lý do hợp lệ, được ghi nhận và phê duyệt; không dùng để che khoảng trống.

**“Test đạt thì expected result chắc chắn đúng.”** Oracle có thể sai hoặc phụ thuộc cùng logic triển khai. Cần kiểm tra nguồn kỳ vọng và tính độc lập của nó.

## 12. Checklist đánh giá statement coverage

Khi đọc báo cáo hoặc review bộ test, hãy kiểm tra:

- Báo cáo đang đo line, statement, branch hay condition coverage?
- Phạm vi và mẫu số có nhất quán giữa các lần chạy không?
- Các câu lệnh chưa chạy thuộc hành vi hoặc rủi ro nào?
- Có điều kiện nào mới chỉ được kiểm tra một hướng không?
- Test có assertion cho kết quả và trạng thái quan trọng không?
- Các giá trị biên và lớp dữ liệu có được kiểm tra không?
- Các tổ hợp điều kiện và chuỗi trạng thái quan trọng có được kiểm tra không?
- Các nhánh từ chối có xác minh không phát sinh tác động phụ không?
- Oracle có nguồn đáng tin cậy và độc lập phù hợp không?
- Các đoạn mã được loại trừ khỏi báo cáo có lý do rõ ràng không?
- Test có thể lặp lại và kết quả có thể truy vết tới yêu cầu không?
- Khoảng trống còn lại có được ghi nhận theo rủi ro không?

## 13. Tự kiểm tra kiến thức

1. Statement coverage đo điều gì? Nó không chứng minh điều gì?
2. Vì sao hàm `shippingFee` có thể đạt 100% statement coverage khi chỉ test giá trị trên ngưỡng?
3. Một test gọi hàm nhưng không có assertion có thể làm tăng coverage không? Vì sao điều đó chưa đủ?
4. Branch coverage khác condition coverage như thế nào?
5. Nếu test có HTTP 200 nhưng số dư tài khoản không đổi sau giao dịch thành công, cần bổ sung assertion nào?
6. Vì sao không nên thêm test chỉ để tăng phần trăm coverage?

**Gợi ý trả lời:**

1. Nó đo tỷ lệ câu lệnh thực thi đã chạy ít nhất một lần; không chứng minh kết quả đúng, mọi nhánh đã chạy hoặc mọi hành vi đã được xác minh.
2. Câu lệnh gán phí ban đầu, điều kiện, câu lệnh miễn phí và return đều được chạy trên đường đi đó; nhánh điều kiện sai vẫn chưa được thử.
3. Có. Coverage đo việc thực thi, không yêu cầu test phải có assertion. Cần assertion để so sánh actual với expected và phát hiện kết quả sai.
4. Branch coverage kiểm tra các hướng của quyết định; condition coverage kiểm tra từng điều kiện Boolean thành phần đã nhận cả đúng và sai.
5. Kiểm tra trạng thái giao dịch, số dư giảm đúng số tiền, và tác động xuất tiền hoặc ghi nhận giao dịch đúng theo hợp đồng.
6. Vì test có thể chạy mã nhưng không xác minh hành vi. Mục tiêu là bằng chứng kiểm thử có ý nghĩa, không phải con số độc lập với chất lượng.

## 14. Ghi nhớ về bao phủ câu lệnh

- Statement coverage đo câu lệnh thực thi đã chạy, không đo trực tiếp tính đúng đắn của hành vi.
- Line coverage và statement coverage không đồng nhất; luôn xác định loại chỉ số của báo cáo.
- 100% statement coverage vẫn có thể bỏ sót một hướng của điều kiện, giá trị biên hoặc tổ hợp quan trọng.
- Thực thi mã không thay thế assertion, expected result và oracle đáng tin cậy.
- Branch và condition coverage bổ sung góc nhìn về quyết định và điều kiện Boolean.
- Dùng báo cáo để tìm khoảng trống rồi thiết kế test dựa trên yêu cầu, rủi ro và hành vi quan sát được.
- Không tối ưu phần trăm bằng test yếu hoặc loại trừ mã không có căn cứ.
