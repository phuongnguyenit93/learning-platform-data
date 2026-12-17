Trong FastAPI, route /items/{item_id} khai báo item_id: int nhưng client gửi /items/abc; phản hồi mặc định nào thường xảy ra?
A. HTTP 404 vì route không trùng đường dẫn
B. HTTP 400 vì body JSON có sai định dạng
C. HTTP 500 do chuyển kiểu làm ứng dụng sập
D. Trả HTTP 422 vì path id không hợp lệ
Đáp án đúng: D

Một endpoint muốn query q có thể vắng mặt và nhận None; khai báo nào đúng trong Python hiện đại?
A. q: str | None để yêu cầu tham số query
B. q: str = ... để đặt trường không bắt buộc
C. q: str | None = None giúp q không bắt buộc
D. q: str để FastAPI tự gán None khi thiếu
Đáp án đúng: C

Bạn cần ràng buộc id trong đường dẫn là số nguyên lớn hơn 0; kiểu khai báo nào đúng với FastAPI?
A. Annotated[int, Query(gt=0)] ở path parameter
B. Annotated[int, Header(gt=0)] ở path parameter
C. Annotated[int, Body(gt=0)] ở path parameter
D. Annotated[int, Path(gt=0)] ở path parameter
Đáp án đúng: D

Endpoint nhận một model Item nhưng client phải gửi JSON có khóa item bọc model, thay vì các trường ở gốc; nên dùng gì?
A. Khai báo Body(embed=True) cho tham số item
B. Khai báo Body(exclude_none=True) cho item
C. Khai báo Query(embed=True) cho tham số item
D. Khai báo Form(embed=True) cho tham số item
Đáp án đúng: A

API nhận giỏ hàng gồm danh sách sản phẩm với số lượng từng món; cách nào giúp FastAPI kiểm tra cấu trúc JSON lồng nhau?
A. Khai báo các BaseModel lồng và list có kiểu
B. Đọc request.json rồi bỏ kiểm tra dữ liệu
C. Khai báo mọi trường thành Any trong handler
D. Dùng response_model để xác thực body đầu vào
Đáp án đúng: A

Trong Pydantic v2, bạn cần tạo model từ đối tượng ORM có thuộc tính Python; cách nào phù hợp?
A. Bật orm_mode trong ConfigDict rồi parse_obj
B. Bật validate_assignment rồi model_construct
C. Dùng ConfigDict(from_attributes=True) và model_validate
D. Bật populate_by_name rồi gọi model_dump
Đáp án đúng: C

Khi nhận PATCH chỉ cập nhật các trường client đã truyền, thao tác Pydantic v2 nào lấy riêng dữ liệu được đặt?
A. Dùng model_dump(exclude_none=True) cho mọi request
B. Dùng model_copy(deep=True) rồi lấy mọi trường
C. Dùng model_dump(exclude_unset=True) cho PATCH
D. Dùng model_validate trên giá trị mặc định
Đáp án đúng: C

Bạn muốn kiểm tra mã SKU theo quy tắc riêng trong một BaseModel của Pydantic v2; cơ chế nào phù hợp?
A. Khai báo @root_validator của Pydantic v1
B. Dùng @field_validator('sku') để kiểm tra SKU
C. Khai báo @property để tự sinh lỗi 422
D. Khai báo @computed_field để chặn đầu vào
Đáp án đúng: B

Tham số query page_size cần lớn hơn 0 và không vượt 100; cách khai báo nào đúng với FastAPI?
A. Dùng Path(ge=1, le=100) trên kiểu int
B. Dùng Query(ge=1, le=100) trên kiểu int
C. Dùng Header(ge=1, le=100) trên kiểu int
D. Dùng Cookie(ge=1, le=100) trên kiểu int
Đáp án đúng: B

Handler trả dict có cả password_hash nhưng response_model chỉ công khai id và email; FastAPI xử lý ra sao?
A. Tự đưa mọi khóa của dict vào phản hồi
B. Bỏ response_model nếu handler trả kiểu dict
C. Chỉ ẩn password_hash khỏi đặc tả OpenAPI
D. Lọc và xác thực đầu ra theo response_model
Đáp án đúng: D

