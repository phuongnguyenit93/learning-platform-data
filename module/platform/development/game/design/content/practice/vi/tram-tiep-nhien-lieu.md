---
chapters:
  - "Dự án Hành Trình Sao"
lessons:
  - "Phân rã trải nghiệm khám phá của Hành Trình Sao"
  - "Viết bộ luật đầu tiên cho Hành Trình Sao"
  - "Thiết kế bộ vật tư cho chuyến thám hiểm trong Hành Trình Sao"
  - "Lập phương án tiếp cận cho nguyên mẫu Hành Trình Sao"
  - "Dựng hành trình khám phá đầu tiên của Hành Trình Sao"
  - "Dựng nhánh cứu hộ với lựa chọn, hệ quả và hai kết thúc bằng Twine"
  - "Tạo nguyên mẫu chọn tuyến bằng Figma để kiểm tra luồng thao tác"
  - "Lập bảng mô phỏng nhiên liệu còn lại sau từng chặng bằng Excel hoặc Google Sheets"
  - "Vẽ sơ đồ nhánh nhiệm vụ với điều kiện và điểm hội tụ bằng diagrams.net"
  - "Thiết kế bố cục trạm tiếp nhiên liệu trong Hành Trình Sao"
  - "Thiết kế câu đố khôi phục năng lượng trong Hành Trình Sao"
  - "Xác định đích 101 hay 111 giải được trong Hành Trình Sao từ đèn 000 khi nút A đảo đèn 1–2 và nút B đảo đèn 2–3"
  - "Xây bối cảnh chuyến thám hiểm cho Hành Trình Sao"
  - "Thiết kế nhiệm vụ cứu hộ với nguồn lực hữu hạn"
  - "Viết cuộc thương lượng vật tư cho Hành Trình Sao"
  - "Lập đường tiến trình khám phá cho Hành Trình Sao"
  - "Cân đối nhiên liệu, vật tư và nâng cấp trong Hành Trình Sao"
  - "Chọn tuyến đi khả thi trong Hành Trình Sao với 12 đơn vị nhiên liệu khi A tốn 4 + 5 và B tốn 3 + 4 + 6, không tiếp thêm"
  - "Lập kế hoạch chơi thử trạm tiếp nhiên liệu của Hành Trình Sao"
  - "Rút phát hiện thiết kế từ một bộ ghi chép chơi thử mẫu"
  - "So sánh 2/5 và 4/5 người tìm đúng lối trong hai vòng chơi thử giả lập Hành Trình Sao với hai nhóm độc lập và nêu giới hạn kết luận"
---

# Hành Trình Sao và trạm tiếp nhiên liệu

Làm một nguyên mẫu khám phá dài 5–10 phút cho người lần đầu chơi. Người chơi chọn tuyến, sửa trạm và quyết định có cứu một tàu khảo sát đang mắc kẹt hay không. Bản giấy dùng thẻ tuyến, ba thẻ đèn và vật đánh dấu nhiên liệu. Có thể thay bằng bản tương tác. Không cần kết nối dịch vụ ghi thưởng của mùa M01.

## Luật để dựng nguyên mẫu

- Tàu rời bến với 12 đơn vị nhiên liệu và 2 kiện vật tư. Phải đủ nhiên liệu trước khi đi từng chặng. Đến đích với bình rỗng vẫn hợp lệ. Thử trước hai tuyến khi trạm đóng, không có tiếp tế và không cứu hộ.
- Tuyến A đi từ bến qua đài quan sát tới đích, tốn 4 rồi 5. Tuyến B đi từ bến qua trạm, qua phao cứu hộ rồi tới đích, tốn 3, 4 và 6. Tín hiệu từ phao cho biết có người cần giúp trước khi chọn tuyến.
- Trong bản có trạm, sửa bảng đèn từ 000 thành 101 để nhận thêm 4 nhiên liệu đúng một lần. Nút A đảo đèn 1 và 2, nút B đảo đèn 2 và 3. Có thể đặt lại đèn về 000 nhưng không đặt lại quyền tiếp nhiên liệu. Thử thay đích bằng 111 trên bản sao để tìm lỗi thiết kế.
- Tại phao trên tuyến B, chọn cứu hộ tốn thêm 2 nhiên liệu và 1 kiện vật tư, hoặc chuyển tọa độ cho đội sau mà không mất tài nguyên. Người được cứu sẽ cùng cập bến ở kết thúc thứ nhất. Ở kết thúc thứ hai, trạm điều phối nhận tọa độ và tiếp tục tìm kiếm. Cả hai nhánh hội tụ tại đích.
- Sau khi về đích, đổi 2 kiện lấy nâng cấp hiển thị chi phí cả tuyến cho chuyến sau, hoặc giữ lại vật tư. Viết một đoạn thương lượng khi thiếu một kiện. Chốt hệ quả của phương án mới trước khi thử và giữ bảng tính gốc để so sánh.

