# Bean Naming and Qualifier Resolution

A Spring AI application can use multiple `ChatModel` beans at the same time: a fast model for simple tasks, a high-quality model for complex content, or models from multiple providers for fallback and comparison. When multiple beans implement the `ChatModel` interface, Spring needs a rule to select the right bean for each dependency.

Spring solves this using bean names, `@Qualifier`, and `@Primary`. Clear naming identifies each model; `@Qualifier` selects the right bean at the dependency injection point; `@Primary` defines the default choice when a single-valued dependency has multiple candidates.

## 1. Why Multiple ChatModels Are Needed

| Need | Model Assignment |
| --- | --- |
| Cost optimization | Small, fast model handles classification or short summaries |
| Output quality | Stronger model handles reasoning or critical content |
| Fallback | Secondary model takes over requests when the primary model fails |
| Specialization | Dedicated model for code, text, or multimodal tasks |
| Experimentation | Send the same input to two models to evaluate quality |
| Per-user selection | Select a model based on subscription tier or permitted configuration |

Spring AI provides the common `ChatModel` interface, so services can depend on this abstraction instead of depending directly on `OpenAiChatModel` or `AnthropicChatModel`. When multiple models share the same type, bean names and qualifiers help Spring determine which implementation to inject.

## 2. How Are Bean Names Created?

A bean is an object created and managed by the Spring IoC container. Every bean has a name in the `ApplicationContext`.

With `@Bean`, the default name is the bean factory method name:

~~~java
@Configuration
public class AiModelConfiguration {

    @Bean
    ChatModel fastChatModel() {
        return createFastModel();
    }

    @Bean
    ChatModel qualityChatModel() {
        return createQualityModel();
    }
}
~~~

This is an abbreviated snippet illustrating the naming convention; `createFastModel()` and `createQualityModel()` represent concrete implementation instantiation, which is shown in the next section.

The two beans are named `fastChatModel` and `qualityChatModel`. You can declare explicit names and aliases:

~~~java
@Bean("fastChatModel")
ChatModel fastChatModel() {
    return createFastModel();
}

@Bean(name = {"qualityChatModel", "preferredChatModel"})
ChatModel qualityChatModel() {
    return createQualityModel();
}
~~~

The first name is the bean name; the remaining names are aliases for the same bean and do not create additional instances.

With component scanning, you can specify a name using `@Component("...")` or `@Service("...")`. If no name is specified, Spring defaults to the class name with a lowercase initial letter. For example, `FastAnswerService` usually becomes `fastAnswerService`.

Name beans after their roles, such as `fastChatModel`, `reasoningChatModel`, or `fallbackChatModel`. Names like `model1` or `bean2` do not indicate when the bean should be used.

## 3. Registering Multiple ChatModels with Distinct Names

The example below creates two `OpenAiChatModel` beans using two different OpenAI-compatible endpoints. Both implement `ChatModel`, but each has its own model ID, base URL, and API key.

~~~java
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiModelConfiguration {

    @Bean("fastChatModel")
    OpenAiChatModel fastChatModel(
            @Value("${app.ai.fast.base-url}") String baseUrl,
            @Value("${app.ai.fast.api-key}") String apiKey,
            @Value("${app.ai.fast.model}") String modelName) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(baseUrl)
            .apiKey(apiKey)
            .model(modelName)
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }

    @Bean("qualityChatModel")
    OpenAiChatModel qualityChatModel(
            @Value("${app.ai.quality.base-url}") String baseUrl,
            @Value("${app.ai.quality.api-key}") String apiKey,
            @Value("${app.ai.quality.model}") String modelName) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(baseUrl)
            .apiKey(apiKey)
            .model(modelName)
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }
}
~~~

This configuration instantiates models manually using the provider's builder. If the application also enables starter auto-configuration for the same provider, check the auto-configuration conditions to avoid registering an extra default model alongside the explicitly defined beans. With different providers, each bean can use its own implementation and options while still being injected as `ChatModel`.