Một endpoint có giá trị None ở trường tùy chọn và muốn bỏ trường ấy khỏi JSON phản hồi; nên chọn gì?
A. Bật response_model_exclude_unset=False trên route
B. Bật response_model_by_alias=False trên route
C. Bật response_model_exclude_none=True trên route
D. Bật response_model_include cho mọi trường
Đáp án đúng: C

Khi tạo bản ghi bằng POST và muốn tài liệu lẫn phản hồi mặc định ghi trạng thái tạo mới, khai báo nào phù hợp?
A. Đặt response_model=201 trong decorator của route
B. Đặt tags=[201] trong decorator của route
C. Đặt summary=201 trong decorator của route
D. Đặt status_code=201 trong decorator của route
Đáp án đúng: D

Trong endpoint GET, tài nguyên theo id không tồn tại và API cần trả HTTP 404 theo hợp đồng; cách nào phù hợp?
A. Return HTTPException(status_code=404) từ handler
B. Raise RequestValidationError(status_code=404) tùy ý
C. Raise HTTPException(status_code=404) từ handler
D. Return Response(status_code=200) kèm lỗi JSON
Đáp án đúng: C

Ứng dụng muốn chuẩn hóa cấu trúc JSON trả về cho một ngoại lệ nghiệp vụ tùy chỉnh; điểm mở rộng nào phù hợp?
A. Khai báo @app.middleware chỉ để sửa HTTP status
B. Thêm response_model vào tất cả endpoint đang có
C. Chuyển toàn bộ ngoại lệ thành model_validate
D. Dùng @app.exception_handler cho ngoại lệ riêng
Đáp án đúng: D

Dự án chia endpoint theo phiên bản và nhóm chức năng, muốn dùng prefix và dependencies dùng chung; nên tổ chức thế nào?
A. Tạo APIRouter rồi include_router với prefix
B. Tạo FastAPI app mới cho mỗi đường dẫn GET
C. Dùng response_model làm danh sách route con
D. Dùng BaseModel làm lớp định tuyến của ứng dụng
Đáp án đúng: A

Nhóm muốn tải đặc tả OpenAPI JSON từ FastAPI mặc định để kiểm tra hợp đồng API; đường dẫn nào phù hợp?
A. Đọc /docs để lấy tài liệu JSON nguyên thủy
B. Đọc /openapi.json để lấy tài liệu máy đọc
C. Đọc /redoc để lấy dữ liệu hợp đồng dạng JSON
D. Đọc /health để lấy schema của endpoint
Đáp án đúng: B

Một endpoint vận hành nội bộ vẫn hoạt động nhưng không muốn xuất hiện trong đặc tả OpenAPI; cấu hình nào phù hợp?
A. Đặt response_model=None để ẩn toàn bộ route
B. Đặt tags=[] để xóa route khỏi đặc tả
C. Đặt include_in_schema=False tại decorator
D. Đặt deprecated=True để bỏ route khỏi đặc tả
Đáp án đúng: C

Bạn muốn ghi tài liệu phản hồi HTTP 404 cho endpoint trong OpenAPI mà không thay đổi logic runtime; nên dùng gì?
A. Khai báo status_code=404 cho phản hồi thành công
B. Khai báo responses={404: {...}} trong decorator
C. Khai báo dependencies=[404] trong decorator
D. Khai báo response_model=404 trên cùng endpoint
Đáp án đúng: B

Một API dùng OAuth2PasswordBearer trong Depends; cơ chế này tự thực hiện phần việc nào?
A. Xác thực chữ ký JWT và quyền người dùng
B. Tra cơ sở dữ liệu để xác minh mọi tài khoản
C. Đọc bearer token từ Authorization header
D. Gia hạn access token khi token gần hết hạn
Đáp án đúng: C

Hai service dependency của một request cùng phụ thuộc get_settings, không đổi use_cache; FastAPI thường thực hiện ra sao?
A. Chạy dependency mới cho từng lần tham chiếu
B. Dùng lại kết quả dependency trong cùng request
C. Lưu kết quả dependency qua mọi request tiếp theo
D. Chỉ cache dependency khi response_model có bật
Đáp án đúng: B

