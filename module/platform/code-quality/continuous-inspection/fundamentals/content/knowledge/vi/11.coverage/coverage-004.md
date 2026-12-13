# Một dòng đã chạy không có nghĩa mọi nhánh đã được kiểm tra

Coverage (độ bao phủ kiểm thử) cho biết phần nào của mã nguồn đã được thực thi trong một lần chạy test. Đây là bằng chứng hữu ích để tìm vùng mã chưa được kiểm tra, nhưng không thể tự chứng minh rằng logic đã được xác minh đầy đủ.

Một dòng lệnh có thể được thực thi trong khi một nhánh điều kiện khác vẫn chưa từng chạy. Ngay cả khi cả hai kết quả của một câu lệnh `if` đều đã xuất hiện, các điều kiện con bên trong biểu thức ghép vẫn có thể chưa được kiểm tra độc lập. Vì vậy, cần phân biệt **line coverage**, **branch coverage** và **condition coverage**, rồi đọc chúng cùng assertion và các trường hợp kiểm thử.

## 1. Coverage đo việc thực thi, không đo trực tiếp chất lượng kiểm thử

Công cụ coverage ghi nhận những phần mã được thực thi khi bộ kiểm thử chạy. Báo cáo thường thể hiện tỷ lệ dòng, câu lệnh, nhánh hoặc điều kiện đã được thực thi so với tổng số phần tử mà công cụ xem là có thể đo.

Ví dụ, báo cáo cho biết một hàm đạt 90% line coverage. Điều đó có nghĩa khoảng 90% số dòng thực thi được công cụ đưa vào phép đo đã được chạy. Nó không tự cho biết:

- Các nhánh đúng và sai của điều kiện đã được chạy hay chưa.
- Các điều kiện con trong biểu thức logic đã nhận đủ giá trị true và false hay chưa.
- Test có assertion xác minh kết quả mong đợi hay chỉ gọi hàm.
- Dữ liệu đầu vào có đại diện cho trường hợp biên và tình huống lỗi hay không.
- Các yêu cầu nghiệp vụ quan trọng đã được kiểm thử đầy đủ hay chưa.

Coverage trả lời câu hỏi **“Mã nào đã chạy?”**. Test assertion trả lời câu hỏi **“Kết quả có đúng như mong đợi không?”**. Hai loại bằng chứng bổ sung cho nhau.

## 2. Line coverage — Độ bao phủ dòng lệnh

Line coverage đo tỷ lệ các dòng mã có thể thực thi đã được chạy ít nhất một lần trong quá trình test.

Công thức khái quát:

`Line coverage = Số dòng thực thi đã chạy / Tổng số dòng thực thi được đo × 100%`

Ví dụ, nếu công cụ xác định có 100 dòng thực thi và test đã chạy qua 85 dòng, line coverage là 85%.

### Line coverage cho biết điều gì?

- Chỉ ra những dòng chưa được thực thi.
- Giúp tìm hàm hoặc module gần như chưa có test.
- Hỗ trợ theo dõi xu hướng khi nhóm bổ sung test cho mã mới.
- Giúp xác định khu vực cần xem xét thêm trong code review.

### Line coverage không cho biết điều gì?

Một dòng chứa điều kiện có thể được chạy chỉ với một giá trị đầu vào. Khi đó, dòng được đánh dấu đã thực thi dù một nhánh vẫn chưa được đi qua.

Ví dụ:

```java
if (isMember && cartTotal >= 500_000) {
    applyDiscount();
}
```

Nếu test chỉ dùng `isMember = true` và `cartTotal = 600_000`, dòng `if` được thực thi và điều kiện đúng. Nhưng nhánh điều kiện sai chưa được chạy. Line coverage có thể đánh dấu dòng này là covered dù hành vi từ chối giảm giá chưa được kiểm tra.

Một số công cụ đo coverage theo câu lệnh thay vì dòng. Nếu một dòng chứa nhiều câu lệnh, công cụ có thể ghi nhận mức thực thi chi tiết hơn. Cách đánh dấu chính xác phụ thuộc ngôn ngữ, compiler, runtime và công cụ.