## Nhiệm vụ thiết kế

1. Vẽ sơ đồ bằng diagrams.net và viết nhánh cứu hộ trên Twine. Chỉ rõ khi nào thiếu nhiên liệu, khi nào được quay lại chọn tuyến và lúc nào kết thúc. Thiết kế đường thoát nếu người chơi rời trạm mà chưa giải đố.
2. Trong Excel hoặc Google Sheets, mỗi hàng là một hành động có số dư đầu, lượng nhận, lượng dùng và số dư cuối. Thử đi lại qua trạm, đặt lại đèn và cứu hộ lần hai. Thêm quy tắc ngăn hưởng lặp cùng một lợi ích.
3. Dựng hai màn chọn tuyến trong Figma. Ở trạm, bản V1 chỉ dùng màu để đánh dấu lối tới bảng đèn. Bản V2 thêm biểu tượng và tên lối. Giữ nguyên bố cục, kiểm tra ở chế độ thang xám và thử điều hướng bằng bàn phím trên bản chơi được.

## Nhật ký quan sát mẫu

Hai vòng dùng hai nhóm độc lập. Người tham gia bắt đầu từ cùng một vị trí trong trạm. Nhiệm vụ là tìm lối dẫn tới bảng đèn trong 60 giây mà không nhận gợi ý. Mỗi người thử một lần. Cột giây là thời gian tới khi tìm được lối hoặc khi dừng quan sát. Ô nhận xét ghi hành động đã thấy.

```csv
version,participant,found,seconds,observation
V1,T01,1,27,Đi thẳng đến cửa trạm
V1,T02,0,60,Đi vào kho rồi quay lại
V1,T03,0,60,Mở bản đồ ba lần
V1,T04,1,55,Thử hai cửa rồi vào trạm
V1,T05,0,60,Dừng ở biển kho
V2,T06,1,21,Đi theo biểu tượng trạm
V2,T07,1,34,Đọc tên hai cửa rồi rẽ
V2,T08,0,60,Đi vòng qua kho
V2,T09,1,48,Quay lại sau khi vào kho
V2,T10,1,25,Đi thẳng đến cửa trạm
```

Tách quan sát khỏi suy đoán nguyên nhân. Chọn một giả thuyết, lập phép thử tách ảnh hưởng của biểu tượng và chữ, rồi viết ngưỡng quyết định trước vòng sau. Bàn giao nguyên mẫu, một trang GDD mô tả luật, bảng kiểm tra tài nguyên, nhật ký quan sát và quyết định giữ hoặc sửa.

## Tự kiểm tra

- Khi không tiếp thêm, A còn 3 nhiên liệu. B còn 5 trước chặng tốn 6 nên thiếu 1 và phải dừng. Khi sửa trạm trên B, số dư lần lượt là 9, 13, 9. Chuyển tọa độ thì về đích còn 3 nhiên liệu và 2 kiện. Cứu hộ thì còn 1 nhiên liệu và 1 kiện, chưa đủ đổi nâng cấp.
- Từ 000 chỉ tới được 000, 110, 011 và 101 vì mỗi lần bấm đổi hai đèn và giữ tính chẵn của số đèn sáng. Bấm A rồi B hoặc B rồi A đều đạt 101. Đích 111 không thể giải.
- V1 có 2/5 người tìm được lối, V2 có 4/5. Tỷ lệ quan sát tăng 40 điểm phần trăm. Mẫu nhỏ và hai yếu tố thay đổi cùng lúc nên chưa thể quy kết quả cho biểu tượng hay chữ. Các dòng dừng ở giây 60 là chưa tìm được lối, không đưa vào thời gian trung bình của lượt thành công.