Một endpoint cần tài nguyên DB session được mở ở dependency và luôn đóng khi hoàn tất xử lý; cách khai báo nào phù hợp?
A. Viết dependency trả session mà không đóng kết nối
B. Viết dependency lưu session vào biến global chung
C. Dùng yield cùng finally để đóng DB session
D. Viết dependency chỉ có __del__ để thu hồi phiên
Đáp án đúng: C

Một dependency cấp quyền phụ thuộc dependency lấy người dùng hiện tại; thiết kế nào giúp tái sử dụng thứ tự phụ thuộc?
A. Khai báo Depends lồng nhau trong các dependency
B. Gọi thủ công từng hàm dependency tại import time
C. Đặt mọi thông tin người dùng trong biến toàn cục
D. Dùng response_model để truyền người dùng vào hàm
Đáp án đúng: A

App cần mở connection pool khi khởi động và đóng khi ứng dụng dừng; mẫu lifecycle nào phù hợp?
A. Dùng Depends trên mọi request để tạo pool mới
B. Dùng BackgroundTasks để mở pool sau response
C. Dùng response_model để dọn pool khi trả JSON
D. Dùng FastAPI(lifespan=...) để quản lý pool
Đáp án đúng: D

Nhiều endpoint cần dùng client HTTP đã khởi tạo trong lifespan của cùng process; nên đặt client ở đâu?
A. Lưu client ở app.state và lấy qua Request.app
B. Gắn client vào biến cục bộ của từng request
C. Gắn client vào response_model của mọi endpoint
D. Gắn client vào Query mặc định của handler
Đáp án đúng: A

Handler được khai báo def và dùng thư viện I/O đồng bộ; FastAPI thường xử lý handler đó như thế nào?
A. Tự chuyển handler sang coroutine chạy trong event loop
B. Tự tạo một subprocess cho mỗi lời gọi handler
C. Tự chuyển lời gọi đồng bộ thành await bất đồng bộ
D. Thực thi bằng thread pool thay vì chặn event loop
Đáp án đúng: D

Một endpoint async def gọi time.sleep(5) trực tiếp; hệ quả chính trong ASGI worker là gì?
A. time.sleep trong async chặn event loop của worker
B. Tự chuyển sleep thành tác vụ không chặn
C. Chỉ chặn một thread pool do FastAPI tạo
D. Tự nhường event loop sau mỗi giây sleep
Đáp án đúng: A

Endpoint async def dùng HTTP client bất đồng bộ để lấy dữ liệu từ API khác; cách thực thi nào tận dụng concurrency?
A. Gọi thư viện đồng bộ rồi bỏ từ khóa await
B. Dùng time.sleep khi đang chờ API trả lời
C. Gọi asyncio.run trong handler đang chạy
D. Dùng await cho I/O của HTTP client bất đồng bộ
Đáp án đúng: D

Một API gọi hai nguồn dữ liệu độc lập bằng các coroutine async; cách nào cho phép chờ đồng thời thay vì nối tiếp?
A. Dùng await từng coroutine theo thứ tự cố định
B. Dùng asyncio.gather với các coroutine độc lập
C. Dùng time.sleep giữa hai coroutine để chờ
D. Dùng threading.Lock để ghép các coroutine
Đáp án đúng: B

Một endpoint async buộc phải gọi thư viện I/O đồng bộ chưa có phiên bản async; cách nào tránh chặn event loop?
A. Đẩy lời gọi blocking sang thread pool phù hợp
B. Gọi trực tiếp hàm blocking trong async handler
C. Dùng asyncio.sleep thay hàm thư viện cần gọi
D. Dùng lock để đồng bộ việc chạy trên event loop
Đáp án đúng: A

Client tải tệp lớn và API không muốn nạp toàn bộ vào RAM cùng lúc; kiểu đầu vào nào phù hợp?
A. Nhận bytes để mọi nội dung nằm trong RAM
B. Nhận UploadFile và đọc tệp theo từng chunk
C. Nhận str cho dữ liệu nhị phân trong JSON
D. Nhận dict rồi mã hóa tệp sang chuỗi JSON
Đáp án đúng: B