## 3. Branch coverage — Độ bao phủ nhánh

Branch coverage đo tỷ lệ các kết quả có thể có của điểm rẽ nhánh đã được thực thi. Với câu lệnh điều kiện, công cụ thường theo dõi nhánh đúng và nhánh sai. Với cấu trúc như `switch`, từng nhánh hoặc case có thể được tính theo quy tắc của công cụ.

Công thức khái quát:

`Branch coverage = Số nhánh đã chạy / Tổng số nhánh được đo × 100%`

Ví dụ:

```java
if (account.isActive()) {
    allowAccess();
} else {
    denyAccess();
}
```

Để đạt branch coverage cho quyết định này, test cần đi qua cả hai kết quả:

- Tài khoản đang hoạt động: chạy nhánh `allowAccess()`.
- Tài khoản không hoạt động: chạy nhánh `denyAccess()`.

Nếu chỉ kiểm thử tài khoản đang hoạt động, dòng điều kiện đã được chạy nhưng nhánh từ chối vẫn chưa được kiểm tra.

Branch coverage giúp phát hiện các nhánh chưa có test, đặc biệt là nhánh xử lý lỗi, nhánh từ chối, nhánh fallback và các trường hợp điều kiện không thỏa mãn.

Tuy nhiên, branch coverage cũng có giới hạn: đạt 100% branch coverage không đồng nghĩa mọi điều kiện con đã được kiểm tra độc lập hoặc mọi tổ hợp đầu vào đã được thử.

## 4. Condition coverage — Độ bao phủ điều kiện

Một quyết định có thể chứa nhiều điều kiện Boolean. Condition coverage đo xem từng điều kiện con đã nhận cả hai giá trị true và false hay chưa.

Xét biểu thức:

`isMember && cartTotal >= 500_000`

Có hai điều kiện con:

- Điều kiện A: `isMember`.
- Điều kiện B: `cartTotal >= 500_000`.

Condition coverage yêu cầu từng điều kiện con được đánh giá với cả true và false trong bộ test. Đây là yêu cầu chi tiết hơn việc chỉ nhìn kết quả cuối cùng của biểu thức.

Ví dụ, một bộ test có thể gồm:

| Test | isMember | cartTotal | A | B | Kết quả biểu thức |
|---|---|---:|---|---|---|
| T1 | true | 600.000 | true | true | true |
| T2 | false | 600.000 | false | Không được đánh giá do short-circuit | false |
| T3 | true | 300.000 | true | false | false |

Trong ngôn ngữ có toán tử `&&` theo cơ chế short-circuit, khi A là false thì B có thể không được đánh giá. Bộ test cần có trường hợp A true và B false như T3 để kiểm tra điều kiện B theo cả hai hướng.

Bảng cho thấy kết quả của biểu thức có thể là false vì nhiều nguyên nhân khác nhau. Nếu chỉ kiểm tra một trường hợp false, nhóm có thể chưa biết điều kiện nào đã làm quyết định chuyển sang false.

## 5. Vì sao branch coverage và condition coverage khác nhau?

Branch coverage tập trung vào kết quả của quyết định; condition coverage tập trung vào giá trị của từng điều kiện con. Hai metric liên quan nhưng không tương đương.

Với biểu thức:

`A && B`

Giả sử có hai test:

| Test | A | B | Kết quả quyết định |
|---|---|---|---|
| T1 | true | true | true |
| T2 | false | true | false |

Hai kết quả true và false của quyết định đã xuất hiện, vì vậy branch coverage của quyết định có thể đạt 100%. Tuy nhiên, trong T2, do short-circuit, B không được đánh giá. B chưa từng nhận giá trị false trong lần chạy này, nên condition coverage chưa đạt đầy đủ.

Để kiểm tra điều kiện B độc lập, cần thêm test với A true và B false:

| Test | A | B | Kết quả quyết định |
|---|---|---|---|
| T1 | true | true | true |
| T2 | false | true | false |
| T3 | true | false | false |