Example configuration in `application.yml`:

~~~yaml
app:
  ai:
    fast:
      base-url: https://api.example-fast.com/v1
      api-key: ${FAST_AI_API_KEY}
      model: fast-chat-model
    quality:
      base-url: https://api.example-quality.com/v1
      api-key: ${QUALITY_AI_API_KEY}
      model: quality-chat-model
~~~

Replace the placeholder values with the endpoint, model ID, and secret provided by your deployment environment. Never commit real API keys to source control.

## 4. Resolving with @Qualifier

A bean name identifies a bean in the container. `@Qualifier` is metadata that narrows down the matching bean set when Spring autowires by type.

If a service simply requests `ChatModel` while the context has two beans of the same type, Spring cannot decide automatically:

~~~java
@Service
public class AnswerService {

    private final ChatModel chatModel;

    public AnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

When no other resolution rule applies, the application may encounter `NoUniqueBeanDefinitionException` during context initialization. Place a qualifier on the constructor parameter:

~~~java
@Service
public class AnswerService {

    private final ChatModel chatModel;

    public AnswerService(
            @Qualifier("fastChatModel") ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

Spring first finds beans compatible with the `ChatModel` type, then uses the qualifier to filter candidates. When no dedicated qualifier metadata exists, the bean name can act as a fallback qualifier value. Therefore, `@Qualifier("fastChatModel")` can match the bean named `fastChatModel`.

`@Qualifier` is not a type-independent bean name lookup. It always operates within the set of beans compatible with the dependency type. If you need name-based reference semantics, `@Resource(name = "...")` is a different mechanism; for constructor injection or multi-parameter methods, `@Qualifier` is more suitable.

## 5. Injecting Multiple Models into the Same Service

A service may need both a fast model and a high-quality model. Place a qualifier on each constructor parameter:

~~~java
@Service
public class CustomerSupportService {

    private final ChatModel fastModel;
    private final ChatModel qualityModel;

    public CustomerSupportService(
            @Qualifier("fastChatModel") ChatModel fastModel,
            @Qualifier("qualityChatModel") ChatModel qualityModel) {
        this.fastModel = fastModel;
        this.qualityModel = qualityModel;
    }

    public String classify(String message) {
        Prompt prompt = new Prompt(new UserMessage(
            "Classify the following request into a short label: " + message
        ));
        return fastModel.call(prompt).getResult().getOutput().getText();
    }

    public String prepareDetailedAnswer(String message) {
        Prompt prompt = new Prompt(new UserMessage(
            "Analyze the request carefully and suggest a response: " + message
        ));
        return qualityModel.call(prompt).getResult().getOutput().getText();
    }
}
~~~

Constructor injection makes the service's required dependencies explicit. When a class has only one constructor, Spring does not require `@Autowired`. `@Qualifier` is placed on each parameter, so model selection does not depend on Java variable names.

The example focuses on wiring. In a production application, inspect the response/generation before reading output text, and handle timeouts, refusals, and provider errors.

## 6. Using @Primary to Select a Default Model

`@Primary` marks the preferred bean when multiple candidates exist for a single-valued dependency. For example, making the fast model the default choice:

~~~java
@Bean("fastChatModel")
@Primary
OpenAiChatModel fastChatModel(
        @Qualifier("fastChatOptions") OpenAiChatOptions fastOptions) {
    return OpenAiChatModel.builder()
        .options(fastOptions)
        .build();
}

@Bean("qualityChatModel")
OpenAiChatModel qualityChatModel(
        @Qualifier("qualityChatOptions") OpenAiChatOptions qualityOptions) {
    return OpenAiChatModel.builder()
        .options(qualityOptions)
        .build();
}
~~~

A dependency without a qualifier receives `fastChatModel`:

~~~java
public class DefaultAnswerService {

    private final ChatModel chatModel;

    public DefaultAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

An explicit qualifier can still select a different model:

~~~java
public class DetailedAnswerService {

    private final ChatModel chatModel;

    public DetailedAnswerService(
            @Qualifier("qualityChatModel") ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

`@Primary` does not remove the other beans from the context and does not exclude them from collection injection. When injecting `List<ChatModel>`, `Set<ChatModel>`, an array, or `Map<String, ChatModel>`, Spring still supplies all matching beans. `@Primary` only determines precedence for single-valued dependencies.

Only use `@Primary` when the application genuinely has a default model. If every service must explicitly choose a model for its task, qualifiers at each injection point communicate intent more clearly.

## 7. Using Qualifiers by Capability

In large applications, provider names may not accurately describe business roles. A fast model might switch providers while the service still needs the `fast` capability.

You can place a custom qualifier value on each bean:

Suppose the application has already registered two options beans named `fastChatOptions` and `qualityChatOptions`.

~~~java
@Bean("fastChatModel")
@Qualifier("fast")
OpenAiChatModel fastChatModel(
        @Qualifier("fastChatOptions") OpenAiChatOptions options) {
    return OpenAiChatModel.builder()
        .options(options)
        .build();
}

@Bean("qualityChatModel")
@Qualifier("high-quality")
OpenAiChatModel qualityChatModel(
        @Qualifier("qualityChatOptions") OpenAiChatOptions options) {
    return OpenAiChatModel.builder()
        .options(options)
        .build();
}
~~~

Then select by capability:

~~~java
public CustomerSupportService(
        @Qualifier("fast") ChatModel fastModel,
        @Qualifier("high-quality") ChatModel qualityModel) {
    this.fastModel = fastModel;
    this.qualityModel = qualityModel;
}
~~~

Qualifiers can carry meanings such as `fast`, `reasoning`, `low-cost`, `vision`, or `fallback`. A qualifier value does not have to be unique across the container; it is a filtering criterion. Multiple beans sharing the same qualifier can be injected into a collection.

### 7.1. Creating a Custom Qualifier Annotation

If a qualifier is used in many places, you can create a dedicated annotation to avoid repeating strings:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.METHOD,
    ElementType.TYPE,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface FastModel {
}
~~~

Attach the annotation to the bean method:

~~~java
@Bean("fastChatModel")
@FastModel
OpenAiChatModel fastChatModel(
        @Qualifier("fastChatOptions") OpenAiChatOptions options) {
    return OpenAiChatModel.builder()
        .options(options)
        .build();
}
~~~

Then use the annotation at the injection point:

~~~java
public FastAnswerService(@FastModel ChatModel chatModel) {
    this.chatModel = chatModel;
}
~~~

Custom qualifiers give you compiler checking on annotation names and reduce string typos. You can create similar annotations such as `@ReasoningModel` or `@LowCostModel` if those capabilities are stable conventions.

## 8. Receiving All Models with List, Set, or Map

A router may need a list of models to run experiments, compare outputs, or apply a model selection strategy:

~~~java
@Service
public class ModelInventory {

    private final Map<String, ChatModel> models;

    public ModelInventory(Map<String, ChatModel> models) {
        this.models = Map.copyOf(models);
    }

    public Set<String> availableModelNames() {
        return models.keySet();
    }

    public ChatModel find(String beanName) {
        ChatModel model = models.get(beanName);
        if (model == null) {
            throw new IllegalArgumentException(
                "No ChatModel named " + beanName
            );
        }
        return model;
    }
}
~~~

With `Map<String, ChatModel>`, keys are bean names and values are the corresponding beans. With `List<ChatModel>` or `Set<ChatModel>`, Spring injects all compatible beans. If you need a stable list order, you can use `@Order` on components or `@Bean` methods; do not rely on registration order as a business routing policy.

You can filter a collection using a qualifier:

~~~java
public class FastModelPool {

    private final List<ChatModel> fastModels;

    public FastModelPool(@Qualifier("fast") List<ChatModel> fastModels) {
        this.fastModels = List.copyOf(fastModels);
    }
}
~~~

When multiple beans carry the `fast` qualifier, all matching beans are placed into the collection. This differs from single-valued injection, where Spring must find a single candidate after filtering.

Never pass a user-supplied bean name directly to `ApplicationContext.getBean(name)` without validation. If users are allowed to pick a model, map the selection through an allowlist or a business registry that enforces permissions.

## 9. Bean Naming vs. Choosing a ChatClient

`ChatModel` is the abstraction for communicating with a model. `ChatClient` is the fluent API for building prompts and executing calls against a specific `ChatModel`.

You can create multiple `ChatClient` beans from different models:

~~~java
@Configuration
public class ChatClientConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }

    @Bean("qualityChatClient")
    ChatClient qualityChatClient(
            @Qualifier("qualityChatModel") ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }
}
~~~

Inject clients by qualifier:

~~~java
public class ResponseComposer {

    private final ChatClient fastClient;
    private final ChatClient qualityClient;

    public ResponseComposer(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("qualityChatClient") ChatClient qualityClient) {
        this.fastClient = fastClient;
        this.qualityClient = qualityClient;
    }
}
~~~

This is a concise way to create clients. However, when creating clients directly with `ChatClient.create(chatModel)` or `ChatClient.builder(chatModel)`, the application may bypass the auto-configured builder, `ChatClientBuilderCustomizer` beans, and observability configuration. If you need to preserve customizers and observability, use `ChatClientBuilderConfigurer` to configure a separate builder for each model as described in the Spring AI multiple-models guide.

By default, Spring AI auto-configures a single `ChatClient.Builder` bound to one `ChatModel`. When the context contains multiple `ChatModel` beans, the auto-configured builder may not be able to determine which model to inject. You can mark one `ChatModel` as `@Primary`, define custom builders yourself, or create separate clients using `ChatClientBuilderConfigurer`. If there are multiple `ChatClient` beans, mark the default client as `@Primary` or use `@Qualifier` at injection points.

## 10. Avoiding Dependence on Constructor Parameter Names

Spring can use field names or constructor parameter names to match bean names in certain situations when no qualifier or primary bean is specified. Starting with Spring Framework 6.1, parameter-name-based resolution requires compiling with the `-parameters` flag.

Example:

~~~java
public ReportService(ChatModel fastChatModel) {
    this.chatModel = fastChatModel;
}
~~~

The parameter name `fastChatModel` may match a bean of the same name when no other resolution hint is present and parameter metadata is retained. However, do not rely on this implicit convention for critical dependencies. Renaming a parameter or changing compiler settings can alter resolution behavior.

With multiple `ChatModel` beans, writing `@Qualifier("fastChatModel")` explicitly documents intent and avoids depending on variable names.

## 11. Common Errors When Resolving Multiple Beans

| Error | Cause | How to Fix |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type exist, and the injection point has no qualifier or unique primary | Add `@Qualifier` or mark one bean `@Primary` |
| `NoSuchBeanDefinitionException` | Qualifier name matches no bean or the bean is not registered | Check bean names, component scanning, and auto-configuration conditions |
| Wrong default model injected | Unqualified dependency used while `@Primary` points to another model | Declare a qualifier on services needing a specific model |
| Cannot inject by implementation class | `@Bean` method declares a return type that is too general | Declare a return type specific enough for injection points |
| `ChatClient.Builder` is ambiguous | Multiple `ChatModel` beans exist and the auto-configured builder has no unique model | Use `@Primary`, custom builders, or `ChatClientBuilderConfigurer` |
| Model map missing expected key | Bean is not registered or uses an alias/different name than expected | Verify bean names and the list of beans in the context |
| Arbitrary model selection from input | Client-supplied bean name used without validation | Map selection through an allowlist/registry |

One easily overlooked detail is the return type of a `@Bean` method. Declare a return type specific enough for expected injection points. If a method returns `Object` or an overly broad interface while another component injects by implementation class, Spring may not determine the required type before the bean is instantiated.

## 12. Testing Multi-Model Configuration

You do not need to call a real AI API to verify that Spring resolves the right beans. You can write a context test with fake or mock beans:

~~~java
@SpringBootTest
class ChatModelWiringTest {

    @Autowired
    @Qualifier("fastChatModel")
    ChatModel fastModel;

    @Autowired
    @Qualifier("qualityChatModel")
    ChatModel qualityModel;

    @Autowired
    ApplicationContext context;

    @Test
    void injectsTheNamedChatModels() {
        assertThat(fastModel)
            .isSameAs(context.getBean("fastChatModel"));

        assertThat(qualityModel)
            .isSameAs(context.getBean("qualityChatModel"));
    }
}
~~~

In tests focused solely on wiring, you can register stub models to avoid relying on API keys or network access. When using two instances of the same class, assert object identity or bean name instead of only checking `isInstanceOf`, since both share the same implementation type.

Cases worth testing:

- The context starts successfully with multiple `ChatModel` beans.
- `@Qualifier` on each constructor parameter selects the right bean.
- Unqualified dependencies receive the `@Primary` bean when present.
- A non-existent qualifier causes the context to fail fast.
- Collections or maps contain all expected beans and bean names.
- Each `ChatClient` is built from the intended `ChatModel`.
- With multiple models, `ChatClient.Builder` configuration is unambiguous.

Provider integration tests are still necessary to verify endpoints, credentials, model IDs, and request options. Wiring tests only confirm that Spring wires the right objects in the application context.

## 13. Workflow for Designing Bean Names and Qualifiers

When introducing multiple models into an application, proceed in order:

1. List the required model roles: fast, high-quality, fallback, or specialized.
2. Choose the provider and model ID for each role.
3. Register each model as a separate bean with a clear name.
4. If the bean name does not fully convey capability, add semantic qualifiers or custom qualifier annotations.
5. Use constructor injection and `@Qualifier` at every dependency requiring a specific model.
6. Only mark `@Primary` when a default model is genuinely needed.
7. Use collections or maps when you need a model inventory or multi-model routing.
8. When creating multiple `ChatClient` instances, verify observability and builder customizers.
9. Write context tests to confirm bean wiring before calling real providers.
10. Restrict dynamic model choices with allowlists and access policies.

Clear bean names, well-placed qualifiers, and an intentional `@Primary` policy allow Spring AI to support multiple models while services continue depending on the shared `ChatModel` abstraction. This makes it possible to swap providers or reassign models per task without rewriting business logic.

## 14. References

- [Spring AI Reference — Working with Multiple Chat Models](https://docs.spring.io/spring-ai/reference/api/chatclient.html): multiple `ChatModel` beans, multiple `ChatClient` instances, `ChatClientBuilderConfigurer`, and observability.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): creating and using `ChatClient`.
- [Spring Framework Reference — Fine-tuning Annotation-based Autowiring with Qualifiers](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-qualifiers.html): `@Qualifier`, bean name fallback, custom qualifiers, and collection injection.
- [Spring Framework Reference — Fine-tuning Annotation-based Autowiring with @Primary](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-primary.html): selecting a default bean for single-valued dependencies.
- [Spring Framework Reference — Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html): bean naming rules for component scanning.
- [Spring Framework Reference — Using @Autowired](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired.html): constructor injection, collection injection, and `@Bean` method return type requirements.

The multiple-models examples are based on Spring AI 2.1.0; qualifier and autowiring rules are based on the corresponding Spring Framework version. Check your project's Spring Boot/Spring Framework version when using newer features such as `@Fallback` or parameter-name shortcut resolution.