Endpoint nhận file và trường mô tả trong cùng yêu cầu multipart/form-data; khai báo tham số nào đúng ý định?
A. Khai báo File và Form cho dữ liệu multipart
B. Dùng Body JSON cho cả file lẫn chuỗi mô tả
C. Dùng Query cho file và Header cho mô tả
D. Dùng Cookie cho file và Body JSON cho mô tả
Đáp án đúng: A

Một API phát sinh dữ liệu CSV theo từng đoạn, không muốn dựng toàn bộ nội dung trước khi trả; phản hồi nào phù hợp?
A. Trả JSONResponse chứa danh sách mọi dòng trước
B. Trả RedirectResponse tới chính endpoint hiện tại
C. Dùng StreamingResponse với iterator dữ liệu
D. Trả FileResponse cho một tệp chưa được tạo
Đáp án đúng: C

Ứng dụng hỗ trợ kênh thông báo thời gian thực hai chiều trên một kết nối; cách khai báo FastAPI nào phù hợp?
A. Dùng @app.get với StreamingResponse hai chiều
B. Dùng @app.websocket và WebSocket để giao tiếp
C. Dùng @app.post để giữ kết nối đến khi client đóng
D. Dùng @app.on_event để nhận từng tin nhắn từ client
Đáp án đúng: B

Một request cần gửi email sau khi trả HTTP nhưng không cần queue phân tán hay bảo đảm phục hồi tiến trình; cách nào phù hợp?
A. Dùng BackgroundTasks làm hàng đợi bền qua restart
B. Dùng Depends để chạy email trên worker riêng
C. Dùng BackgroundTasks chạy sau response trong process
D. Dùng response_model để xếp email vào broker
Đáp án đúng: C

Bài test cần bảo đảm lifespan startup và shutdown được thực thi khi kiểm tra API đồng bộ; cách dùng nào phù hợp?
A. Chỉ khởi tạo TestClient và không bao giờ đóng
B. Dùng TestClient như context manager với app
C. Dùng requests.get đến endpoint trên máy thật
D. Dùng model_validate để gọi tất cả endpoint
Đáp án đúng: B

Bài test muốn thay get_current_user bằng bản giả lập mà không gọi dịch vụ xác thực ngoài; cơ chế nào phù hợp?
A. Thay response_model cho từng endpoint đăng nhập
B. Gán app.dependency_overrides[get_current_user]
C. Đổi app.openapi thành hàm trả danh sách user
D. Tắt mọi dependency bằng status_code=200
Đáp án đúng: B

Bài test async muốn gọi ứng dụng FastAPI ngay trong process qua HTTPX; cấu hình nào phù hợp?
A. Dùng AsyncClient với ASGITransport(app=app)
B. Dùng TestClient đồng bộ bên trong await trực tiếp
C. Dùng WSGITransport(app=app) cho ứng dụng ASGI
D. Dùng requests.Session cho ASGI không chạy server
Đáp án đúng: A

Frontend từ origin khác bị browser chặn khi gọi API dù curl thành công; cấu hình nào cần kiểm tra?
A. Cấu hình GZipMiddleware để mở quyền truy cập
B. Cấu hình TrustedHostMiddleware cho mọi origin
C. Cấu hình HTTPSRedirectMiddleware để thay CORS
D. Đặt CORSMiddleware cho origin, method và header
Đáp án đúng: D

Khi chạy FastAPI production với Uvicorn, mô hình phục vụ request dựa trên chuẩn nào?
A. WSGI với luồng request đồng bộ theo mặc định
B. CGI tạo một tiến trình Python cho mỗi request
C. HTTP socket do BaseModel tự mở cho mỗi route
D. Uvicorn phục vụ FastAPI qua giao diện ASGI
Đáp án đúng: D

Khi cấu hình Uvicorn nhiều worker process, dữ liệu lưu trong biến global của ứng dụng có tính chất gì?
A. Các worker có bộ nhớ global riêng biệt
B. Mọi worker chia sẻ cùng biến global trong RAM
C. Worker mới sao chép các cập nhật global tức thì
D. ASGI tự đồng bộ biến global qua mạng Redis
Đáp án đúng: A