T3 cho thấy khi A giữ nguyên true, thay đổi B từ true sang false làm kết quả quyết định thay đổi. Bộ test vì vậy cung cấp thêm bằng chứng về ảnh hưởng riêng của B.

Điều cần nhớ:

- Branch coverage kiểm tra các kết quả rẽ nhánh.
- Condition coverage kiểm tra giá trị true/false của từng điều kiện con.
- Đạt branch coverage không tự động chứng minh đạt condition coverage.
- Đạt condition coverage cũng không bảo đảm đã kiểm tra mọi tổ hợp điều kiện hoặc mọi đường đi trong chương trình.

## 6. Decision coverage và Modified Condition/Decision Coverage (MC/DC)

Một số tiêu chuẩn và công cụ dùng các khái niệm chi tiết hơn:

### Decision coverage

Decision coverage đo việc mỗi quyết định Boolean có tạo ra cả kết quả true và false hay chưa. Với nhiều cấu trúc điều kiện, cách đo này gần với branch coverage, nhưng thuật ngữ và phạm vi có thể khác theo công cụ.

### Modified Condition/Decision Coverage (MC/DC)

MC/DC yêu cầu chứng minh mỗi điều kiện con có thể tác động độc lập tới kết quả của quyết định. Để làm điều đó, bộ test cần có cặp trường hợp trong đó:

- Giá trị của một điều kiện con thay đổi.
- Các điều kiện con còn lại được giữ phù hợp theo quy tắc MC/DC.
- Kết quả của quyết định thay đổi.

MC/DC thường được quan tâm trong phần mềm có yêu cầu an toàn nghiêm ngặt, nơi cần bằng chứng chi tiết hơn về logic điều kiện. Cách áp dụng có các biến thể, đặc biệt với biểu thức short-circuit; nhóm phải tuân theo tiêu chuẩn và công cụ đang sử dụng.

### Path coverage

Path coverage xem xét các đường đi thực thi khác nhau qua một hàm hoặc chương trình. Số đường đi có thể tăng rất nhanh khi có nhiều điều kiện và vòng lặp. Với vòng lặp không giới hạn số lần lặp, số đường đi có thể không hữu hạn.

Vì vậy, 100% path coverage thường không thực tế với nhiều hệ thống. Nhóm cần chọn mức kiểm thử theo rủi ro và tập trung vào các đường đi nghiệp vụ quan trọng, trường hợp biên và luồng lỗi.

## 7. Ví dụ đầy đủ: kiểm tra điều kiện áp dụng giảm giá

Giả sử nghiệp vụ cho phép giảm giá khi khách hàng là thành viên và tổng giá trị giỏ hàng đạt ngưỡng tối thiểu.

```java
public boolean isEligible(boolean isMember, int cartTotal) {
    if (isMember && cartTotal >= 500_000) {
        return true;
    }
    return false;
}
```

### Bộ test chỉ kiểm tra trường hợp thành công

```java
@Test
void eligibleMemberWithEnoughTotal() {
    assertTrue(service.isEligible(true, 600_000));
}
```

Test này chứng minh một trường hợp đủ điều kiện được chấp nhận. Nó chạy qua dòng điều kiện và nhánh true. Nhưng chưa kiểm tra:

- Khách hàng không phải thành viên.
- Thành viên có tổng giỏ hàng dưới ngưỡng.
- Tổng giỏ hàng đúng bằng ngưỡng.
- Tổng giỏ hàng bằng 0 hoặc giá trị âm nếu API có thể nhận các giá trị đó.

Một dòng đã chạy trong test này không có nghĩa mọi nhánh hoặc điều kiện con đã được kiểm tra.

### Bộ test bao phủ các trường hợp chính

```java
@Test
void eligibleMemberWithEnoughTotal() {
    assertTrue(service.isEligible(true, 600_000));
}

@Test
void rejectsNonMember() {
    assertFalse(service.isEligible(false, 600_000));
}

@Test
void rejectsMemberBelowMinimum() {
    assertFalse(service.isEligible(true, 300_000));
}

@Test
void acceptsMemberAtMinimumBoundary() {
    assertTrue(service.isEligible(true, 500_000));
}
```

Bộ test này kiểm tra cả hai kết quả của quyết định, cả hai giá trị của từng điều kiện con và trường hợp đúng tại ranh giới 500.000. Các assertion xác minh kết quả nghiệp vụ thay vì chỉ gọi hàm để tăng coverage.

### Điều gì vẫn cần review?

Dù bộ test bao phủ các điều kiện trên, nhóm vẫn cần xem xét:

- Có cần từ chối tổng giỏ hàng âm hay không?
- Giá trị tiền có dùng kiểu dữ liệu phù hợp và tránh sai số không?
- Ngưỡng giảm giá có thay đổi theo loại thành viên hoặc loại sản phẩm không?
- Hàm có được gọi với dữ liệu đã được xác thực hay không?
- Có yêu cầu ghi nhận lý do đủ hoặc không đủ điều kiện không?

Coverage giúp nhận diện phạm vi đã chạy; hiểu nghiệp vụ và review giúp xác định liệu các tình huống quan trọng đã được kiểm tra hay chưa.

## 8. Assertion quan trọng như thế nào?

Một test có thể chạy qua nhiều dòng mã mà không xác minh bất kỳ kết quả nào.

Ví dụ:

```java
@Test
void invokesEligibilityCheck() {
    service.isEligible(true, 600_000);
}
```

Test này có thể làm tăng coverage, nhưng không kiểm tra kết quả có đúng hay không. Nếu hàm luôn trả về false, test vẫn có thể pass vì không có assertion.

Một test có giá trị nên kiểm tra kết quả mong đợi:

```java
@Test
void eligibleMemberReceivesDiscount() {
    assertTrue(service.isEligible(true, 600_000));
}
```

Tùy loại test, assertion có thể kiểm tra:

- Giá trị trả về.
- Trạng thái đối tượng sau thao tác.
- Exception được ném ra trong trường hợp không hợp lệ.
- Tương tác với dependency hoặc event được phát.
- Dữ liệu được lưu hoặc cập nhật đúng.
- Kết quả API và mã trạng thái phù hợp.

Không nên chỉ đếm số assertion. Một assertion có thể xác minh nhiều thuộc tính quan trọng, trong khi nhiều assertion lặp lại vẫn có thể không kiểm tra đúng hành vi nghiệp vụ.

## 9. Các loại coverage thường gặp

| Metric | Đo lường | Câu hỏi hữu ích |
|---|---|---|
| Line coverage | Dòng mã thực thi đã chạy | Có dòng thực thi nào chưa được test đi qua? |
| Statement coverage | Câu lệnh thực thi đã chạy | Có câu lệnh nào chưa được thực thi? |
| Branch coverage | Kết quả nhánh đã chạy | Các nhánh đúng/sai hoặc case đã được đi qua chưa? |
| Condition coverage | Giá trị của từng điều kiện con | Mỗi điều kiện Boolean đã được thử với true và false chưa? |
| Decision coverage | Kết quả của mỗi quyết định | Mỗi quyết định đã tạo ra true và false chưa? |
| MC/DC | Ảnh hưởng độc lập của từng điều kiện tới quyết định | Có bằng chứng từng điều kiện con làm thay đổi kết quả không? |
| Path coverage | Đường đi thực thi | Các đường đi quan trọng đã được kiểm tra chưa? |
| Function/method coverage | Hàm hoặc phương thức được gọi | Có hàm nào chưa được thực thi trong test? |

Không phải mọi công cụ đều hỗ trợ tất cả các metric. Tên gọi, mẫu số và cách xử lý mã không thể thực thi có thể khác nhau. Khi so sánh số liệu, cần xác nhận cùng loại coverage và cùng cấu hình.

## 10. Đọc báo cáo coverage đúng cách

Khi đọc báo cáo, hãy đi từ tổng quan tới phần mã cụ thể:

1. **Xác nhận đúng commit:** Báo cáo phải được tạo từ cùng commit đang review.
2. **Kiểm tra metric:** Xác định báo cáo đang hiển thị line, statement, branch hay condition coverage.
3. **Xem phạm vi:** Báo cáo áp dụng cho mã mới, toàn dự án hay một module?
4. **Tìm phần chưa được bao phủ:** Xem file, hàm, dòng và nhánh nào chưa chạy.
5. **Đối chiếu test:** Tìm test tương ứng và đọc assertion, dữ liệu đầu vào.
6. **Đánh giá rủi ro:** Ưu tiên nhánh xử lý thanh toán, quyền truy cập, dữ liệu nhạy cảm, lỗi và trường hợp biên.
7. **Chạy lại sau sửa:** Xác nhận báo cáo mới phản ánh đúng commit mới và test đã đạt.

Ví dụ bảng báo cáo minh họa:

| Thành phần | Line coverage | Branch coverage | Nhận xét |
|---|---:|---:|---|
| PricingService | 96% | 72% | Dòng đã chạy nhiều nhưng còn nhánh cần kiểm tra |
| AccessPolicy | 88% | 100% | Các nhánh đo được đã chạy; cần review điều kiện con và assertion |
| LegacyFormatter | 61% | 45% | Có vùng mã chưa được thực thi; cần đánh giá mức độ quan trọng |

Các con số trên chỉ minh họa cách đọc báo cáo. Không thể kết luận module tốt hay kém chỉ từ tỷ lệ; cần xem độ quan trọng của phần mã chưa được kiểm tra và chất lượng của test.

## 11. Dùng coverage trong Continuous Inspection và Quality Gate

Trong quy trình Continuous Inspection, coverage thường được thu thập từ test runner rồi nhập vào công cụ phân tích. Quality Gate có thể dùng coverage làm một điều kiện trên mã mới.

Ví dụ, nhóm đặt mục tiêu coverage mã mới ít nhất 80%. Điều kiện thất bại có thể được diễn đạt là coverage của mã mới nhỏ hơn 80%. Cần xác định rõ:

- Coverage đang dùng là line, branch hay metric khác.
- Phạm vi là mã mới của pull request, kỳ mã mới của nhánh hay toàn bộ mã.
- Báo cáo được tạo từ đúng commit và đúng test suite.
- File sinh tự động hoặc mã không thuộc phạm vi có được loại trừ hay không.
- Cách xử lý khi báo cáo coverage thiếu hoặc phân tích chưa hoàn tất.

Một gate dựa trên line coverage có thể là bước kiểm soát hữu ích, nhưng nếu dự án có nhiều logic điều kiện quan trọng, nhóm nên theo dõi thêm branch hoặc condition coverage ở các module phù hợp.

### Không chạy theo một ngưỡng duy nhất

Coverage 80% không phải chuẩn phổ quát. Nhóm nên chọn ngưỡng theo rủi ro, đặc điểm ứng dụng, hiện trạng và năng lực kiểm thử. Đối với mã xử lý quyền truy cập hoặc tính toán tài chính, cần kiểm tra kỹ các nhánh và trường hợp biên, ngay cả khi line coverage đã cao.

Với hệ thống cũ, có thể áp dụng gate cho mã mới trước, theo dõi coverage toàn dự án để lập kế hoạch cải thiện dần. Phạm vi và baseline phải nhất quán để tránh đánh giá sai.

## 12. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| Line coverage 100% nghĩa là mọi logic đã được kiểm tra | Điều kiện con, tổ hợp đầu vào và đường đi vẫn có thể chưa được kiểm tra |
| Branch coverage 100% nghĩa là condition coverage 100% | Các điều kiện con trong biểu thức ghép có thể chưa được thử độc lập |
| Coverage cao chứng minh không có bug | Coverage chỉ cho biết phần mã được thực thi, không chứng minh mọi kết quả đúng |
| Test pass nghĩa là test có assertion tốt | Test có thể pass dù không kiểm tra kết quả quan trọng |
| Cần đạt 100% coverage cho mọi dự án | Ngưỡng phải dựa trên rủi ro và chi phí; 100% không bảo đảm không còn lỗi |
| Chỉ cần thêm test cho dòng màu đỏ | Cần ưu tiên logic nghiệp vụ, nhánh lỗi, dữ liệu biên và các quyết định có rủi ro |
| Tăng coverage luôn làm chất lượng tốt hơn | Test hình thức có thể tăng số liệu mà không tăng khả năng phát hiện lỗi |

## 13. Cách cải thiện coverage có ý nghĩa

Khi thấy coverage thấp hoặc thiếu nhánh, nhóm có thể thực hiện theo trình tự:

1. Xác định module và luồng nghiệp vụ có rủi ro cao.
2. Tìm các dòng, nhánh và điều kiện chưa được thực thi.
3. Đọc logic để xác định đầu vào hoặc trạng thái có thể kích hoạt nhánh.
4. Viết test cho hành vi mong đợi, gồm trường hợp thành công, thất bại và biên.
5. Thêm assertion có ý nghĩa để kiểm tra kết quả.
6. Chạy test và xem lại báo cáo coverage.
7. Review test để bảo đảm test độc lập, ổn định và dễ hiểu.
8. Theo dõi xu hướng coverage của mã mới và các nhánh quan trọng.

Nếu một nhánh không thể xảy ra theo thiết kế, hãy xác minh bằng hợp đồng dữ liệu hoặc invariant rõ ràng. Việc loại trừ mã khỏi phép đo cần có lý do và phạm vi cụ thể; không nên xóa hoặc bỏ qua test chỉ để làm tỷ lệ tăng.

Mutation testing có thể bổ sung bằng chứng: công cụ cố ý thay đổi nhỏ trong mã và kiểm tra xem test có phát hiện thay đổi đó hay không. Nếu mutation vẫn sống sót, test có thể chưa kiểm tra hành vi bị thay đổi. Mutation testing tốn tài nguyên và không thay thế review, nhưng hữu ích ở những phần logic quan trọng.

## 14. Checklist review coverage

- [ ] Đã xác định đúng loại coverage đang xem.
- [ ] Báo cáo gắn với đúng commit và lần chạy test.
- [ ] Phạm vi đo là mã mới, toàn dự án hay module đã được làm rõ.
- [ ] Không đồng nhất line coverage với branch hoặc condition coverage.
- [ ] Các nhánh đúng/sai quan trọng đã có test tương ứng.
- [ ] Các điều kiện con trong biểu thức ghép đã được kiểm tra khi cần.
- [ ] Test có assertion xác minh hành vi mong đợi.
- [ ] Có test cho trường hợp biên, dữ liệu không hợp lệ và luồng lỗi.
- [ ] Các ngoại lệ hoặc file bị loại khỏi coverage có lý do.
- [ ] Quality Gate dùng đúng metric, ngưỡng và phạm vi.
- [ ] Sau khi bổ sung test, pipeline chạy lại và báo cáo được cập nhật.

## Kết luận

Một dòng mã được đánh dấu đã chạy chỉ chứng minh dòng đó đã được thực thi theo cách công cụ đo. Nó không bảo đảm mọi kết quả rẽ nhánh hoặc mọi điều kiện con đã được kiểm tra. Line coverage giúp tìm dòng chưa chạy; branch coverage kiểm tra các kết quả rẽ nhánh; condition coverage xem từng điều kiện Boolean; MC/DC cung cấp bằng chứng sâu hơn về ảnh hưởng độc lập của điều kiện trong các hệ thống có yêu cầu nghiêm ngặt.

Để Continuous Inspection phản ánh chất lượng kiểm thử, nhóm cần đọc coverage cùng assertion, trường hợp biên, logic nghiệp vụ và mức rủi ro. Chọn đúng loại coverage và áp dụng Quality Gate trên phạm vi phù hợp giúp phát hiện vùng mã còn thiếu kiểm tra mà không biến một tỷ lệ phần trăm thành mục tiêu thay thế cho chất lượng thực tế.

